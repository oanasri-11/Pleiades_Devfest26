package dz.pleiades.wasl.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.LockOpen
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.data.UiState
import dz.pleiades.wasl.model.*
import dz.pleiades.wasl.ui.*
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.theme.G
import kotlinx.coroutines.delay

private fun unlocked(s: UiState) = s.rescue.enrolled && s.rescue.unlockedUntil > s.now

/**
 * Local unlock. A rescue device holds a credential issued for a region; until it is unlocked nothing about any request is shown.
 * The 5-minute window renews while the person is working and ends on lock, process exit or inactivity.
 */
@Composable
fun RescueGateScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    var pin by remember { mutableStateOf("") }
    var pin2 by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    val tooShort = stringResource(R.string.msg_pin_short)
    val mismatch = stringResource(R.string.rescue_pin_mismatch)
    val wrong = stringResource(R.string.msg_pin_wrong)
    LaunchedEffect(s.rescue.unlockedUntil, s.rescue.enrolled) { if (unlocked(s)) nav.replace(Route.RescueInbox) }
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.rescue_title), onBack = { nav.back() })
        Page {
            if (!s.rescue.enrolled) {
                Text(stringResource(R.string.rescue_enroll_intro), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
                Banner(stringResource(R.string.rescue_provisional), Tone.WARN, title = stringResource(R.string.rescue_provisional_title))
                Field(stringResource(R.string.rescue_pin_new), pin, { pin = it.filter(Char::isDigit).take(8); error = null }, keyboard = KeyboardType.NumberPassword, isLtr = true, hint = stringResource(R.string.rescue_pin_hint), error = error, visual = true)
                Field(stringResource(R.string.rescue_pin_repeat), pin2, { pin2 = it.filter(Char::isDigit).take(8); error = null }, keyboard = KeyboardType.NumberPassword, isLtr = true, visual = true)
                GButton(stringResource(R.string.rescue_enroll), {
                    error = when { pin.length < 4 -> tooShort; pin != pin2 -> mismatch; else -> null }
                    if (error == null) vm.enrollRescue(pin)
                }, icon = Icons.Rounded.Lock)
            } else {
                Text(stringResource(R.string.rescue_unlock_intro), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
                Field(stringResource(R.string.rescue_pin), pin, { pin = it.filter(Char::isDigit).take(8); error = null }, keyboard = KeyboardType.NumberPassword, isLtr = true, error = error, visual = true)
                GButton(stringResource(R.string.rescue_unlock), { if (!vm.unlockRescue(pin)) { error = wrong; pin = "" } }, icon = Icons.Rounded.LockOpen, enabled = pin.length >= 4)
                Banner(stringResource(R.string.rescue_lock_policy), Tone.INFO)
            }
        }
    }
}

@Composable
fun RescueInboxScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    // Session ends when the window runs out: nothing stays readable behind a lapsed unlock.
    LaunchedEffect(s.rescue.unlockedUntil) { while (true) { delay(5_000); if (!unlocked(vm.state.value)) { nav.replace(Route.RescueGate); break } } }
    if (!unlocked(s)) { LaunchedEffect(Unit) { nav.replace(Route.RescueGate) }; return }
    val items = s.rescue.items
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.rescue_inbox), onBack = { nav.back() }, trailing = {
            androidx.compose.material3.TextButton({ vm.lockRescue(); nav.replace(Route.RescueGate) }) { Text(stringResource(R.string.rescue_lock), color = G.c.onForest) }
        })
        Page {
            if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_radio), Tone.WARN)
            Banner(stringResource(R.string.rescue_inbox_note), Tone.INFO)
            val pending = items.count { it.action != RescueAction.NONE && it.sync == RescueSync.SAVED_ON_DEVICE }
            if (pending > 0) Banner(stringResource(R.string.rescue_unsynced, pending), Tone.WARN)
            if (items.isEmpty()) Banner(stringResource(R.string.rescue_empty_body), Tone.INFO, title = stringResource(R.string.rescue_empty_title))
            items.forEach { it -> RescueRow(it, s) { vm.touchRescue(); nav.push(Route.RescueDetail(it.id)) } }
            GButton(stringResource(R.string.rescue_sync), { vm.syncRescue() }, kind = BtnKind.SECONDARY, icon = Icons.Rounded.Sync)
        }
    }
}

@Composable
private fun RescueRow(i: RescueItem, s: UiState, onClick: () -> Unit) {
    Card(onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(if (i.eligible) i.category.label() else stringResource(R.string.rescue_sealed), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, color = G.c.ink)
            Text(ltr(i.ref), style = MaterialTheme.typography.labelMedium, color = G.c.ink3)
        }
        if (i.eligible) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Pill(i.urgency.label(), if (i.urgency == Urgency.LIFE_THREATENING) Tone.ERR else Tone.WARN)
                if (i.action != RescueAction.NONE) Pill(i.sync.label(), i.sync.tone())
            }
            Text(stringResource(R.string.rescue_received, ago(i.receivedAt, s.now)), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
        } else Text(stringResource(R.string.rescue_sealed_row), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
    }
}

/** Eligibility, scope, location age, urgency as reported and the time limits are separate lines on purpose: each can be wrong independently. */
@Composable
fun RescueDetailScreen(id: String, s: UiState, vm: AppViewModel, nav: Nav) {
    if (!unlocked(s)) { LaunchedEffect(Unit) { nav.replace(Route.RescueGate) }; return }
    val i = s.rescue.items.firstOrNull { it.id == id }
    if (i == null) { LaunchedBack(nav); return }
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.rescue_detail), onBack = { nav.back() })
        Page {
            if (!i.eligible) {
                Banner(stringResource(R.string.rescue_sealed_body), Tone.WARN, title = stringResource(R.string.rescue_sealed))
                Card { KV(stringResource(R.string.req_ref), ltr(i.ref)); KV(stringResource(R.string.rescue_region), i.region) }
                return@Page
            }
            Card {
                KV(stringResource(R.string.req_ref), ltr(i.ref))
                KV(stringResource(R.string.rv_need), i.category.label())
                KV(stringResource(R.string.rv_people), ltr(i.people.toString()))
                if (i.note.isNotBlank()) KV(stringResource(R.string.rv_note), i.note)
            }
            SectionLabel(stringResource(R.string.rescue_checks))
            Card {
                KV(stringResource(R.string.rescue_eligibility), stringResource(R.string.rescue_eligible_yes))
                KV(stringResource(R.string.rescue_scope), i.region)
                KV(stringResource(R.string.rescue_urgency_reported), i.urgency.label())
                KV(stringResource(R.string.rescue_location), i.locationText)
                KV(stringResource(R.string.rescue_location_age), stringResource(R.string.ago_min_long, i.locationAgeMin))
                KV(stringResource(R.string.rescue_limits), stringResource(R.string.rescue_limits_value))
            }
            if (i.locationAgeMin > 60) Banner(stringResource(R.string.rescue_stale_location), Tone.WARN)
            if (i.action != RescueAction.NONE) {
                Card {
                    Pill(i.sync.label(), i.sync.tone())
                    Text(stringResource(if (i.action == RescueAction.CLAIMED) R.string.rescue_did_claim else R.string.rescue_did_outcome, ltr(clock(i.actionAt ?: s.now))), style = MaterialTheme.typography.bodyMedium, color = G.c.ink)
                    Text(stringResource(when (i.sync) { RescueSync.SAVED_ON_DEVICE -> R.string.sync_saved_help; RescueSync.SYNCED_FOR_REVIEW -> R.string.sync_synced_help; RescueSync.CONFLICT -> R.string.sync_conflict_help }),
                        style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                }
            }
            Banner(stringResource(R.string.rescue_authority), Tone.INFO)
            if (i.action == RescueAction.NONE) GButton(stringResource(R.string.rescue_claim), { vm.rescueAct(i.id, RescueAction.CLAIMED) }, icon = Icons.Rounded.Check)
            if (i.action != RescueAction.OUTCOME) GButton(stringResource(R.string.rescue_outcome), { vm.rescueAct(i.id, RescueAction.OUTCOME) }, kind = if (i.action == RescueAction.NONE) BtnKind.SECONDARY else BtnKind.PRIMARY)
        }
    }
}
