package dz.pleiades.wasl.mesh

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream

interface BookIO { fun read(): ByteArray?; fun write(data: ByteArray) }

enum class Offer { STORED, DUPLICATE, CONFLICT, EXPIRED, FULL, HOP_LIMIT, UNKNOWN_MESSAGE, STALE, REGRESSION }

class Stored(
    val env: Envelope, val firstSeenMs: Long, val ageAtReceiptSec: Long, val own: Boolean,
    var wrappedSk: ByteArray?, var uploaded: Boolean, var state: Int, var tombstoned: Boolean,
)
class SeenRec(val hash: ByteArray, var untilMs: Long)
class AckRec(val ack: Ack, var untilMs: Long)

/**
 * Persistent store-and-forward state: messages (ciphertext only), dedup records, verified acks.
 * All policy (bounds, expiry, dedup, conflicts, ack monotonicity) lives here so it is unit-testable without Android.
 * Callers must verify signatures BEFORE offering; this class never sees plaintext.
 */
class MessageBook(private val cfg: MeshConfig, private val io: BookIO, private val clock: () -> Long = System::currentTimeMillis) {
    private val msgs = LinkedHashMap<String, Stored>()
    private val seen = HashMap<String, SeenRec>()
    private val acks = HashMap<String, AckRec>()
    var rejectedFull = 0; private set

    init { load(); sweep() }

    @Synchronized fun get(id: String) = msgs[id]
    @Synchronized fun isSeen(id: String) = seen.containsKey(id) || msgs.containsKey(id)
    @Synchronized fun ackSeq(id: String) = acks[id]?.ack?.seq ?: 0L
    @Synchronized fun ackFor(id: String) = acks[id]?.ack
    @Synchronized fun snapshot(): List<Stored> = msgs.values.toList()
    @Synchronized fun seenCount() = seen.size
    @Synchronized fun ackCount() = acks.size
    @Synchronized fun relayBytes() = msgs.values.filter { !it.own }.sumOf { it.env.payload.size + 200 }

    /** Remaining signed lifetime for forwarding purposes, using only local time (remote age is untrusted). */
    private fun expiresAtMs(s: Stored): Long {
        val remain = minOf(s.env.lifetimeSec - s.ageAtReceiptSec, cfg.maxLocalRetentionSec)
        return s.firstSeenMs + remain * 1000
    }

    @Synchronized fun sweep() {
        val now = clock()
        val dead = msgs.filterValues { expiresAtMs(it) <= now }.keys
        dead.forEach { msgs.remove(it) }
        seen.entries.removeAll { it.value.untilMs <= now }
        acks.entries.removeAll { it.value.untilMs <= now }
        if (dead.isNotEmpty()) save()
    }

    /** Creates a locally originated message. Own messages are never evicted by incoming relay traffic. */
    @Synchronized fun addOwn(env: Envelope, wrappedSk: ByteArray): Boolean {
        if (msgs.values.count { it.own } >= cfg.maxOwnMessages) return false
        val id = env.id.hex(); val now = clock()
        msgs[id] = Stored(env, now, 0, true, wrappedSk, false, Wasl.ST_CREATED, false)
        seen[id] = SeenRec(env.contentHash(), now + cfg.seenRetentionMs)
        save(); return true
    }

    /** [env] must already have passed structural checks and signature verification. */
    @Synchronized fun offer(env: Envelope): Offer {
        sweep()
        val id = env.id.hex(); val now = clock(); val hash = env.contentHash()
        seen[id]?.let { return if (it.hash.contentEquals(hash)) Offer.DUPLICATE else Offer.CONFLICT }
        if (env.ageSec >= env.lifetimeSec) return Offer.EXPIRED
        if (env.hops > env.maxHops) return Offer.HOP_LIMIT
        val size = env.payload.size + 200
        if (msgs.values.count { !it.own } >= cfg.maxRelayMessages || relayBytes() + size > cfg.maxRelayBytes) {
            rejectedFull++; return Offer.FULL   // priority never evicts: self-declared priority must not bypass limits
        }
        if (seen.size >= cfg.maxSeen) {
            val oldest = seen.entries.minByOrNull { it.value.untilMs }!!.key
            if (!msgs.containsKey(oldest)) seen.remove(oldest) else { rejectedFull++; return Offer.FULL }
        }
        // A verified RESOLVED tombstone that arrived first means we keep only the dedup record.
        val tomb = acks[id]?.ack?.state == Wasl.ST_RESOLVED
        seen[id] = SeenRec(hash, now + cfg.seenRetentionMs)
        if (!tomb) msgs[id] = Stored(env, now, env.ageSec, false, null, false, Wasl.ST_CREATED, false)
        save(); return Offer.STORED
    }

    /** [ack] must already be signature-verified against the pinned backend key. */
    @Synchronized fun offerAck(ack: Ack): Offer {
        sweep()
        val id = ack.msgId.hex(); val now = clock()
        if (!isSeen(id)) return Offer.UNKNOWN_MESSAGE
        val cur = acks[id]?.ack
        if (cur != null) {
            if (ack.seq == cur.seq) return if (ack.encode().contentEquals(cur.encode())) Offer.DUPLICATE else Offer.CONFLICT
            if (ack.seq < cur.seq) return Offer.STALE
            if (ack.state < cur.state) return Offer.REGRESSION
        }
        if (cur == null && acks.size >= cfg.maxAcks) { rejectedFull++; return Offer.FULL }
        acks[id] = AckRec(ack, now + cfg.seenRetentionMs)
        msgs[id]?.let { m ->
            if (ack.state > m.state) m.state = ack.state
            if (ack.state == Wasl.ST_RESOLVED) { m.tombstoned = true; if (!m.own) msgs.remove(id) } // tombstone: drop the ciphertext
        }
        save(); return Offer.STORED
    }

    /** Transport receipt from a peer. Untrusted; can only move CREATED -> RELAYED, never anything stronger. */
    @Synchronized fun markRelayed(id: String) {
        val m = msgs[id] ?: return
        if (m.own && m.state == Wasl.ST_CREATED) { m.state = Wasl.ST_RELAYED; save() }
    }

    @Synchronized fun markUploaded(id: String) { msgs[id]?.let { it.uploaded = true; save() } }
    @Synchronized fun pendingUpload(): List<Stored> = msgs.values.filter { !it.uploaded && !it.tombstoned && it.state < Wasl.ST_RESOLVED }

    /** Forwardable inventory: highest priority first, newest first within a priority. Own messages and acks included. */
    @Synchronized fun inventory(max: Int): List<ItemKey> {
        sweep()
        val m = msgs.values.filter { !it.tombstoned && (it.own || it.env.hops < it.env.maxHops) }
            .sortedWith(compareByDescending<Stored> { it.env.prio }.thenByDescending { it.firstSeenMs })
            .map { ItemKey(ItemKey.MSG, it.env.id.hex(), 0) }
        val a = acks.values.sortedByDescending { it.ack.state }.map { ItemKey(ItemKey.ACK, it.ack.msgId.hex(), it.ack.seq) }
        return (a.take(max / 4) + m).take(max)
    }

    /** Bytes ready to send for [key], with hops incremented and age updated from local time. Null if unavailable. */
    @Synchronized fun itemBytes(key: ItemKey): ByteArray? {
        sweep()
        return when (key.kind) {
            ItemKey.MSG -> msgs[key.id]?.let { s ->
                if (s.tombstoned || (!s.own && s.env.hops >= s.env.maxHops)) return null
                val age = s.ageAtReceiptSec + (clock() - s.firstSeenMs) / 1000
                if (age >= s.env.lifetimeSec) return null
                s.env.withMutable(s.env.hops + 1, age).encode()
            }
            else -> acks[key.id]?.takeIf { it.ack.seq == key.seq }?.ack?.encode()
        }
    }

    private fun save() {
        val bo = ByteArrayOutputStream(); val o = DataOutputStream(bo)
        o.writeInt(0x57424b31) // "WBK1"
        o.writeInt(msgs.size)
        for ((_, s) in msgs) {
            val raw = s.env.encode()
            o.writeInt(raw.size); o.write(raw); o.writeLong(s.firstSeenMs); o.writeLong(s.ageAtReceiptSec)
            o.writeBoolean(s.own); o.writeBoolean(s.uploaded); o.writeByte(s.state); o.writeBoolean(s.tombstoned)
            val w = s.wrappedSk; o.writeInt(w?.size ?: 0); if (w != null) o.write(w)
        }
        o.writeInt(seen.size)
        for ((id, r) in seen) { o.write(id.unhex()); o.write(r.hash); o.writeLong(r.untilMs) }
        o.writeInt(acks.size)
        for ((_, r) in acks) { o.write(r.ack.encode()); o.writeLong(r.untilMs) }
        io.write(bo.toByteArray())
    }

    private fun load() {
        val raw = io.read() ?: return
        runCatching {
            val i = DataInputStream(ByteArrayInputStream(raw))
            check(i.readInt() == 0x57424b31)
            repeat(i.readInt().coerceIn(0, 10_000)) {
                val n = i.readInt(); check(n in 1..4096)
                val e = Envelope.decode(ByteArray(n).also { b -> i.readFully(b) }, cfg)
                val first = i.readLong(); val age = i.readLong(); val own = i.readBoolean(); val up = i.readBoolean()
                val st = i.readByte().toInt(); val tomb = i.readBoolean()
                val wl = i.readInt(); val w = if (wl > 0) ByteArray(wl).also { b -> i.readFully(b) } else null
                msgs[e.id.hex()] = Stored(e, first, age, own, w, up, st, tomb)
            }
            repeat(i.readInt().coerceIn(0, 100_000)) {
                val id = ByteArray(16).also { b -> i.readFully(b) }; val h = ByteArray(32).also { b -> i.readFully(b) }
                seen[id.hex()] = SeenRec(h, i.readLong())
            }
            repeat(i.readInt().coerceIn(0, 100_000)) {
                val a = Ack.decode(ByteArray(Ack.LEN).also { b -> i.readFully(b) })
                acks[a.msgId.hex()] = AckRec(a, i.readLong())
            }
        }.onFailure { msgs.clear(); seen.clear(); acks.clear() } // corrupt file: start clean rather than trust partial data
    }
}
