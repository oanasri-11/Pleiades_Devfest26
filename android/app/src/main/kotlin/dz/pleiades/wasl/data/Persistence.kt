package dz.pleiades.wasl.data

import android.content.Context
import dz.pleiades.wasl.model.*
import org.json.JSONArray
import org.json.JSONObject

/**
 * Device-local storage as JSON in private preferences. It stores only what the person typed and the step history;
 * it never stores another phone's packet content. The architecture's Room store replaces this when the protocol
 * module lands; the shapes stay the same so the swap does not touch the screens.
 */
class Persistence(context: Context) {
    private val sp = context.getSharedPreferences("gaith_state", Context.MODE_PRIVATE)

    fun loadRequests(): List<SosRequest> = runCatching {
        val a = JSONArray(sp.getString("requests", "[]"))
        List(a.length()) { requestOf(a.getJSONObject(it)) }
    }.getOrDefault(emptyList())

    fun saveRequests(requests: List<SosRequest>, clearDraft: Boolean = false) {
        val edit = sp.edit().putString("requests", JSONArray(requests.map { toJson(it) }).toString())
        if (clearDraft) edit.remove("draft")
        edit.apply()
    }

    fun loadDraft(): AidDraft = runCatching { draftOf(JSONObject(sp.getString("draft", "{}")!!)) }.getOrDefault(AidDraft())
    fun saveDraft(d: AidDraft) { sp.edit().putString("draft", toJson(d).toString()).apply() }

    fun loadSettings(): Settings = runCatching {
        val o = JSONObject(sp.getString("settings", "{}")!!)
        Settings(
            relayOn = o.optBoolean("relayOn"), relayPaused = o.optBoolean("relayPaused"),
            smsConsent = o.optBoolean("smsConsent"), ingressNumber = o.optString("ingressNumber"),
            gatewayConsent = o.optBoolean("gatewayConsent"), demoMode = o.optBoolean("demoMode"),
        )
    }.getOrDefault(Settings())

    fun saveSettings(s: Settings) {
        val o = JSONObject().put("relayOn", s.relayOn).put("relayPaused", s.relayPaused).put("smsConsent", s.smsConsent)
            .put("ingressNumber", s.ingressNumber).put("gatewayConsent", s.gatewayConsent).put("demoMode", s.demoMode)
        sp.edit().putString("settings", o.toString()).apply()
    }

    fun loadRescue(): RescueState = runCatching {
        val o = JSONObject(sp.getString("rescue", "{}")!!)
        val a = o.optJSONArray("items") ?: JSONArray()
        RescueState(
            enrolled = o.optBoolean("enrolled"), pinHash = o.optString("pinHash"), unlockedUntil = 0,
            items = List(a.length()) { rescueItemOf(a.getJSONObject(it)) },
        )
    }.getOrDefault(RescueState())

    fun saveRescue(r: RescueState) {
        val o = JSONObject().put("enrolled", r.enrolled).put("pinHash", r.pinHash)
            .put("items", JSONArray(r.items.map { toJson(it) }))
        sp.edit().putString("rescue", o.toString()).apply()
    }

    fun loadStats(): TransportStats = runCatching {
        val o = JSONObject(sp.getString("stats", "{}")!!)
        TransportStats(
            queued = o.optInt("queued"), uploadAttempts = o.optInt("uploadAttempts"),
            lastSyncAt = o.optLongOrNull("lastSyncAt"), returnQueue = o.optInt("returnQueue"),
            clusterSize = o.optInt("clusterSize"), lastInterClusterAt = o.optLongOrNull("lastInterClusterAt"),
            smsQueue = o.optInt("smsQueue"), replyMapSize = o.optInt("replyMapSize"),
            replyMapExpiryMin = o.optInt("replyMapExpiryMin"), rateLimited = o.optInt("rateLimited"),
        )
    }.getOrDefault(TransportStats())

    fun saveStats(s: TransportStats) {
        val o = JSONObject().put("queued", s.queued).put("uploadAttempts", s.uploadAttempts)
            .put("lastSyncAt", s.lastSyncAt ?: JSONObject.NULL).put("returnQueue", s.returnQueue)
            .put("clusterSize", s.clusterSize).put("lastInterClusterAt", s.lastInterClusterAt ?: JSONObject.NULL)
            .put("smsQueue", s.smsQueue).put("replyMapSize", s.replyMapSize)
            .put("replyMapExpiryMin", s.replyMapExpiryMin).put("rateLimited", s.rateLimited)
        sp.edit().putString("stats", o.toString()).apply()
    }

    /** Removes everything this app stored. Offered in settings and used by "erase this phone". */
    fun wipe() { sp.edit().clear().apply() }

    private fun JSONObject.optLongOrNull(k: String): Long? = if (has(k) && !isNull(k)) getLong(k) else null
    private fun JSONObject.optDoubleOrNull(k: String): Double? = if (has(k) && !isNull(k)) getDouble(k) else null
    private fun JSONObject.optIntOrNull(k: String): Int? = if (has(k) && !isNull(k)) getInt(k) else null
    private fun JSONObject.optStringOrNull(k: String): String? = if (has(k) && !isNull(k)) getString(k) else null

    private inline fun <reified E : Enum<E>> enumOf(s: String?, d: E): E = runCatching { enumValueOf<E>(s ?: "") }.getOrDefault(d)

    private fun toJson(r: SosRequest) = JSONObject()
        .put("id", r.id).put("ref", r.ref).put("createdAt", r.createdAt).put("category", r.category.name)
        .put("kind", r.kind.name)
        .put("urgency", r.urgency.name).put("people", r.people).put("locationSource", r.locationSource.name)
        .put("locationText", r.locationText ?: JSONObject.NULL).put("lat", r.lat ?: JSONObject.NULL)
        .put("lon", r.lon ?: JSONObject.NULL).put("accuracyM", r.accuracyM ?: JSONObject.NULL)
        .put("locationAt", r.locationAt ?: JSONObject.NULL).put("note", r.note).put("revision", r.revision)
        .put("ttl", r.ttlSeconds).put("withdrawalRequestedAt", r.withdrawalRequestedAt ?: JSONObject.NULL)
        .put("events", JSONArray(r.events.map {
            JSONObject().put("k", it.kind.name).put("c", it.carrier.name).put("at", it.at).put("d", it.detail ?: JSONObject.NULL)
        }))

    private fun requestOf(o: JSONObject): SosRequest {
        val ev = o.getJSONArray("events")
        return SosRequest(
            id = o.getString("id"), ref = o.getString("ref"), createdAt = o.getLong("createdAt"),
            category = enumOf(o.optString("category"), Category.OTHER), urgency = enumOf(o.optString("urgency"), Urgency.URGENT),
            people = o.optInt("people", 1), locationSource = enumOf(o.optString("locationSource"), LocationSource.UNKNOWN),
            locationText = o.optStringOrNull("locationText"), lat = o.optDoubleOrNull("lat"), lon = o.optDoubleOrNull("lon"),
            accuracyM = o.optIntOrNull("accuracyM"), locationAt = o.optLongOrNull("locationAt"), note = o.optString("note"),
            revision = o.optInt("revision", 1), ttlSeconds = o.optLong("ttl", 86_400),
            withdrawalRequestedAt = o.optLongOrNull("withdrawalRequestedAt"),
            kind = enumOf(o.optString("kind"), RequestKind.AID),
            events = List(ev.length()) {
                val e = ev.getJSONObject(it)
                StepEvent(enumOf(e.optString("k"), StepKind.CREATED), enumOf(e.optString("c"), Carrier.LOCAL), e.getLong("at"), e.optStringOrNull("d"))
            },
        )
    }

    private fun toJson(d: AidDraft) = JSONObject()
        .put("step", d.step).put("category", d.category?.name ?: JSONObject.NULL).put("urgency", d.urgency.name)
        .put("people", d.people).put("locationSource", d.locationSource?.name ?: JSONObject.NULL)
        .put("locationText", d.locationText).put("lat", d.lat ?: JSONObject.NULL).put("lon", d.lon ?: JSONObject.NULL)
        .put("accuracyM", d.accuracyM ?: JSONObject.NULL).put("locationAt", d.locationAt ?: JSONObject.NULL).put("gpsConfirmed", d.gpsConfirmed).put("note", d.note)

    private fun draftOf(o: JSONObject) = AidDraft(
        step = o.optInt("step"), category = o.optStringOrNull("category")?.let { enumOf(it, Category.OTHER) },
        urgency = enumOf(o.optString("urgency"), Urgency.URGENT), people = o.optInt("people", 1),
        locationSource = o.optStringOrNull("locationSource")?.let { enumOf(it, LocationSource.UNKNOWN) },
        locationText = o.optString("locationText"), lat = o.optDoubleOrNull("lat"), lon = o.optDoubleOrNull("lon"),
        accuracyM = o.optIntOrNull("accuracyM"), locationAt = o.optLongOrNull("locationAt"),
        gpsConfirmed = o.optBoolean("gpsConfirmed"), note = o.optString("note"),
    )

    private fun toJson(i: RescueItem) = JSONObject()
        .put("id", i.id).put("ref", i.ref).put("category", i.category.name).put("urgency", i.urgency.name)
        .put("region", i.region).put("locationText", i.locationText).put("locationAgeMin", i.locationAgeMin)
        .put("people", i.people).put("note", i.note).put("receivedAt", i.receivedAt).put("eligible", i.eligible)
        .put("action", i.action.name).put("actionAt", i.actionAt ?: JSONObject.NULL).put("sync", i.sync.name)

    private fun rescueItemOf(o: JSONObject) = RescueItem(
        id = o.getString("id"), ref = o.getString("ref"), category = enumOf(o.optString("category"), Category.OTHER),
        urgency = enumOf(o.optString("urgency"), Urgency.URGENT), region = o.optString("region"),
        locationText = o.optString("locationText"), locationAgeMin = o.optInt("locationAgeMin"), people = o.optInt("people", 1),
        note = o.optString("note"), receivedAt = o.getLong("receivedAt"), eligible = o.optBoolean("eligible"),
        action = enumOf(o.optString("action"), RescueAction.NONE), actionAt = o.optLongOrNull("actionAt"),
        sync = enumOf(o.optString("sync"), RescueSync.SAVED_ON_DEVICE),
    )
}
