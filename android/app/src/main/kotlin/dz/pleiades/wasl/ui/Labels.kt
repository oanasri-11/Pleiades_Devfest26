package dz.pleiades.wasl.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import dz.pleiades.wasl.R
import dz.pleiades.wasl.model.*
import dz.pleiades.wasl.ui.components.Tone
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Latin digits with Arabic text, matching the web. Dates and times are always isolated runs in the UI. */
private val AR = Locale.forLanguageTag("ar-DZ-u-nu-latn")

fun clock(ms: Long): String = SimpleDateFormat("HH:mm", AR).format(Date(ms))
/** A fixed 24-hour day and time, isolated so it never reorders inside Arabic text. */
fun dayClock(ms: Long): String = "\u2066" + SimpleDateFormat("yyyy-MM-dd HH:mm", AR).format(Date(ms)) + "\u2069"

@Composable
fun ago(ms: Long, now: Long): String {
    val m = ((now - ms) / 60_000).coerceAtLeast(0)
    return when {
        m < 1 -> stringResource(R.string.ago_now)
        m < 60 -> stringResource(R.string.ago_min, m.toInt())
        m < 1440 -> stringResource(R.string.ago_hour, (m / 60).toInt())
        else -> stringResource(R.string.ago_day, (m / 1440).toInt())
    }
}

@Composable fun Category.label() = stringResource(when (this) {
    Category.WATER -> R.string.cat_water; Category.FOOD -> R.string.cat_food; Category.MEDICAL -> R.string.cat_medical
    Category.SHELTER -> R.string.cat_shelter; Category.RESCUE -> R.string.cat_rescue; Category.OTHER -> R.string.cat_other
})

@Composable fun Urgency.label() = stringResource(when (this) {
    Urgency.NORMAL -> R.string.urg_normal; Urgency.URGENT -> R.string.urg_urgent; Urgency.LIFE_THREATENING -> R.string.urg_life
})

@Composable fun Carrier.label() = stringResource(when (this) {
    Carrier.LOCAL -> R.string.carrier_local; Carrier.NEARBY -> R.string.carrier_nearby
    Carrier.SMS -> R.string.carrier_sms; Carrier.NETWORK -> R.string.carrier_network
})

@Composable fun Authority.label() = stringResource(when (this) {
    Authority.TRANSPORT -> R.string.auth_transport; Authority.PLATFORM -> R.string.auth_platform
    Authority.FIELD -> R.string.auth_field; Authority.VERIFIED -> R.string.auth_verified
})

fun Authority.tone() = when (this) {
    Authority.TRANSPORT -> Tone.INFO; Authority.PLATFORM -> Tone.OK; Authority.FIELD -> Tone.WARN; Authority.VERIFIED -> Tone.OK
}

/** The full sentence for a step, worded so it never claims more than the step proves. */
@Composable fun StepKind.sentence() = stringResource(when (this) {
    StepKind.CREATED -> R.string.step_created
    StepKind.NEARBY_CUSTODY -> R.string.step_nearby
    StepKind.SMS_SENT -> R.string.step_sms_sent
    StepKind.SMS_DELIVERY_REPORT -> R.string.step_sms_report
    StepKind.GATEWAY_RECEIPT -> R.string.step_gateway
    StepKind.PLATFORM_RECEIPT -> R.string.step_platform
    StepKind.RESCUE_CLAIM -> R.string.step_rescue_claim
    StepKind.PLATFORM_CLAIM -> R.string.step_platform_claim
    StepKind.IN_PROGRESS -> R.string.step_in_progress
    StepKind.PARTIAL_HELP -> R.string.step_partial
    StepKind.VERIFIED_CLOSED -> R.string.step_closed
    StepKind.WITHDRAWAL_CLOSED -> R.string.step_withdrawn
})

@Composable fun Headline.title() = stringResource(when (this) {
    Headline.STORED -> R.string.hl_stored; Headline.NEARBY -> R.string.hl_nearby; Headline.SMS_HANDED -> R.string.hl_sms_handed
    Headline.SMS_REPORT -> R.string.hl_sms_report; Headline.GATEWAY -> R.string.hl_gateway; Headline.PLATFORM -> R.string.hl_platform
    Headline.RESCUE_CLAIM -> R.string.hl_rescue_claim; Headline.PLATFORM_CLAIM -> R.string.hl_platform_claim
    Headline.IN_PROGRESS -> R.string.hl_in_progress; Headline.PARTIAL -> R.string.hl_partial; Headline.CLOSED -> R.string.hl_closed
    Headline.WITHDRAWN -> R.string.hl_withdrawn; Headline.NO_ROUTE -> R.string.hl_no_route; Headline.EXPIRED -> R.string.hl_expired
})

fun Headline.tone() = when (this) {
    Headline.STORED, Headline.NEARBY, Headline.SMS_HANDED, Headline.SMS_REPORT, Headline.GATEWAY -> Tone.INFO
    Headline.PLATFORM, Headline.PLATFORM_CLAIM, Headline.IN_PROGRESS, Headline.PARTIAL, Headline.CLOSED -> Tone.OK
    Headline.RESCUE_CLAIM, Headline.NO_ROUTE -> Tone.WARN
    Headline.EXPIRED -> Tone.ERR
    Headline.WITHDRAWN -> Tone.MUTE
}

fun StepKind.tone() = when (authority) {
    Authority.TRANSPORT -> Tone.INFO; Authority.PLATFORM -> Tone.OK; Authority.FIELD -> Tone.WARN; Authority.VERIFIED -> Tone.OK
}

@Composable fun Layer.label() = stringResource(when (this) {
    Layer.NETWORK -> R.string.layer_network; Layer.SMS -> R.string.layer_sms; Layer.MESH -> R.string.layer_mesh
})

@Composable fun Block.reason() = stringResource(when (this) {
    Block.NONE -> R.string.block_none
    Block.NO_NETWORK -> R.string.block_no_network
    Block.NO_CELLULAR -> R.string.block_no_cellular
    Block.NO_CONSENT -> R.string.block_no_consent
    Block.NO_INGRESS_NUMBER -> R.string.block_no_ingress
    Block.NO_SMS_PERMISSION -> R.string.block_no_sms_perm
    Block.RELAY_OFF -> R.string.block_relay_off
    Block.RELAY_PAUSED -> R.string.block_relay_paused
    Block.NO_NEARBY_PERMISSION -> R.string.block_no_nearby_perm
})

@Composable fun RescueSync.label() = stringResource(when (this) {
    RescueSync.SAVED_ON_DEVICE -> R.string.sync_saved; RescueSync.SYNCED_FOR_REVIEW -> R.string.sync_synced; RescueSync.CONFLICT -> R.string.sync_conflict
})

fun RescueSync.tone() = when (this) {
    RescueSync.SAVED_ON_DEVICE -> Tone.WARN; RescueSync.SYNCED_FOR_REVIEW -> Tone.OK; RescueSync.CONFLICT -> Tone.ERR
}

@Composable fun dz.pleiades.wasl.data.Msg.text() = stringResource(when (this) {
    dz.pleiades.wasl.data.Msg.REQUEST_STORED -> R.string.msg_stored
    dz.pleiades.wasl.data.Msg.DRAFT_KEPT -> R.string.msg_draft_kept
    dz.pleiades.wasl.data.Msg.WITHDRAWAL_REQUESTED -> R.string.msg_withdrawal
    dz.pleiades.wasl.data.Msg.RESENT -> R.string.msg_resent
    dz.pleiades.wasl.data.Msg.SYNC_NO_NETWORK -> R.string.msg_sync_no_network
    dz.pleiades.wasl.data.Msg.SYNC_NOT_AVAILABLE -> R.string.msg_sync_na
    dz.pleiades.wasl.data.Msg.SYNC_DONE -> R.string.msg_sync_done
    dz.pleiades.wasl.data.Msg.PIN_WRONG -> R.string.msg_pin_wrong
    dz.pleiades.wasl.data.Msg.PIN_TOO_SHORT -> R.string.msg_pin_short
    dz.pleiades.wasl.data.Msg.RESCUE_ENROLLED -> R.string.msg_rescue_enrolled
    dz.pleiades.wasl.data.Msg.RESCUE_LOCKED -> R.string.msg_rescue_locked
    dz.pleiades.wasl.data.Msg.CLAIM_SAVED -> R.string.msg_claim_saved
    dz.pleiades.wasl.data.Msg.OUTCOME_SAVED -> R.string.msg_outcome_saved
    dz.pleiades.wasl.data.Msg.ERASED -> R.string.msg_erased
    dz.pleiades.wasl.data.Msg.GPS_FAILED -> R.string.msg_gps_failed
})
