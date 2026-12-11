package dz.pleiades.wasl.data

import android.app.Application
import android.location.Location
import android.net.ConnectivityManager
import android.net.Network
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dz.pleiades.wasl.model.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.UUID

/** One-shot notices. The UI maps each to Arabic wording. */
enum class Msg {
    REQUEST_STORED, DRAFT_KEPT, WITHDRAWAL_REQUESTED, RESENT,
    SYNC_NO_NETWORK, SYNC_NOT_AVAILABLE, SYNC_DONE,
    PIN_WRONG, PIN_TOO_SHORT, RESCUE_ENROLLED, RESCUE_LOCKED, CLAIM_SAVED, OUTCOME_SAVED,
    ERASED, GPS_FAILED,
}

/** Four digits both phones show; the people compare them before any pairing is accepted. */
data class Pairing(val code: String, val peer: String)

data class UiState(
    val requests: List<SosRequest> = emptyList(),
    val draft: AidDraft = AidDraft(),
    val settings: Settings = Settings(),
    val env: Env = Env(network = false, cellular = false, smsPermission = false, nearbyPermission = false),
    val stats: TransportStats = TransportStats(),
    val rescue: RescueState = RescueState(),
    val pairing: Pairing? = null,
    val syncing: Boolean = false,
    /** Wall clock, refreshed every 30 s so relative times and expiry stay current. */
    val now: Long = System.currentTimeMillis(),
)

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val store = Persistence(app)
    private val _state = MutableStateFlow(
        UiState(
            requests = store.loadRequests(), draft = store.loadDraft(), settings = store.loadSettings(),
            env = DeviceEnv.read(app), stats = store.loadStats(), rescue = store.loadRescue(),
        ),
    )
    val state: StateFlow<UiState> = _state.asStateFlow()
    private val _msgs = MutableSharedFlow<Msg>(extraBufferCapacity = 4)
    val messages: SharedFlow<Msg> = _msgs.asSharedFlow()
    private val rnd = SecureRandom()

    init {
        // Link state only: refresh when the network changes, and tick so times stay honest.
        runCatching {
            app.getSystemService(ConnectivityManager::class.java)?.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
                override fun onAvailable(network: Network) = refreshEnv()
                override fun onLost(network: Network) = refreshEnv()
            })
        }
        viewModelScope.launch { while (true) { delay(30_000); refreshEnv(); _state.update { it.copy(now = System.currentTimeMillis()) } } }
        // A rescue unlock never outlives the process.
        _state.update { it.copy(rescue = it.rescue.copy(unlockedUntil = 0)) }
    }

    fun refreshEnv() { _state.update { it.copy(env = DeviceEnv.read(getApplication()), now = System.currentTimeMillis()) } }

    private fun say(m: Msg) { _msgs.tryEmit(m) }

    // ---- Aid draft and requests ----

    fun editDraft(f: (AidDraft) -> AidDraft) { _state.update { it.copy(draft = f(it.draft)) }; store.saveDraft(_state.value.draft) }
    /** Leaves a draft that was never touched out of storage; keeps anything the person typed. */
    fun discardIfEmpty() { val d = _state.value.draft; if (d.category == null && d.locationSource == null && d.note.isBlank()) discardDraft() }
    fun discardDraft() { _state.update { it.copy(draft = AidDraft()) }; store.saveDraft(AidDraft()) }

    /** Commits the request on this phone first. Whatever a carrier does later can only add steps. */
    fun sendAid(): String? {
        val d = _state.value.draft
        val cat = d.category ?: return null
        val src = d.locationSource ?: return null
        val now = System.currentTimeMillis()
        val id = UUID.randomUUID().toString().replace("-", "").take(16)
        val r = SosRequest(
            id = id, ref = Status.refOf(id), createdAt = now, category = cat, urgency = d.urgency, people = d.people,
            locationSource = src, locationText = d.locationText.ifBlank { null }, lat = d.lat, lon = d.lon,
            accuracyM = d.accuracyM, locationAt = d.locationAt, note = d.note.trim(),
            events = listOf(StepEvent(StepKind.CREATED, Carrier.LOCAL, now)),
        )
        recordRequest(r, clearDraft = true)
        return id
    }

    fun sendSos(location: Location?): String {
        val now = System.currentTimeMillis()
        val id = UUID.randomUUID().toString().replace("-", "").take(16)
        recordRequest(SosRequest(
            id = id, ref = Status.refOf(id), createdAt = now,
            category = Category.RESCUE, urgency = Urgency.LIFE_THREATENING, people = 1,
            locationSource = if (location == null) LocationSource.UNKNOWN else LocationSource.GPS,
            locationText = null, lat = location?.latitude, lon = location?.longitude,
            accuracyM = location?.takeIf { it.hasAccuracy() }?.accuracy?.toInt(),
            locationAt = location?.time, note = "",
            events = listOf(StepEvent(StepKind.CREATED, Carrier.LOCAL, now)), kind = RequestKind.SOS,
        ))
        return id
    }

    private fun recordRequest(r: SosRequest, clearDraft: Boolean = false) {
        _state.update {
            it.copy(requests = listOf(r) + it.requests, draft = if (clearDraft) AidDraft() else it.draft, now = r.createdAt)
        }
        store.saveRequests(_state.value.requests, clearDraft = clearDraft)
        // Hand an encrypted+signed copy to the mesh. Refuses (never falls back to plaintext) when no backend key is pinned.
        runCatching { dz.pleiades.wasl.mesh.MeshController.get(getApplication()).submitRequest(r) }
        say(Msg.REQUEST_STORED)
        if (_state.value.settings.demoMode) demoTimeline(r.id)
    }

    fun withdraw(id: String) {
        mutate(id) { it.copy(withdrawalRequestedAt = System.currentTimeMillis()) }
        say(Msg.WITHDRAWAL_REQUESTED)
        if (_state.value.settings.demoMode) viewModelScope.launch { delay(7000); addEvent(id, StepKind.WITHDRAWAL_CLOSED, Carrier.NETWORK) }
    }

    /** A new revision restarts the forwarding time. The platform removes duplicates by request id. */
    fun resend(id: String) {
        val now = System.currentTimeMillis()
        mutate(id) {
            it.copy(revision = it.revision + 1, ttlSeconds = it.ttlSeconds + 86_400,
                events = it.events + StepEvent(StepKind.CREATED, Carrier.LOCAL, now, "r${it.revision + 1}"))
        }
        say(Msg.RESENT)
        if (_state.value.settings.demoMode) demoTimeline(id)
    }

    fun deleteRequest(id: String) { _state.update { it.copy(requests = it.requests.filterNot { r -> r.id == id }) }; persistRequests() }

    private fun mutate(id: String, f: (SosRequest) -> SosRequest) {
        _state.update { s -> s.copy(requests = s.requests.map { if (it.id == id) f(it) else it }) }
        persistRequests()
    }

    private fun addEvent(id: String, kind: StepKind, carrier: Carrier, detail: String? = null) {
        val e = StepEvent(kind, carrier, System.currentTimeMillis(), detail)
        mutate(id) { if (it.events.any { x -> x.kind == kind && x.carrier == carrier }) it else it.copy(events = it.events + e) }
    }

    private fun persistRequests() = store.saveRequests(_state.value.requests)

    // ---- Demo mode: a labelled simulation of what the radios and platform would report ----

    private fun demoTimeline(id: String) {
        val s = _state.value
        val plan = LayerSelector.plan(s.settings, s.env.copy(network = s.env.network), Urgency.LIFE_THREATENING)
        val viaSms = plan.layers.first { it.layer == Layer.SMS }.eligible
        val viaMesh = s.settings.relayOn && !s.settings.relayPaused
        viewModelScope.launch {
            if (viaSms) { delay(1500); addEvent(id, StepKind.SMS_SENT, Carrier.SMS); delay(3500); addEvent(id, StepKind.SMS_DELIVERY_REPORT, Carrier.SMS) }
            if (viaMesh) { delay(2500); addEvent(id, StepKind.NEARBY_CUSTODY, Carrier.NEARBY) }
            if (viaSms || viaMesh || s.env.network) {
                delay(4000); addEvent(id, StepKind.GATEWAY_RECEIPT, if (viaSms) Carrier.SMS else Carrier.NEARBY)
                delay(5000); addEvent(id, StepKind.PLATFORM_RECEIPT, if (s.env.network) Carrier.NETWORK else Carrier.NEARBY)
            }
        }
    }

    /** Demo only: moves the request to the next platform step so every status can be shown in a rehearsal. */
    fun demoAdvance(id: String) {
        val r = _state.value.requests.firstOrNull { it.id == id } ?: return
        val order = listOf(StepKind.PLATFORM_RECEIPT, StepKind.RESCUE_CLAIM, StepKind.PLATFORM_CLAIM, StepKind.IN_PROGRESS, StepKind.PARTIAL_HELP, StepKind.VERIFIED_CLOSED)
        val have = r.events.map { it.kind }.toSet()
        val next = order.firstOrNull { it !in have } ?: return
        val carrier = when (next) { StepKind.RESCUE_CLAIM -> Carrier.NEARBY; else -> if (_state.value.env.network) Carrier.NETWORK else Carrier.NEARBY }
        addEvent(id, next, carrier, if (next == StepKind.RESCUE_CLAIM) "unsynced-clock" else null)
    }

    // ---- Settings and radios ----

    fun setSettings(f: (Settings) -> Settings) {
        _state.update { it.copy(settings = f(it.settings)) }; store.saveSettings(_state.value.settings)
        syncDemoStats()
    }

    fun setRelay(on: Boolean) {
        setSettings { it.copy(relayOn = on, relayPaused = if (on) it.relayPaused else false, gatewayConsent = if (on) it.gatewayConsent else false) }
    }

    /** Demo mode shows what the gateway and SMS-ingress screens look like with traffic. Without it every count is a real zero. */
    private fun syncDemoStats() {
        val s = _state.value
        if (!s.settings.demoMode) return
        if (s.stats == TransportStats()) {
            val now = System.currentTimeMillis()
            _state.update { it.copy(stats = TransportStats(queued = 7, uploadAttempts = 2, lastSyncAt = now - 14 * 60_000, returnQueue = 3,
                clusterSize = if (s.settings.gatewayConsent) 4 else 0, lastInterClusterAt = now - 9 * 60_000,
                smsQueue = 2, replyMapSize = 5, replyMapExpiryMin = 38, rateLimited = 1)) }
            store.saveStats(_state.value.stats)
        }
    }

    fun startPairing() {
        val code = (1000 + rnd.nextInt(9000)).toString()
        _state.update { it.copy(pairing = Pairing(code, "هاتف-" + (10 + rnd.nextInt(90)))) }
    }
    fun finishPairing(accepted: Boolean) {
        _state.update { s ->
            val grew = accepted && s.settings.demoMode
            s.copy(pairing = null, stats = if (grew) s.stats.copy(clusterSize = s.stats.clusterSize + 1, lastInterClusterAt = System.currentTimeMillis()) else s.stats)
        }
        store.saveStats(_state.value.stats)
    }

    /** Upload is the only operation that needs the protocol module and the platform. Without them it says so and keeps the queue. */
    fun syncNow() {
        val s = _state.value
        if (!s.env.network) { say(Msg.SYNC_NO_NETWORK); return }
        if (!s.settings.demoMode) { say(Msg.SYNC_NOT_AVAILABLE); return }
        viewModelScope.launch {
            _state.update { it.copy(syncing = true) }
            delay(1800)
            _state.update { it.copy(syncing = false, stats = it.stats.copy(uploadAttempts = it.stats.uploadAttempts + 1, queued = 0, lastSyncAt = System.currentTimeMillis(), returnQueue = it.stats.returnQueue + 1)) }
            store.saveStats(_state.value.stats)
            say(Msg.SYNC_DONE)
        }
    }

    // ---- Rescue device ----

    private fun hash(pin: String) = MessageDigest.getInstance("SHA-256").digest(("gaith-rescue:$pin").toByteArray()).joinToString("") { "%02x".format(it) }

    /** Provisional: a synthetic credential protected by a local PIN. Real enrolment is issued by the platform. */
    fun enrollRescue(pin: String): Boolean {
        if (pin.length < 4) { say(Msg.PIN_TOO_SHORT); return false }
        _state.update { it.copy(rescue = it.rescue.copy(enrolled = true, pinHash = hash(pin), unlockedUntil = System.currentTimeMillis() + RESCUE_WINDOW_MS)) }
        seedRescueIfDemo(); store.saveRescue(_state.value.rescue); say(Msg.RESCUE_ENROLLED)
        return true
    }

    fun unlockRescue(pin: String): Boolean {
        val r = _state.value.rescue
        if (r.pinHash != hash(pin)) { say(Msg.PIN_WRONG); return false }
        _state.update { it.copy(rescue = r.copy(unlockedUntil = System.currentTimeMillis() + RESCUE_WINDOW_MS)) }
        seedRescueIfDemo()
        return true
    }

    fun lockRescue() { _state.update { it.copy(rescue = it.rescue.copy(unlockedUntil = 0)) }; say(Msg.RESCUE_LOCKED) }
    fun touchRescue() { _state.update { s -> if (s.rescue.unlockedUntil > System.currentTimeMillis()) s.copy(rescue = s.rescue.copy(unlockedUntil = System.currentTimeMillis() + RESCUE_WINDOW_MS)) else s } }

    private fun seedRescueIfDemo() {
        val s = _state.value
        if (!s.settings.demoMode || s.rescue.items.isNotEmpty()) return
        val now = System.currentTimeMillis()
        val items = listOf(
            RescueItem("r1", "7F3A-C1B2", Category.MEDICAL, Urgency.LIFE_THREATENING, "الجزائر العاصمة", "قرب مدرسة الأمل، الطابق الأول", 12, 3, "مصاب لا يستطيع الحركة", now - 26 * 60_000, true),
            RescueItem("r2", "02BE-9D40", Category.WATER, Urgency.URGENT, "الجزائر العاصمة", "الحي القديم، شارع السوق", 95, 8, "لا ماء منذ يومين", now - 3 * 3_600_000L, true),
            RescueItem("r3", "C4D1-7720", Category.SHELTER, Urgency.NORMAL, "وهران", "—", 240, 5, "", now - 5 * 3_600_000L, false),
        )
        _state.update { it.copy(rescue = it.rescue.copy(items = items)) }
        store.saveRescue(_state.value.rescue)
    }

    fun rescueAct(id: String, action: RescueAction) {
        val now = System.currentTimeMillis()
        _state.update { s -> s.copy(rescue = s.rescue.copy(items = s.rescue.items.map {
            if (it.id == id && it.eligible) it.copy(action = action, actionAt = now, sync = RescueSync.SAVED_ON_DEVICE) else it
        })) }
        store.saveRescue(_state.value.rescue)
        say(if (action == RescueAction.CLAIMED) Msg.CLAIM_SAVED else Msg.OUTCOME_SAVED)
    }

    /** Marks local actions as handed over for review. A competing record on the platform makes it a conflict, never a silent overwrite. */
    fun syncRescue() {
        val s = _state.value
        if (!s.env.network) { say(Msg.SYNC_NO_NETWORK); return }
        if (!s.settings.demoMode) { say(Msg.SYNC_NOT_AVAILABLE); return }
        _state.update { st -> st.copy(rescue = st.rescue.copy(items = st.rescue.items.map {
            if (it.action == RescueAction.NONE) it
            else it.copy(sync = if (it.id == "r2") RescueSync.CONFLICT else RescueSync.SYNCED_FOR_REVIEW)
        })) }
        store.saveRescue(_state.value.rescue); say(Msg.SYNC_DONE)
    }

    // ---- Housekeeping ----

    fun eraseAll() {
        store.wipe()
        _state.value = UiState(env = DeviceEnv.read(getApplication()))
        say(Msg.ERASED)
    }

    fun gpsFailed() = say(Msg.GPS_FAILED)

    companion object { const val RESCUE_WINDOW_MS = 5 * 60_000L }
}
