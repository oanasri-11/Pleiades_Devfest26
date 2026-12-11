package dz.pleiades.wasl.mesh

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Base64
import com.goterl.lazysodium.LazySodiumAndroid
import com.goterl.lazysodium.SodiumAndroid
import dz.pleiades.wasl.BuildConfig
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.model.SosRequest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

data class MsgRow(val id: String, val own: Boolean, val hops: Int, val maxHops: Int, val state: String, val uploaded: Boolean, val size: Int, val prio: Int)

data class MeshUi(
    val availability: String = "not started",
    val running: Boolean = false,
    val keyMode: String = "",
    val discovered: List<String> = emptyList(),
    val connected: String? = null,
    val transfer: String = "idle",
    val messages: List<MsgRow> = emptyList(),
    val rejected: Map<String, Int> = emptyMap(),
    val counters: String = "",
    val backend: String = "not synced",
    val errors: List<String> = emptyList(),
)

/** Glue between BLE transport, protocol sessions, persistent book, keys and backend. Holds no UI code. */
class MeshController private constructor(private val app: Context) : MeshHost {
    private val cfg = MeshConfig()
    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private val sodium = LazySodiumAndroid(SodiumAndroid())
    private val crypto = MeshCrypto(sodium, sodium)
    private val wrapper: KeyWrapper = AndroidKeystoreWrapper()
    private val stats = MeshStats()
    private val prefs = app.getSharedPreferences("wasl_mesh", Context.MODE_PRIVATE)
    private val backend: BackendClient = HttpBackendClient(BuildConfig.BACKEND_URL)

    private val book = MessageBook(cfg, object : BookIO {
        private val f = File(app.filesDir, "mesh_book.bin")
        override fun read() = if (f.exists()) f.readBytes() else null
        override fun write(data: ByteArray) { val t = File(app.filesDir, "mesh_book.tmp"); t.writeBytes(data); if (!t.renameTo(f)) { f.writeBytes(data); t.delete() } }
    })

    // Pinned trust anchors. Peers can never supply or replace these.
    private val pinnedBoxPk: ByteArray? = decodeKey(BuildConfig.BACKEND_BOX_PK)
    private val pinnedSignPk: ByteArray? = decodeKey(BuildConfig.BACKEND_SIGN_PK)
    /** Debug builds without a pinned key get a throwaway key whose private half is discarded: test packets are undecryptable by anyone. */
    private val testBoxPk: ByteArray? = if (BuildConfig.DEBUG && pinnedBoxPk == null) crypto.boxKeypair().pk else null

    private val nodeId = crypto.randomBytes(8)       // random per process, not linked to any identity
    private val alias = nodeId.copyOf(4)
    private val globalBytes = TokenBucket(cfg.globalBurstBytes.toDouble(), cfg.globalBytesPerSec.toDouble(), System::currentTimeMillis)
    private val globalMsgs = TokenBucket(cfg.globalMsgBurst.toDouble(), cfg.globalMsgPerMin / 60.0, System::currentTimeMillis)
    private val ble = BleMesh(app, cfg, alias, this)
    private var session: Session? = null
    private var link: PeerLink? = null
    private val _ui = MutableStateFlow(MeshUi(keyMode = keyMode()))
    val ui: StateFlow<MeshUi> = _ui.asStateFlow()
    private val errors = ArrayDeque<String>()
    private val ticker = object : Runnable { override fun run() { session?.tick(); book.sweep(); refresh(); main.postDelayed(this, 1000) } }

    private fun decodeKey(b64: String): ByteArray? = runCatching { Base64.decode(b64, Base64.DEFAULT).takeIf { it.size == 32 } }.getOrNull()
    private fun keyMode() = when {
        pinnedBoxPk != null -> "pinned backend key"
        testBoxPk != null -> "TEST key (debug build, nobody can decrypt)"
        else -> "NO backend key pinned: real SOS refused"
    }

    private fun err(m: String) { errors.addFirst(m); while (errors.size > 20) errors.removeLast(); refresh() }

    // ---- lifecycle ----
    fun start() {
        val av = ble.start()
        _ui.update { it.copy(availability = av.name, running = av == BleAvail.OK) }
        if (av == BleAvail.OK) { main.removeCallbacks(ticker); main.post(ticker) } else err("cannot start: ${av.name}")
    }

    fun stop() { ble.stop(); session?.abort("stopped"); session = null; main.removeCallbacks(ticker); _ui.update { it.copy(running = false, connected = null, transfer = "idle") } }
    fun availability() = ble.availability().name

    // ---- creating messages ----
    /** Test SOS with synthetic data. In release builds with no pinned key this refuses (never plaintext). */
    fun createTestSos(): String? = create(JSONObject().put("cat", "TEST").put("urg", 1).put("people", 3).put("lat", 36.7538).put("lon", 3.0588).put("note", "synthetic test").toString(), 2, allowTest = true)

    /** Called by the app when the person sends a real request. Requires the pinned backend key. */
    fun submitRequest(r: SosRequest): String? {
        val p = JSONObject().put("ref", r.ref).put("cat", r.category.name).put("urg", r.urgency.ordinal).put("people", r.people)
            .put("lat", r.lat ?: JSONObject.NULL).put("lon", r.lon ?: JSONObject.NULL).put("acc", r.accuracyM ?: JSONObject.NULL)
            .put("loc", r.locationText ?: JSONObject.NULL).put("note", r.note).put("rev", r.revision)
        return create(p.toString(), if (r.kind == dz.pleiades.wasl.model.RequestKind.SOS) 3 else r.urgency.ordinal.coerceIn(0, 2), allowTest = false)
    }

    private fun create(plain: String, prio: Int, allowTest: Boolean): String? {
        val pk = pinnedBoxPk ?: (if (allowTest) testBoxPk else null)
        if (pk == null) { err("refused: no trusted backend encryption key pinned (never sending plaintext)"); return null }
        val bytes = plain.toByteArray()
        if (bytes.size > cfg.maxPayload - Envelope.SEAL_OVERHEAD) { err("refused: payload too large"); return null }
        val kp = crypto.signKeypair()
        return try {
            val env = crypto.buildEnvelope(bytes, pk, kp, prio, 24 * 3600L, 6)
            val ok = book.addOwn(env, wrapper.wrap(kp.sk))   // private key stored only Keystore-wrapped
            if (!ok) { err("own message quota reached"); null } else { refresh(); env.id.hex() }
        } catch (e: Exception) { err("create failed: ${e.javaClass.simpleName}"); null }
        finally { kp.sk.fill(0) }
    }

    // ---- MeshHost ----
    override fun onLinkReady(link: PeerLink) {
        this.link = link
        val s = Session(cfg, book, crypto, pinnedSignPk, globalBytes, globalMsgs, stats, { link.mtu }, { link.send(it) },
            { end, why -> onSessionEnd(link, end, why) }, nodeId = nodeId)
        session = s; s.start(); _ui.update { it.copy(transfer = "session started (${link.role}, mtu ${link.mtu})") }
    }
    override fun onFragment(link: PeerLink, data: ByteArray) { if (link === this.link) session?.onFragment(data) }
    override fun onLinkClosed(link: PeerLink, reason: String) {
        if (link === this.link) { session?.abort("link closed: $reason"); session = null; this.link = null }
        _ui.update { it.copy(transfer = "disconnected: $reason", connected = null) }
        if (reason.startsWith("timeout") || reason.contains("error") || reason.contains("failed")) err("link ${link.address.takeLast(5)}: $reason")
        io.execute { runCatching { syncBackendBlocking() } }   // opportunistic upload if we have internet
    }
    override fun onStatus(msg: String) { _ui.update { it.copy(transfer = msg) } }
    override fun onPeers(discovered: Map<String, Long>, connected: String?) {
        _ui.update { it.copy(discovered = discovered.keys.map { a -> a.takeLast(8) }, connected = connected?.takeLast(8)) }
    }

    private fun onSessionEnd(l: PeerLink, end: End, why: String) {
        _ui.update { it.copy(transfer = "session ${end.name.lowercase()}: $why") }
        if (end != End.COMPLETE) err("session ${end.name.lowercase()}: $why")
        main.post { l.close() }
    }

    // ---- backend sync ----
    fun syncBackend() { io.execute { runCatching { syncBackendBlocking() }.onFailure { err("sync: ${it.message}") } } }

    private fun syncBackendBlocking() {
        if (!DeviceEnv.networkUp(app)) { setBackend("no internet"); return }
        if (!backend.configured()) { setBackend("BLOCKED: backend URL not configured / packet endpoint missing"); return }
        val signPk = pinnedSignPk
        try {
            val pending = book.pendingUpload()
            if (pending.isNotEmpty()) {
                val r = backend.upload(pending.map { it.env })
                (r.acceptedIds + r.duplicateIds).forEach { book.markUploaded(it) }   // idempotent server-side; duplicate = already ingested
                if (signPk != null) r.acks.forEach { applyBackendAck(it, signPk) }
            }
            if (signPk != null) backend.fetchAcks(prefs.getLong("lastAckSeq", 0)).forEach { applyBackendAck(it, signPk) }
            setBackend("synced ${pending.size} message(s) at ${java.text.SimpleDateFormat("HH:mm:ss").format(java.util.Date())}")
        } catch (e: BackendException) { setBackend(if (e.blocker) "BLOCKED: ${e.message}" else "error: ${e.message}") }
    }

    private fun applyBackendAck(raw: ByteArray, signPk: ByteArray) {
        val a = runCatching { Ack.decode(raw) }.getOrNull() ?: return stats.reject("backend-ack-malformed")
        if (!crypto.verifyAck(a, signPk)) return stats.reject("backend-ack-forged")
        if (book.offerAck(a) == Offer.STORED) prefs.edit().putLong("lastAckSeq", maxOf(a.seq, prefs.getLong("lastAckSeq", 0))).apply()
    }

    private fun setBackend(s: String) { _ui.update { it.copy(backend = s) } }

    private fun refresh() {
        val rows = book.snapshot().map { MsgRow(it.env.id.hex().take(12), it.own, it.env.hops, it.env.maxHops, Wasl.STATE_NAMES[it.state], it.uploaded, it.env.payload.size, it.env.prio) }
        _ui.update {
            it.copy(messages = rows, rejected = stats.rejected.toMap(), errors = errors.toList(), keyMode = keyMode(),
                counters = "stored ${stats.itemsStored} · sent+confirmed ${stats.itemsSent} · acks known ${book.ackCount()} · dedup records ${book.seenCount()}",
                transfer = session?.let { s -> "${it.transfer.takeIf { t -> t.startsWith("session") || t.startsWith("conn") } ?: "active"} [${s.status}]" } ?: it.transfer)
        }
    }

    companion object {
        @Volatile private var inst: MeshController? = null
        fun get(ctx: Context): MeshController = inst ?: synchronized(this) { inst ?: MeshController(ctx.applicationContext).also { inst = it } }
    }
}
