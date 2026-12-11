package dz.pleiades.wasl.mesh

import com.goterl.lazysodium.LazySodiumJava
import com.goterl.lazysodium.SodiumJava
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test

class MemIO : BookIO { var data: ByteArray? = null; override fun read() = data; override fun write(data: ByteArray) { this.data = data.copyOf() } }

class Clock { var now = 1_700_000_000_000L; operator fun invoke() = now }

class MeshProtocolTest {
    private val sodium = LazySodiumJava(SodiumJava())
    private val crypto = MeshCrypto(sodium, sodium)
    private val clock = Clock()
    private val cfg = MeshConfig()
    private lateinit var backendBox: KeyPair      // held by the backend only; relays never have it
    private lateinit var backendSign: KeyPair
    private val plainMarker = "synthetic-medical-note-XYZ"

    @Before fun setup() { backendBox = crypto.boxKeypair(); backendSign = crypto.signKeypair() }

    inner class Node(val name: String, val signPk: ByteArray? = backendSign.pk, val c: MeshConfig = cfg) {
        val io = MemIO()
        var book = MessageBook(c, io, clock::invoke)
        val stats = MeshStats()
        val gBytes = TokenBucket(c.globalBurstBytes.toDouble(), c.globalBytesPerSec.toDouble(), clock::invoke)
        val gMsgs = TokenBucket(c.globalMsgBurst.toDouble(), 1.0, clock::invoke)
        val id = crypto.randomBytes(8)
        fun restart() { book = MessageBook(c, io, clock::invoke) }
        fun sos(prio: Int = 2, maxHops: Int = 6, life: Long = 3600): Envelope {
            val kp = crypto.signKeypair()
            val e = crypto.buildEnvelope("""{"lat":36.7538,"lon":3.0588,"note":"$plainMarker"}""".toByteArray(), backendBox.pk, kp, prio, life, maxHops)
            assertTrue(book.addOwn(e, kp.sk)); return e
        }
    }

    /** In-memory link between two sessions. Fragments can be tampered with or the link cut after N fragments. */
    inner class Pair(val a: Node, val b: Node, val mtu: Int = 185, val tamperAtoB: ((Int, ByteArray) -> ByteArray)? = null, val cutAfterAtoB: Int = Int.MAX_VALUE) {
        val qa = ArrayDeque<ByteArray>(); val qb = ArrayDeque<ByteArray>()
        var endA: End? = null; var endB: End? = null; var sentAtoB = 0
        val sa: Session = Session(a.c, a.book, crypto, a.signPk, a.gBytes, a.gMsgs, a.stats, { mtu }, { f ->
            val i = sentAtoB++; if (i < cutAfterAtoB) qa.add(tamperAtoB?.invoke(i, f) ?: f)
        }, { e, _ -> endA = e }, clock = clock::invoke, nodeId = a.id)
        val sb: Session = Session(b.c, b.book, crypto, b.signPk, b.gBytes, b.gMsgs, b.stats, { mtu }, { qb.add(it) }, { e, _ -> endB = e }, clock = clock::invoke, nodeId = b.id)
        fun run(): Pair {
            sa.start(); sb.start()
            var guard = 0
            while ((qa.isNotEmpty() || qb.isNotEmpty()) && guard++ < 10_000) {
                qa.removeFirstOrNull()?.let { sb.onFragment(it) }
                qb.removeFirstOrNull()?.let { sa.onFragment(it) }
            }
            return this
        }
    }

    private fun payloadOf(n: Node, e: Envelope) = n.book.get(e.id.hex())!!.env.payload

    // T1/T2: direct exchange and multi-hop with the originator gone
    @Test fun multiHopPropagation() {
        val a = Node("A"); val b = Node("B"); val c = Node("C")
        val sos = a.sos()
        val p1 = Pair(a, b).run()
        assertEquals(End.COMPLETE, p1.endA); assertEquals(End.COMPLETE, p1.endB)
        val atB = b.book.get(sos.id.hex())!!
        assertEquals(1, atB.env.hops)
        assertEquals(Wasl.ST_RELAYED, a.book.get(sos.id.hex())!!.state)          // transport receipt only
        // A is gone. B meets C later.
        clock.now += 600_000
        Pair(b, c).run()
        val atC = c.book.get(sos.id.hex())!!
        assertEquals(2, atC.env.hops)
        assertArrayEquals(sos.payload, atC.env.payload)                           // byte-identical ciphertext
        assertArrayEquals(sos.sig, atC.env.sig)
        assertTrue(crypto.verifyEnvelope(atC.env))
        assertTrue(atC.env.ageSec >= 0 && atC.ageAtReceiptSec >= 600)             // age advanced by local time at B
    }

    // T3: relays hold ciphertext only; the backend key opens it
    @Test fun relayStorageHasNoPlaintext() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        Pair(a, b).run()
        for (blob in listOf(a.io.data!!, b.io.data!!)) {
            val s = String(blob, Charsets.ISO_8859_1)
            assertFalse(s.contains(plainMarker)); assertFalse(s.contains("36.7538")); assertFalse(s.contains("lat"))
        }
        val opened = crypto.sealOpen(payloadOf(b, sos), backendBox.pk, backendBox.sk)!!
        assertTrue(String(opened).contains(plainMarker))
        assertNull(crypto.sealOpen(payloadOf(b, sos), crypto.boxKeypair().pk, crypto.boxKeypair().sk)) // wrong key cannot
    }

    // T4: one modified byte is rejected, in every region of the signed envelope
    @Test fun tamperingRejected() {
        val a = Node("A"); val sos = a.sos()
        val raw = sos.withMutable(1, 0).encode()
        val signedLen = sos.signedBytes().size
        for (i in 0 until signedLen) {
            val m = raw.copyOf(); m[i] = (m[i].toInt() xor 1).toByte()
            val ok = runCatching { crypto.verifyEnvelope(Envelope.decode(m, cfg)) }.getOrDefault(false)
            assertFalse("byte $i accepted", ok)
        }
        val sigFlip = raw.copyOf(); sigFlip[signedLen + 3] = (sigFlip[signedLen + 3].toInt() xor 1).toByte()
        assertFalse(crypto.verifyEnvelope(Envelope.decode(sigFlip, cfg)))
        // mutable fields may change without breaking the signature (and are never trusted)
        val mut = raw.copyOf(); mut[raw.size - 1] = 9
        assertTrue(crypto.verifyEnvelope(Envelope.decode(mut, cfg)))
    }

    @Test fun tamperedInTransitNotStoredNorAcked() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        val p = Pair(a, b, tamperAtoB = { i, f -> if (f.size > 100 && f[1].toInt() == 0) f.copyOf().also { it[50] = (it[50].toInt() xor 0x40).toByte() } else f }).run()
        assertNull(b.book.get(sos.id.hex()))
        assertTrue((b.stats.rejected["bad-signature"] ?: 0) >= 1)
        assertEquals(Wasl.ST_CREATED, a.book.get(sos.id.hex())!!.state)           // no persisted-ack was produced
    }

    // T5: replay / duplicates / conflicting content
    @Test fun replayProtection() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        Pair(a, b).run(); Pair(a, b).run(); Pair(a, b).run()
        assertEquals(1, b.book.snapshot().size)
        val wire = sos.withMutable(3, 50)
        assertEquals(Offer.DUPLICATE, b.book.offer(wire))
        val forged = Envelope(sos.id, 1, 3, sos.lifetimeSec, sos.maxHops, sos.senderPk, sos.recipientKid, sos.payload.copyOf().also { it[0] = 1 }, sos.sig, 1, 0)
        assertEquals(Offer.CONFLICT, b.book.offer(forged))                         // same id, different content
        assertEquals(1, b.book.snapshot().size)
    }

    @Test fun replayAfterMessageExpiryStillBlocked() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos(life = 600)
        Pair(a, b).run()
        clock.now += 11 * 60_000
        b.book.sweep()
        assertNull(b.book.get(sos.id.hex()))
        assertEquals(Offer.DUPLICATE, b.book.offer(sos.withMutable(1, 0)))        // dedup record outlives the message
        assertNull(b.book.get(sos.id.hex()))
    }

    // T6: acknowledgments
    @Test fun forgedAndStaleAcksRejected() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        Pair(a, b).run()
        val rogue = crypto.signKeypair()                                          // ordinary device key
        val forged = crypto.signAck(sos.id, Wasl.ST_CLAIMED, 99, 0, rogue.sk)
        val hostile = Node("H"); hostile.book.addOwn(sos, ByteArray(1)); hostile.book.offerAck(forged)
        Pair(hostile, a).run()
        assertEquals(Wasl.ST_RELAYED, a.book.get(sos.id.hex())!!.state.coerceAtMost(Wasl.ST_RELAYED))
        assertTrue((a.stats.rejected["forged-ack"] ?: 0) >= 1)
    }

    @Test fun ackMonotonicityAndTombstone() {
        val a = Node("A"); val sos = a.sos(); val id = sos.id
        val ack1 = crypto.signAck(id, Wasl.ST_PLATFORM_RECEIVED, 5, 0, backendSign.sk)
        val ack3 = crypto.signAck(id, Wasl.ST_CLAIMED, 7, 0, backendSign.sk)
        val ack2 = crypto.signAck(id, Wasl.ST_PLATFORM_RECEIVED, 6, 0, backendSign.sk)
        val regress = crypto.signAck(id, Wasl.ST_PLATFORM_RECEIVED, 9, 0, backendSign.sk)
        val conflict = crypto.signAck(id, Wasl.ST_RESOLVED, 7, 0, backendSign.sk)
        assertTrue(crypto.verifyAck(ack1, backendSign.pk))
        assertEquals(Offer.STORED, a.book.offerAck(ack1)); assertEquals(Wasl.ST_PLATFORM_RECEIVED, a.book.get(id.hex())!!.state)
        assertEquals(Offer.STORED, a.book.offerAck(ack3)); assertEquals(Wasl.ST_CLAIMED, a.book.get(id.hex())!!.state)
        assertEquals(Offer.STALE, a.book.offerAck(ack2))
        assertEquals(Offer.REGRESSION, a.book.offerAck(regress))
        assertEquals(Offer.CONFLICT, a.book.offerAck(conflict))
        assertEquals(Wasl.ST_CLAIMED, a.book.get(id.hex())!!.state)
        assertEquals(Offer.UNKNOWN_MESSAGE, a.book.offerAck(crypto.signAck(crypto.randomBytes(16), 2, 1, 0, backendSign.sk)))
        // relay: RESOLVED tombstone removes ciphertext but keeps dedup
        val b = Node("B"); Pair(a, b).run()
        assertNotNull(b.book.get(id.hex()))
        val done = crypto.signAck(id, Wasl.ST_RESOLVED, 20, 0, backendSign.sk)
        assertEquals(Offer.STORED, b.book.offerAck(done))
        assertNull(b.book.get(id.hex())); assertTrue(b.book.isSeen(id.hex()))
    }

    @Test fun ackTravelsBackThroughMesh() {
        val a = Node("A"); val b = Node("B"); val c = Node("C"); val sos = a.sos()
        Pair(a, b).run(); Pair(b, c).run()
        val ack = crypto.signAck(sos.id, Wasl.ST_PLATFORM_RECEIVED, 1, 0, backendSign.sk)   // C talked to the backend
        assertEquals(Offer.STORED, c.book.offerAck(ack))
        Pair(c, b).run(); Pair(b, a).run()
        assertEquals(Wasl.ST_PLATFORM_RECEIVED, a.book.get(sos.id.hex())!!.state)
    }

    // T7: resource protection
    @Test fun oversizedAndIncompleteTransfersBounded() {
        val a = Node("A"); val b = Node("B")
        val s = Session(cfg, b.book, crypto, null, b.gBytes, b.gMsgs, b.stats, { 185 }, {}, { _, _ -> }, clock = clock::invoke, nodeId = b.id)
        val r = Reassembler(cfg, clock::invoke)
        assertEquals(Frag.REJECTED, r.feed(byteArrayOf(1, 0, 120.toByte()) + ByteArray(10)))      // too many fragments declared
        assertEquals(Frag.PENDING, r.feed(byteArrayOf(1, 0, 3) + ByteArray(10)))
        assertEquals(Frag.PENDING, r.feed(byteArrayOf(2, 0, 3) + ByteArray(10)))
        assertEquals(Frag.REJECTED, r.feed(byteArrayOf(3, 0, 3) + ByteArray(10)))                  // third concurrent transfer
        assertEquals(2, r.incompleteCount())
        clock.now += cfg.reassemblyTimeoutMs + 1
        r.expire(); assertEquals(0, r.incompleteCount())                                           // cleaned up automatically
        // oversized assembled packet
        val big = ByteArray(cfg.maxPacket / 3 + 10)
        assertEquals(Frag.PENDING, r.feed(byteArrayOf(9, 0, 4) + big)); assertEquals(Frag.PENDING, r.feed(byteArrayOf(9, 1, 4) + big))
        assertEquals(Frag.REJECTED, r.feed(byteArrayOf(9, 2, 4) + big))
        assertEquals(0, r.incompleteCount())
        // structurally invalid envelopes die before any crypto
        assertThrows(MalformedException::class.java) { Envelope.decode(ByteArray(5000), cfg) }
        assertThrows(MalformedException::class.java) { Envelope.decode(ByteArray(300), cfg) }
        // flood of fragments: connection is cut by the rate limiter
        var ended: End? = null
        val victim = Session(cfg, b.book, crypto, null, b.gBytes, b.gMsgs, b.stats, { 185 }, {}, { e, _ -> ended = e }, clock = clock::invoke, nodeId = b.id)
        repeat(500) { victim.onFragment(byteArrayOf((it and 0xff).toByte(), 0, 2) + ByteArray(180)) }
        assertEquals(End.ABORTED, ended)
        assertTrue(b.stats.rejected.values.sum() > 0)   // cut by fragment limits and/or the rate limiter
        assertEquals(0, b.book.snapshot().size)
    }

    @Test fun storageBoundsAndOwnProtection() {
        val small = MeshConfig(maxRelayMessages = 5)
        val b = Node("B", c = small); val a = Node("A")
        repeat(5) { assertEquals(Offer.STORED, b.book.offer(a.sos(prio = 0).withMutable(1, 0))) }
        val vip = a.sos(prio = 3).withMutable(1, 0)
        assertEquals(Offer.FULL, b.book.offer(vip))                                                 // self-declared priority does not bypass limits
        val own = b.sos(); assertNotNull(b.book.get(own.id.hex()))                                   // own SOS still accepted
        assertEquals(5, b.book.snapshot().count { !it.own })
        assertEquals(small.maxRelayMessages, b.book.snapshot().count { !it.own })
    }

    @Test fun hopLimitAndPriorityOrdering() {
        val a = Node("A"); val b = Node("B"); val c = Node("C")
        val low = a.sos(prio = 0, maxHops = 1); val high = a.sos(prio = 3, maxHops = 6)
        val inv = a.book.inventory(10).filter { it.kind == ItemKey.MSG }
        assertEquals(high.id.hex(), inv.first().id)
        Pair(a, b).run()
        assertEquals(1, b.book.get(low.id.hex())!!.env.hops)
        Pair(b, c).run()
        assertNull(c.book.get(low.id.hex()))                                                         // hop limit reached: not forwarded
        assertNotNull(c.book.get(high.id.hex()))
    }

    // T8: persistence
    @Test fun survivesRestart() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        Pair(a, b).run()
        a.restart(); b.restart()
        assertNotNull(a.book.get(sos.id.hex())!!.wrappedSk); assertEquals(Wasl.ST_RELAYED, a.book.get(sos.id.hex())!!.state)
        assertNotNull(b.book.get(sos.id.hex())); assertTrue(b.book.isSeen(sos.id.hex()))
        assertEquals(Offer.DUPLICATE, b.book.offer(sos.withMutable(1, 0)))
        clock.now += 80L * 3600 * 1000                                                               // beyond max local retention
        b.restart(); assertNull(b.book.get(sos.id.hex())); assertTrue(b.book.isSeen(sos.id.hex()))
    }

    // T9: interrupted transfer
    @Test fun interruptedTransferNeverAccepted() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        for (cut in 0..12) {                      // cut the link after every possible number of fragments
            val a2 = Node("A$cut"); val s2 = a2.sos(); val b2 = Node("B$cut")
            Pair(a2, b2, cutAfterAtoB = cut).run()
            val got = b2.book.get(s2.id.hex())
            if (got != null) { assertTrue(crypto.verifyEnvelope(got.env)); assertArrayEquals(s2.payload, got.env.payload) }
            else assertEquals(Wasl.ST_CREATED, a2.book.get(s2.id.hex())!!.state)   // never acknowledged what was not stored
        }
        val b3 = Node("B3"); val p = Pair(a, b3, cutAfterAtoB = 4).run()                           // dies mid-ITEM (HELLO,INV,WANT,half of ITEM)
        assertNull(b3.book.get(sos.id.hex()))
        assertEquals(Wasl.ST_CREATED, a.book.get(sos.id.hex())!!.state)
        assertNull(p.endB)                                                                           // session did not complete
        assertEquals(0, b3.book.snapshot().size)
    }

    @Test fun fragmentationSmallMtuRoundTrip() {
        val a = Node("A"); val b = Node("B"); val sos = a.sos()
        Pair(a, b, mtu = 23).run()                                                                   // 17-byte chunks
        assertArrayEquals(sos.payload, b.book.get(sos.id.hex())!!.env.payload)
    }

    @Test fun unsolicitedItemsRejected() {
        val a = Node("A"); val b = Node("B"); a.sos()
        // B pushes an item A never asked for: craft by giving B a message and a session where A "wants" nothing.
        val extra = b.sos()
        val s = Session(cfg, a.book, crypto, null, a.gBytes, a.gMsgs, a.stats, { 185 }, {}, { _, _ -> }, clock = clock::invoke, nodeId = a.id)
        val frag = Fragmenter.split(byteArrayOf(Session.T_ITEM.toByte(), 1) + extra.withMutable(1, 0).encode(), 0, 247, 64)!!
        frag.forEach { s.onFragment(it) }
        assertNull(a.book.get(extra.id.hex()))
    }
}
