package dz.pleiades.wasl.mesh

import java.util.UUID

/** All tunable limits in one place. Defaults are conservative hackathon values. */
data class MeshConfig(
    val maxPayload: Int = 512,              // sealed payload bytes inside an envelope
    val maxPacket: Int = 2048,              // largest reassembled link packet
    val maxFragments: Int = 64,
    val maxIncompleteTransfers: Int = 2,    // per connection
    val reassemblyTimeoutMs: Long = 10_000,
    val maxLifetimeSec: Long = 72 * 3600,   // signed lifetime upper bound
    val maxLocalRetentionSec: Long = 72 * 3600, // local clock cap even if remote age metadata lies
    val seenRetentionMs: Long = 7L * 24 * 3600 * 1000, // dedup records outlive any message
    val maxHopLimit: Int = 10,
    val maxRelayMessages: Int = 200,
    val maxRelayBytes: Int = 200_000,
    val maxOwnMessages: Int = 20,
    val maxSeen: Int = 4000,
    val maxAcks: Int = 500,
    val invMaxEntries: Int = 48,
    val maxWantPerSession: Int = 16,
    val maxItemsAcceptedPerSession: Int = 32,
    val perConnBurstBytes: Int = 24_000, val perConnBytesPerSec: Int = 6_000,
    val globalBurstBytes: Int = 96_000, val globalBytesPerSec: Int = 12_000,
    val globalMsgBurst: Int = 60, val globalMsgPerMin: Int = 120,
    val receiptTimeoutMs: Long = 6_000,
    val maxItemRetries: Int = 2,
    val sessionIdleTimeoutMs: Long = 20_000,
    val sessionMaxMs: Long = 90_000,
    val maxViolations: Int = 5,
    val connectTimeoutMs: Long = 15_000,
    val peerCooldownMs: Long = 25_000,
    val maxReconnectAttempts: Int = 2,
)

object Wasl {
    const val VERSION = 1
    val SERVICE_UUID: UUID = UUID.fromString("7a5e1000-0b1e-4c5a-9a1d-5741534c0001")
    val RX_UUID: UUID = UUID.fromString("7a5e1001-0b1e-4c5a-9a1d-5741534c0001")   // central -> peripheral (write)
    val TX_UUID: UUID = UUID.fromString("7a5e1002-0b1e-4c5a-9a1d-5741534c0001")   // peripheral -> central (notify)
    val CCCD_UUID: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    const val MANUFACTURER_ID = 0xFFFF // reserved "test" company id; carries only a random 4-byte node alias

    // Message states shown to the person. Only >= PLATFORM_RECEIVED requires a verified backend signature.
    const val ST_CREATED = 0
    const val ST_RELAYED = 1
    const val ST_PLATFORM_RECEIVED = 2
    const val ST_CLAIMED = 3
    const val ST_RESOLVED = 4
    val STATE_NAMES = listOf("CREATED", "RELAYED", "PLATFORM_RECEIVED", "CLAIMED", "RESOLVED")
}
