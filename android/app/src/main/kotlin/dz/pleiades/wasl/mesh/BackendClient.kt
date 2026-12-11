package dz.pleiades.wasl.mesh

import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class UploadResult(val acceptedIds: List<String>, val duplicateIds: List<String>, val rejectedIds: List<String>, val acks: List<ByteArray>)

/**
 * Integration interface to the backend. The current backend does NOT implement packet ingestion yet (see MESH_SECURITY.md,
 * "Backend contract"), so [HttpBackendClient] reports a clear blocker instead of pretending to sync.
 * Anonymous: no account or token is needed to upload sealed packets.
 */
interface BackendClient {
    fun configured(): Boolean
    /** Uploads sealed envelopes (ciphertext only). Throws [BackendException] on failure. */
    fun upload(envelopes: List<Envelope>): UploadResult
    /** Fetches signed acknowledgments with seq > [sinceSeq]. */
    fun fetchAcks(sinceSeq: Long): List<ByteArray>
}

class BackendException(msg: String, val blocker: Boolean = false) : Exception(msg)

class HttpBackendClient(private val baseUrl: String) : BackendClient {
    override fun configured() = baseUrl.startsWith("https://") || (dz.pleiades.wasl.BuildConfig.DEBUG && baseUrl.startsWith("http://"))

    private fun call(method: String, path: String, body: JSONObject?, idem: String?): JSONObject {
        if (!configured()) throw BackendException("backend URL not configured (https required)", blocker = true)
        val c = URL(baseUrl.trimEnd('/') + path).openConnection() as HttpURLConnection
        try {
            c.requestMethod = method; c.connectTimeout = 10_000; c.readTimeout = 15_000
            c.setRequestProperty("Accept", "application/json")
            if (idem != null) c.setRequestProperty("Idempotency-Key", idem)
            if (body != null) { c.doOutput = true; c.setRequestProperty("Content-Type", "application/json"); c.outputStream.use { it.write(body.toString().toByteArray()) } }
            val code = c.responseCode
            if (code == 404 || code == 405) throw BackendException("backend has no /offline packet endpoint yet (HTTP $code)", blocker = true)
            if (code !in 200..299) throw BackendException("HTTP $code")
            return JSONObject(c.inputStream.bufferedReader().use { it.readText() })
        } finally { c.disconnect() }
    }

    override fun upload(envelopes: List<Envelope>): UploadResult {
        val arr = JSONArray(); envelopes.forEach { arr.put(JSONObject().put("id", it.id.hex()).put("envelope", Base64.encodeToString(it.withMutable(0, 0).encode(), Base64.NO_WRAP))) }
        val idem = sha256(*envelopes.map { it.id }.toTypedArray()).hex()
        val r = call("POST", "/offline/packets", JSONObject().put("packets", arr), idem)
        val acc = ArrayList<String>(); val dup = ArrayList<String>(); val rej = ArrayList<String>()
        val res = r.optJSONArray("results") ?: JSONArray()
        for (i in 0 until res.length()) {
            val o = res.getJSONObject(i)
            when (o.optString("status")) { "accepted" -> acc; "duplicate" -> dup; else -> rej }.add(o.optString("id"))
        }
        return UploadResult(acc, dup, rej, parseAcks(r))
    }

    override fun fetchAcks(sinceSeq: Long) = parseAcks(call("GET", "/offline/acks?since_seq=$sinceSeq", null, null))

    private fun parseAcks(r: JSONObject): List<ByteArray> {
        val a = r.optJSONArray("acks") ?: return emptyList()
        return List(a.length()) { Base64.decode(a.getString(it), Base64.DEFAULT) }
    }
}
