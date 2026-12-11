package dz.pleiades.wasl.mesh

import java.nio.ByteBuffer
import java.security.MessageDigest

class MalformedException(msg: String) : Exception(msg)

fun ByteArray.hex(): String = joinToString("") { "%02x".format(it) }
fun String.unhex(): ByteArray = ByteArray(length / 2) { substring(it * 2, it * 2 + 2).toInt(16).toByte() }
fun sha256(vararg parts: ByteArray): ByteArray = MessageDigest.getInstance("SHA-256").also { d -> parts.forEach { d.update(it) } }.digest()

/**
 * Message envelope. Immutable (signed) part: version, id, type, priority, lifetime, maxHops, senderPk, recipientKid, sealed payload.
 * Mutable (UNTRUSTED) part: hops, ageSec. Relays may change only the mutable part.
 */
class Envelope(
    val id: ByteArray, val type: Int, val prio: Int, val lifetimeSec: Long, val maxHops: Int,
    val senderPk: ByteArray, val recipientKid: ByteArray, val payload: ByteArray, val sig: ByteArray,
    val hops: Int, val ageSec: Long,
) {
    /** Canonical signed bytes (domain-separated by the caller). */
    fun signedBytes(): ByteArray = signedBytes(id, type, prio, lifetimeSec, maxHops, senderPk, recipientKid, payload)
    /** Hash of everything immutable, including the signature. Used to detect conflicting content for a known id. */
    fun contentHash(): ByteArray = sha256(signedBytes(), sig)
    fun withMutable(hops: Int, ageSec: Long) = Envelope(id, type, prio, lifetimeSec, maxHops, senderPk, recipientKid, payload, sig, hops, ageSec)

    fun encode(): ByteArray {
        val b = ByteBuffer.allocate(signedBytes().size + 64 + 5)
        b.put(signedBytes()).put(sig).put(hops.toByte()).putInt(ageSec.toInt())
        return b.array()
    }

    companion object {
        const val SIG_LEN = 64
        const val HEADER_FIXED = 1 + 16 + 1 + 1 + 4 + 1 + 32 + 8 + 2
        val DOMAIN = "WASL-ENV-1\u0000".toByteArray()
        const val SEAL_OVERHEAD = 48

        fun signedBytes(id: ByteArray, type: Int, prio: Int, lifetimeSec: Long, maxHops: Int, pk: ByteArray, kid: ByteArray, payload: ByteArray): ByteArray {
            val b = ByteBuffer.allocate(HEADER_FIXED + payload.size)
            b.put(Wasl.VERSION.toByte()).put(id).put(type.toByte()).put(prio.toByte()).putInt(lifetimeSec.toInt())
                .put(maxHops.toByte()).put(pk).put(kid).putShort(payload.size.toShort()).put(payload)
            return b.array()
        }

        /** Structural validation only (cheap). Signature is checked separately, after dedup and rate limits. */
        fun decode(raw: ByteArray, cfg: MeshConfig): Envelope {
            if (raw.size < HEADER_FIXED + SEAL_OVERHEAD + SIG_LEN + 5 || raw.size > HEADER_FIXED + cfg.maxPayload + SIG_LEN + 5)
                throw MalformedException("size")
            val b = ByteBuffer.wrap(raw)
            if ((b.get().toInt() and 0xff) != Wasl.VERSION) throw MalformedException("version")
            val id = ByteArray(16).also { b.get(it) }
            val type = b.get().toInt() and 0xff
            val prio = b.get().toInt() and 0xff
            val life = b.int.toLong() and 0xffffffffL
            val maxHops = b.get().toInt() and 0xff
            val pk = ByteArray(32).also { b.get(it) }
            val kid = ByteArray(8).also { b.get(it) }
            val plen = b.short.toInt() and 0xffff
            if (type != 1) throw MalformedException("type")
            if (prio > 3) throw MalformedException("priority")
            if (life == 0L || life > cfg.maxLifetimeSec) throw MalformedException("lifetime")
            if (maxHops == 0 || maxHops > cfg.maxHopLimit) throw MalformedException("maxHops")
            if (plen < SEAL_OVERHEAD + 1 || plen > cfg.maxPayload) throw MalformedException("payload size")
            if (b.remaining() != plen + SIG_LEN + 5) throw MalformedException("length")
            val payload = ByteArray(plen).also { b.get(it) }
            val sig = ByteArray(SIG_LEN).also { b.get(it) }
            val hops = b.get().toInt() and 0xff
            val age = b.int.toLong() and 0xffffffffL
            if (hops > maxHops) throw MalformedException("hops")
            return Envelope(id, type, prio, life, maxHops, pk, kid, payload, sig, hops, age)
        }
    }
}

/** Authoritative acknowledgment issued by the backend and signed with its pinned Ed25519 key. */
class Ack(val msgId: ByteArray, val state: Int, val seq: Long, val issuedAtSec: Long, val sig: ByteArray) {
    fun signedBytes(): ByteArray = signedBytes(msgId, state, seq, issuedAtSec)
    fun encode(): ByteArray = ByteBuffer.allocate(SIGNED_LEN + 64).put(signedBytes()).put(sig).array()

    companion object {
        const val SIGNED_LEN = 1 + 16 + 1 + 8 + 8
        const val LEN = SIGNED_LEN + 64
        val DOMAIN = "WASL-ACK-1\u0000".toByteArray()
        fun signedBytes(id: ByteArray, state: Int, seq: Long, issuedAt: Long): ByteArray =
            ByteBuffer.allocate(SIGNED_LEN).put(Wasl.VERSION.toByte()).put(id).put(state.toByte()).putLong(seq).putLong(issuedAt).array()

        fun decode(raw: ByteArray): Ack {
            if (raw.size != LEN) throw MalformedException("ack size")
            val b = ByteBuffer.wrap(raw)
            if ((b.get().toInt() and 0xff) != Wasl.VERSION) throw MalformedException("ack version")
            val id = ByteArray(16).also { b.get(it) }
            val state = b.get().toInt() and 0xff
            val seq = b.long
            val at = b.long
            val sig = ByteArray(64).also { b.get(it) }
            if (state !in Wasl.ST_PLATFORM_RECEIVED..Wasl.ST_RESOLVED) throw MalformedException("ack state")
            if (seq <= 0) throw MalformedException("ack seq")
            return Ack(id, state, seq, at, sig)
        }
    }
}

/** Item key used in inventories: kind 1 = message (seq 0), kind 2 = ack (seq = backend sequence). */
data class ItemKey(val kind: Int, val id: String, val seq: Long) {
    companion object { const val MSG = 1; const val ACK = 2; const val LEN = 1 + 16 + 8 }
}

fun encodeKeys(keys: List<ItemKey>): ByteArray {
    val b = ByteBuffer.allocate(1 + keys.size * ItemKey.LEN)
    b.put(keys.size.toByte())
    keys.forEach { b.put(it.kind.toByte()).put(it.id.unhex()).putLong(it.seq) }
    return b.array()
}

fun decodeKeys(raw: ByteArray, off: Int, max: Int): List<ItemKey> {
    if (raw.size < off + 1) throw MalformedException("keys")
    val n = raw[off].toInt() and 0xff
    if (n > max || raw.size != off + 1 + n * ItemKey.LEN) throw MalformedException("keys length")
    val b = ByteBuffer.wrap(raw, off + 1, raw.size - off - 1)
    return List(n) {
        val kind = b.get().toInt() and 0xff
        if (kind != ItemKey.MSG && kind != ItemKey.ACK) throw MalformedException("key kind")
        val id = ByteArray(16).also { b.get(it) }
        ItemKey(kind, id.hex(), b.long)
    }
}
