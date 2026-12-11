package dz.pleiades.wasl.model

/** What the person needs. Labels live in resources; the key is what gets stored and (later) signed. */
enum class Category { WATER, FOOD, MEDICAL, SHELTER, RESCUE, OTHER }

/** As reported by the person. It is never recomputed by the app. */
enum class Urgency { NORMAL, URGENT, LIFE_THREATENING }

enum class LocationSource { GPS, LANDMARK, UNKNOWN }

enum class RequestKind { AID, SOS }

/** Which carrier a step travelled on. Always shown next to the step. */
enum class Carrier { LOCAL, NEARBY, SMS, NETWORK }

/** What kind of evidence a step is. A transport step is never a response; a field claim is provisional. */
enum class Authority { TRANSPORT, PLATFORM, FIELD, VERIFIED }

/**
 * Steps in a request's life. [rank] orders by how much the step proves, not by when it arrived:
 * a late transport receipt can never replace a response.
 */
enum class StepKind(val authority: Authority, val rank: Int) {
    CREATED(Authority.TRANSPORT, 0),
    NEARBY_CUSTODY(Authority.TRANSPORT, 1),
    SMS_SENT(Authority.TRANSPORT, 1),
    SMS_DELIVERY_REPORT(Authority.TRANSPORT, 2),
    GATEWAY_RECEIPT(Authority.TRANSPORT, 3),
    PLATFORM_RECEIPT(Authority.PLATFORM, 4),
    RESCUE_CLAIM(Authority.FIELD, 5),
    PLATFORM_CLAIM(Authority.PLATFORM, 6),
    IN_PROGRESS(Authority.PLATFORM, 7),
    PARTIAL_HELP(Authority.PLATFORM, 8),
    VERIFIED_CLOSED(Authority.VERIFIED, 10),
    WITHDRAWAL_CLOSED(Authority.VERIFIED, 10),
}

data class StepEvent(
    val kind: StepKind,
    val carrier: Carrier,
    val at: Long,
    /** Free text such as a clock-uncertainty note; never packet content. */
    val detail: String? = null,
)

data class SosRequest(
    val id: String,
    /** Short readable reference shown to the person and read out when asking about the request. */
    val ref: String,
    val createdAt: Long,
    val category: Category,
    val urgency: Urgency,
    val people: Int,
    val locationSource: LocationSource,
    val locationText: String?,
    val lat: Double?,
    val lon: Double?,
    val accuracyM: Int?,
    val locationAt: Long?,
    val note: String,
    val revision: Int = 1,
    val ttlSeconds: Long = 86_400,
    val events: List<StepEvent> = emptyList(),
    val withdrawalRequestedAt: Long? = null,
    val kind: RequestKind = RequestKind.AID,
)

/** The unsent form. Kept on disk so an interrupted permission prompt or a killed process loses nothing. */
data class AidDraft(
    val step: Int = 0,
    val category: Category? = null,
    val urgency: Urgency = Urgency.URGENT,
    val people: Int = 1,
    val locationSource: LocationSource? = null,
    val locationText: String = "",
    val lat: Double? = null,
    val lon: Double? = null,
    val accuracyM: Int? = null,
    val locationAt: Long? = null,
    /** A GPS fix is only used after the person confirms it. */
    val gpsConfirmed: Boolean = false,
    val note: String = "",
)

/** Radios and consent as the person set them. */
data class Settings(
    val relayOn: Boolean = false,
    val relayPaused: Boolean = false,
    val smsConsent: Boolean = false,
    val ingressNumber: String = "",
    val gatewayConsent: Boolean = false,
    val demoMode: Boolean = false,
)

/** Reported by the platform, never decided by this app. */
enum class RescueSync { SAVED_ON_DEVICE, SYNCED_FOR_REVIEW, CONFLICT }
enum class RescueAction { NONE, CLAIMED, OUTCOME }

data class RescueItem(
    val id: String,
    val ref: String,
    val category: Category,
    val urgency: Urgency,
    val region: String,
    val locationText: String,
    val locationAgeMin: Int,
    val people: Int,
    val note: String,
    val receivedAt: Long,
    /** Whether this credential's roster covers the request. When false the details stay sealed. */
    val eligible: Boolean,
    val action: RescueAction = RescueAction.NONE,
    val actionAt: Long? = null,
    val sync: RescueSync = RescueSync.SAVED_ON_DEVICE,
)

data class RescueState(
    val enrolled: Boolean = false,
    val pinHash: String = "",
    val unlockedUntil: Long = 0,
    val items: List<RescueItem> = emptyList(),
)

/** Opaque transport metadata. The gateway screens show these counts and nothing from inside a packet. */
data class TransportStats(
    val queued: Int = 0,
    val uploadAttempts: Int = 0,
    val lastSyncAt: Long? = null,
    val returnQueue: Int = 0,
    val clusterSize: Int = 0,
    val lastInterClusterAt: Long? = null,
    val smsQueue: Int = 0,
    val replyMapSize: Int = 0,
    val replyMapExpiryMin: Int = 0,
    val rateLimited: Int = 0,
)
