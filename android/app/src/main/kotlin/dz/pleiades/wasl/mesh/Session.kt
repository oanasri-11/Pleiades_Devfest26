package dz.pleiades.wasl.mesh

import java.nio.ByteBuffer

/** Counters surfaced on the debug screen. Only reasons, never content. */
class MeshStats {
    val rejected = java.util.concurrent.ConcurrentHashMap<String, Int>()
    fun reject(reason: String) { rejected.merge(reason, 1, Int::plus) }
    @Volatile var itemsStored = 0
    @Volatile var itemsSent = 0
    @Volatile var receiptsOk = 0
}

enum class End { COMPLETE, TIMEOUT, ABORTED }

/**
 * One peer encounter, transport-independent. Both sides run the same code:
 *   HELLO -> INV (bounded inventory) -> WANT (missing keys) -> ITEM (one at a time) -> RECEIPT (only after persistence) -> DONE.
 * Nothing the peer sends is trusted: every item is size-checked, rate-limited, deduplicated, signature-verified, then stored.
 */
class Session(
    private val cfg: MeshConfig,
    private val book: MessageBook,
    private val crypto: MeshCrypto,
    private val backendSignPk: ByteArray?,       // pinned; null => acks cannot be verified and are rejected
    private val globalBytes: TokenBucket,
    private val globalMsgs: TokenBucket,
    private val stats: MeshStats,
    private val mtu: () -> Int,
    private val sendFragment: (ByteArray) -> Unit,
    private val onEnd: (End, String) -> Unit,
    private val onLog: (String) -> Unit = {},
    private val clock: () -> Long = System::currentTimeMillis,
    private val nodeId: ByteArray,
) {
    private val reasm = Reassembler(cfg, clock)
    private val connBytes = TokenBucket(cfg.perConnBurstBytes.toDouble(), cfg.perConnBytesPerSec.toDouble(), clock)
    private val startedAt = clock()
    private var lastActivity = startedAt
    private var xferCounter = 0
    private var gotHello = false; private var gotInv = false; private var gotWant = false
    private var sentDone = false; private var peerDone = false
    private var violations = 0
    private var accepted = 0
    private var closed = false
    private val wanted = HashSet<ItemKey>()
    private val outQueue = ArrayDeque<ItemKey>()
    private var inflight: ItemKey? = null
    private var inflightBytes: ByteArray? = null
    private var inflightAt = 0L
    private var retries = 0
    var peerNodeId: ByteArray? = null; private set
    var status = "idle"; private set

    companion object {
        const val T_HELLO = 1; const val T_INV = 2; const val T_WANT = 3; const val T_ITEM = 4; const val T_RECEIPT = 5; const val T_DONE = 6
        const val R_STORED = 0; const val R_DUP = 1; const val R_REJECT = 2
    }

    fun start() { status = "hello"; sendPacket(byteArrayOf(T_HELLO.toByte(), Wasl.VERSION.toByte()) + nodeId) }

    /** Entry point for every raw fragment received from the link. */
    fun onFragment(frag: ByteArray) {
        if (closed) return
        lastActivity = clock()
        if (!connBytes.tryTake(frag.size) || !globalBytes.tryTake(frag.size)) { stats.reject("rate-limit"); violate("rate"); return }
        when (reasm.feed(frag)) {
            Frag.PENDING -> {}
            Frag.REJECTED -> { stats.reject("bad-fragment"); violate("fragment") }
            Frag.COMPLETE -> onPacket(reasm.completed!!)
        }
    }

    fun tick() {
        if (closed) return
        val now = clock()
        reasm.expire()
        if (now - startedAt > cfg.sessionMaxMs) return finish(End.TIMEOUT, "session time limit")
        if (now - lastActivity > cfg.sessionIdleTimeoutMs) return finish(End.TIMEOUT, "idle")
        if (inflight != null && now - inflightAt > cfg.receiptTimeoutMs) {
            if (retries >= cfg.maxItemRetries) return finish(End.TIMEOUT, "no receipt (item not confirmed)")
            retries++; inflightAt = now; sendPacket(inflightBytes!!)
        }
    }

    fun abort(reason: String) = finish(End.ABORTED, reason)

    private fun violate(why: String) { if (++violations >= cfg.maxViolations) finish(End.ABORTED, "too many violations: $why") }

    private fun finish(end: End, why: String) {
        if (closed) return
        closed = true; status = end.name.lowercase(); onEnd(end, why)
    }

    private fun sendPacket(p: ByteArray) {
        val frags = Fragmenter.split(p, xferCounter++ and 0xff, mtu(), cfg.maxFragments)
        if (frags == null) { stats.reject("tx-too-large"); return }
        frags.forEach(sendFragment)
    }

    private fun onPacket(p: ByteArray) {
        if (p.isEmpty()) return violate("empty")
        when (p[0].toInt() and 0xff) {
            T_HELLO -> {
                if (gotHello || p.size != 10 || (p[1].toInt() and 0xff) != Wasl.VERSION) { stats.reject("bad-hello"); return finish(End.ABORTED, "bad hello") }
                gotHello = true; peerNodeId = p.copyOfRange(2, 10); status = "inventory"
                val inv = book.inventory(cfg.invMaxEntries).let { fitInv(it) }
                sendPacket(byteArrayOf(T_INV.toByte()) + encodeKeys(inv))
            }
            T_INV -> {
                if (!gotHello || gotInv) { stats.reject("unexpected-inv"); return violate("inv") }
                val keys = try { decodeKeys(p, 1, cfg.invMaxEntries) } catch (e: MalformedException) { stats.reject("bad-inv"); return violate("inv") }
                gotInv = true
                val want = keys.filter { needs(it) }.distinct().take(cfg.maxWantPerSession)
                wanted.addAll(want); status = "want ${want.size}"
                sendPacket(byteArrayOf(T_WANT.toByte()) + encodeKeys(want))
                maybeDone()
            }
            T_WANT -> {
                if (!gotHello || gotWant) { stats.reject("unexpected-want"); return violate("want") }
                val keys = try { decodeKeys(p, 1, cfg.maxWantPerSession) } catch (e: MalformedException) { stats.reject("bad-want"); return violate("want") }
                gotWant = true
                keys.distinct().forEach { outQueue.addLast(it) }
                pump()
            }
            T_ITEM -> onItem(p)
            T_RECEIPT -> onReceipt(p)
            T_DONE -> { peerDone = true; maybeDone() }
            else -> { stats.reject("unknown-packet"); violate("type") }
        }
    }

    private fun fitInv(inv: List<ItemKey>): List<ItemKey> {
        val chunk = (mtu() - 3 - Fragmenter.HDR).coerceAtLeast(1)
        val maxEntries = ((cfg.maxFragments * chunk - 2) / ItemKey.LEN).coerceAtLeast(0)
        return inv.take(maxEntries)
    }

    private fun needs(k: ItemKey): Boolean = when (k.kind) {
        ItemKey.MSG -> !book.isSeen(k.id)
        else -> backendSignPk != null && book.isSeen(k.id) && k.seq > book.ackSeq(k.id)
    }

    // ---- sending side ----
    private fun pump() {
        if (inflight != null) return
        while (true) {
            val k = outQueue.removeFirstOrNull() ?: break
            val bytes = book.itemBytes(k) ?: continue
            inflight = k; inflightBytes = byteArrayOf(T_ITEM.toByte(), k.kind.toByte()) + bytes
            inflightAt = clock(); retries = 0; status = "sending ${k.id.take(8)}"
            sendPacket(inflightBytes!!); return
        }
        if (gotWant && !sentDone) { sentDone = true; sendPacket(byteArrayOf(T_DONE.toByte())); maybeDone() }
    }

    private fun onReceipt(p: ByteArray) {
        val k = inflight
        if (p.size != 2 + 16 + 8 + 1 || k == null) { stats.reject("unexpected-receipt"); return violate("receipt") }
        val b = ByteBuffer.wrap(p, 1, p.size - 1)
        val kind = b.get().toInt() and 0xff; val id = ByteArray(16).also { b.get(it) }.hex(); val seq = b.long; val st = b.get().toInt() and 0xff
        if (kind != k.kind || id != k.id || seq != k.seq) { stats.reject("receipt-mismatch"); return violate("receipt") }
        if (st == R_STORED || st == R_DUP) {
            stats.receiptsOk++
            // Transport acknowledgment only: a peer says it persisted the message. Says nothing about any organization.
            if (k.kind == ItemKey.MSG && st == R_STORED) book.markRelayed(k.id)
            stats.itemsSent++
        } else stats.reject("peer-rejected-our-item")
        inflight = null; inflightBytes = null
        pump()
    }

    // ---- receiving side ----
    private fun receipt(kind: Int, id: ByteArray, seq: Long, st: Int) {
        sendPacket(ByteBuffer.allocate(2 + 16 + 8 + 1).put(T_RECEIPT.toByte()).put(kind.toByte()).put(id).putLong(seq).put(st.toByte()).array())
    }

    private fun onItem(p: ByteArray) {
        if (!gotInv || p.size < 2) { stats.reject("unexpected-item"); return violate("item") }
        if (accepted >= cfg.maxItemsAcceptedPerSession) { stats.reject("session-quota"); return violate("quota") }
        val kind = p[1].toInt() and 0xff; val body = p.copyOfRange(2, p.size)
        if (kind == ItemKey.MSG) {
            val env = try { Envelope.decode(body, cfg) } catch (e: MalformedException) { stats.reject("malformed:${e.message}"); return violate("malformed") }
            val key = ItemKey(ItemKey.MSG, env.id.hex(), 0)
            if (!wanted.remove(key)) { stats.reject("unsolicited"); return violate("unsolicited") }
            // Cheap checks first (dedup/conflict), expensive signature check only for genuinely new ids.
            val known = book.isSeen(key.id)
            if (known) { // duplicate or conflict - decided by content hash without verifying
                val r = book.offer(env)
                if (r == Offer.DUPLICATE) { receipt(1, env.id, 0, R_DUP) } else { stats.reject("replay-${r.name.lowercase()}"); receipt(1, env.id, 0, R_REJECT) }
                return
            }
            if (!globalMsgs.tryTake(1)) { stats.reject("global-msg-rate"); return receipt(1, env.id, 0, R_REJECT) }
            if (!crypto.verifyEnvelope(env)) { stats.reject("bad-signature"); violate("signature"); return receipt(1, env.id, 0, R_REJECT) }
            when (val r = book.offer(env)) {   // persists before returning
                Offer.STORED -> { accepted++; stats.itemsStored++; receipt(1, env.id, 0, R_STORED) }
                Offer.DUPLICATE -> receipt(1, env.id, 0, R_DUP)
                else -> { stats.reject("policy-${r.name.lowercase()}"); receipt(1, env.id, 0, R_REJECT) }
            }
        } else if (kind == ItemKey.ACK) {
            val ack = try { Ack.decode(body) } catch (e: MalformedException) { stats.reject("malformed-ack"); return violate("malformed") }
            val key = ItemKey(ItemKey.ACK, ack.msgId.hex(), ack.seq)
            if (!wanted.remove(key)) { stats.reject("unsolicited"); return violate("unsolicited") }
            val pk = backendSignPk
            if (pk == null || !crypto.verifyAck(ack, pk)) { stats.reject("forged-ack"); violate("forged-ack"); return receipt(2, ack.msgId, ack.seq, R_REJECT) }
            when (val r = book.offerAck(ack)) {
                Offer.STORED -> { accepted++; stats.itemsStored++; receipt(2, ack.msgId, ack.seq, R_STORED) }
                Offer.DUPLICATE -> receipt(2, ack.msgId, ack.seq, R_DUP)
                else -> { stats.reject("ack-${r.name.lowercase()}"); receipt(2, ack.msgId, ack.seq, R_REJECT) }
            }
        } else { stats.reject("unknown-item"); violate("item") }
        maybeDone()
    }

    private fun maybeDone() {
        if (sentDone && peerDone) finish(End.COMPLETE, "exchange complete")
        else if (gotInv && gotWant && wanted.isEmpty() && !sentDone && inflight == null && outQueue.isEmpty()) pump()
    }
}
