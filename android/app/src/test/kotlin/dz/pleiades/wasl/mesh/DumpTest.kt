package dz.pleiades.wasl.mesh
import com.goterl.lazysodium.LazySodiumJava
import com.goterl.lazysodium.SodiumJava
import org.junit.Test
class DumpTest { @Test fun dump() {
    val s = LazySodiumJava(SodiumJava()); val c = MeshCrypto(s, s)
    val kf = java.io.File("/home/ayoub/Projects/Programming/DevFest/app/Pleiades_Devfest26/demo/demo_keys.json").readText()
    val boxSk = java.util.Base64.getDecoder().decode(Regex("\"box\": \"([^\"]+)\"").find(kf)!!.groupValues[1])
    val pk = ByteArray(32); com.goterl.lazysodium.SodiumJava().crypto_scalarmult_base(pk, boxSk)
    val e = c.buildEnvelope("""{"note":"hello from kotlin"}""".toByteArray(), pk, c.signKeypair(), 2, 3600, 6).withMutable(2, 0)
    java.io.File("/tmp/claude-1000/s/271828920641/scratchpad/env.b64").writeText(java.util.Base64.getEncoder().encodeToString(e.encode()))
} }
