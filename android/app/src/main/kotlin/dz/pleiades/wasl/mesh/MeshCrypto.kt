package dz.pleiades.wasl.mesh

import com.goterl.lazysodium.interfaces.Box
import com.goterl.lazysodium.interfaces.Sign
import java.security.SecureRandom

/** Wraps a private key for storage at rest. The Android implementation uses an Android Keystore AES-GCM key. */
interface KeyWrapper {
    fun wrap(plain: ByteArray): ByteArray
    fun unwrap(blob: ByteArray): ByteArray
}

class KeyPair(val pk: ByteArray, val sk: ByteArray)

/**
 * The only place that touches libsodium. No custom algorithms: crypto_box_seal (X25519 + XSalsa20-Poly1305),
 * Ed25519 detached signatures. [sodium] is any LazySodium instance (Android or JVM) - it implements both Native interfaces.
 */
class MeshCrypto(private val box: Box.Native, private val sign: Sign.Native) {
    private val rnd = SecureRandom()
    fun randomBytes(n: Int) = ByteArray(n).also { rnd.nextBytes(it) }

    fun signKeypair(): KeyPair {
        val pk = ByteArray(32); val sk = ByteArray(64)
        check(sign.cryptoSignKeypair(pk, sk)) { "sign keypair" }
        return KeyPair(pk, sk)
    }

    /** Test/tooling only: a backend-style box keypair. The app never holds the real backend private key. */
    fun boxKeypair(): KeyPair {
        val pk = ByteArray(32); val sk = ByteArray(32)
        check(box.cryptoBoxKeypair(pk, sk)) { "box keypair" }
        return KeyPair(pk, sk)
    }

    fun seal(plain: ByteArray, recipientPk: ByteArray): ByteArray {
        require(recipientPk.size == 32)
        val out = ByteArray(plain.size + Envelope.SEAL_OVERHEAD)
        check(box.cryptoBoxSeal(out, plain, plain.size.toLong(), recipientPk)) { "seal" }
        return out
    }

    /** Backend side (and tests). Not used by the relay/originator code paths. */
    fun sealOpen(cipher: ByteArray, pk: ByteArray, sk: ByteArray): ByteArray? {
        if (cipher.size <= Envelope.SEAL_OVERHEAD) return null
        val out = ByteArray(cipher.size - Envelope.SEAL_OVERHEAD)
        return if (box.cryptoBoxSealOpen(out, cipher, cipher.size.toLong(), pk, sk)) out else null
    }

    private fun sig(domain: ByteArray, data: ByteArray, sk: ByteArray): ByteArray {
        val msg = domain + data
        val s = ByteArray(64)
        check(sign.cryptoSignDetached(s, msg, msg.size.toLong(), sk)) { "sign" }
        return s
    }

    private fun ver(domain: ByteArray, data: ByteArray, sig: ByteArray, pk: ByteArray): Boolean {
        if (sig.size != 64 || pk.size != 32) return false
        val msg = domain + data
        return sign.cryptoSignVerifyDetached(sig, msg, msg.size, pk)
    }

    fun keyId(boxPk: ByteArray): ByteArray = sha256(boxPk).copyOf(8)

    /** Builds and signs a new envelope with a request-specific signing key. */
    fun buildEnvelope(
        payloadPlain: ByteArray, backendBoxPk: ByteArray, signKp: KeyPair, prio: Int, lifetimeSec: Long, maxHops: Int,
    ): Envelope {
        val id = randomBytes(16)
        val sealed = seal(payloadPlain, backendBoxPk)
        val kid = keyId(backendBoxPk)
        val signed = Envelope.signedBytes(id, 1, prio, lifetimeSec, maxHops, signKp.pk, kid, sealed)
        return Envelope(id, 1, prio, lifetimeSec, maxHops, signKp.pk, kid, sealed, sig(Envelope.DOMAIN, signed, signKp.sk), 0, 0)
    }

    fun verifyEnvelope(e: Envelope): Boolean = ver(Envelope.DOMAIN, e.signedBytes(), e.sig, e.senderPk)

    fun signAck(msgId: ByteArray, state: Int, seq: Long, issuedAt: Long, backendSignSk: ByteArray): Ack {
        val sg = sig(Ack.DOMAIN, Ack.signedBytes(msgId, state, seq, issuedAt), backendSignSk)
        return Ack(msgId, state, seq, issuedAt, sg)
    }

    fun verifyAck(a: Ack, backendSignPk: ByteArray): Boolean = ver(Ack.DOMAIN, a.signedBytes(), a.sig, backendSignPk)
}
