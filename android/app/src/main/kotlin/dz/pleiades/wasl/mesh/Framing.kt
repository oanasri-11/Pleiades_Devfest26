package dz.pleiades.wasl.mesh

/** Token bucket with an injectable clock. Used for per-connection and global reception limits. */
class TokenBucket(private val capacity: Double, private val perSec: Double, private val clock: () -> Long) {
    private var tokens = capacity
    private var last = clock()
    @Synchronized fun tryTake(n: Int): Boolean {
        val now = clock()
        tokens = minOf(capacity, tokens + (now - last) / 1000.0 * perSec); last = now
        if (tokens < n) return false
        tokens -= n; return true
    }
}

/** Splits packets into fragments: [xfer u8][idx u8][total u8][data]. [chunk] is derived from the negotiated MTU. */
object Fragmenter {
    const val HDR = 3
    fun split(packet: ByteArray, xfer: Int, mtu: Int, maxFragments: Int): List<ByteArray>? {
        val chunk = (mtu - 3 - HDR).coerceAtLeast(1)
        val total = (packet.size + chunk - 1) / chunk
        if (total == 0 || total > maxFragments) return null
        return List(total) { i ->
            val from = i * chunk; val to = minOf(packet.size, from + chunk)
            byteArrayOf(xfer.toByte(), i.toByte(), total.toByte()) + packet.copyOfRange(from, to)
        }
    }
}

enum class Frag { PENDING, COMPLETE, REJECTED }

/** Bounded reassembly: limits concurrent transfers, fragment count, bytes per packet, and age. Incomplete transfers are discarded. */
class Reassembler(private val cfg: MeshConfig, private val clock: () -> Long) {
    private class Xfer(val total: Int, val started: Long) { val parts = arrayOfNulls<ByteArray>(total); var got = 0; var bytes = 0 }
    private val open = HashMap<Int, Xfer>()
    var completed: ByteArray? = null; private set
    var dropped = 0; private set

    fun incompleteCount() = open.size

    fun expire(): Int {
        val now = clock(); val dead = open.filterValues { now - it.started > cfg.reassemblyTimeoutMs }.keys
        dead.forEach { open.remove(it) }; dropped += dead.size; return dead.size
    }

    fun feed(frag: ByteArray): Frag {
        expire()
        if (frag.size <= Fragmenter.HDR) return Frag.REJECTED
        val xfer = frag[0].toInt() and 0xff; val idx = frag[1].toInt() and 0xff; val total = frag[2].toInt() and 0xff
        if (total == 0 || total > cfg.maxFragments || idx >= total) return Frag.REJECTED
        var x = open[xfer]
        if (x == null) {
            if (open.size >= cfg.maxIncompleteTransfers) return Frag.REJECTED
            x = Xfer(total, clock()); open[xfer] = x
        }
        if (x.total != total) { open.remove(xfer); dropped++; return Frag.REJECTED }
        if (x.parts[idx] != null) return Frag.PENDING // duplicate fragment ignored
        val data = frag.copyOfRange(Fragmenter.HDR, frag.size)
        if (x.bytes + data.size > cfg.maxPacket) { open.remove(xfer); dropped++; return Frag.REJECTED }
        x.parts[idx] = data; x.got++; x.bytes += data.size
        if (x.got < x.total) return Frag.PENDING
        open.remove(xfer)
        val out = ByteArray(x.bytes); var o = 0
        for (p in x.parts) { p!!.copyInto(out, o); o += p.size }
        completed = out
        return Frag.COMPLETE
    }
}
