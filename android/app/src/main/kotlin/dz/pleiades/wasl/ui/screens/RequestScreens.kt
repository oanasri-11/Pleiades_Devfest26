package dz.pleiades.wasl.ui.screens

import android.location.Location
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.waitForUpOrCancellation
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Call
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Sos
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material.icons.rounded.FastForward
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.data.Gps
import dz.pleiades.wasl.data.UiState
import dz.pleiades.wasl.model.*
import dz.pleiades.wasl.ui.*
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.theme.G

private fun anyPath(s: UiState): Boolean = s.env.network || (s.settings.relayOn && !s.settings.relayPaused && s.env.nearbyPermission) ||
    (s.settings.smsConsent && s.settings.ingressNumber.isNotBlank() && s.env.cellular && s.env.smsPermission)

@Composable
fun HomeScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val latest = s.requests.firstOrNull()
    Column(Modifier.fillMaxSize()) {
        // Brand header: the emblem on forest green, with the connection state in words.
        Column(Modifier.fillMaxWidth().background(G.c.forest).statusBarsPadding().padding(horizontal = 20.dp, vertical = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Image(painterResource(R.drawable.logo_emblem), null, Modifier.size(56.dp).clip(RoundedCornerShape(12.dp)))
                Column {
                    Text(stringResource(R.string.brand_name), style = MaterialTheme.typography.headlineMedium, color = G.c.onForest)
                    Text(stringResource(R.string.brand_tag), style = MaterialTheme.typography.bodySmall, color = G.c.onForest2)
                }
            }
            val online = s.env.network
            Pill(stringResource(if (online) R.string.conn_online else R.string.conn_offline), if (online) Tone.OK else Tone.WARN)
        }
        Page {
            if (s.settings.demoMode) Banner(stringResource(R.string.demo_banner), Tone.WARN, title = stringResource(R.string.demo_title))
            SosButton { location ->
                nav.push(Route.Request(vm.sendSos(location)))
            }
            Text(stringResource(R.string.home_sos_local), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            GButton(stringResource(R.string.aid_title), { nav.push(Route.Aid) }, kind = BtnKind.SECONDARY)

            val d = s.draft
            if (d.category != null || d.locationSource != null || d.note.isNotBlank()) {
                Card {
                    Text(stringResource(R.string.draft_title), style = MaterialTheme.typography.titleSmall, color = G.c.ink)
                    Text(stringResource(R.string.draft_body), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    GButton(stringResource(R.string.draft_continue), { nav.push(Route.Aid) })
                }
            }

            if (latest != null) {
                SectionLabel(stringResource(R.string.home_latest))
                RequestCard(latest, s) { nav.push(Route.Request(latest.id)) }
            } else {
                Card {
                    Text(stringResource(R.string.home_none_title), style = MaterialTheme.typography.titleSmall, color = G.c.ink)
                    Text(stringResource(R.string.home_none_body), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                }
            }

            Card(onClick = { nav.tab(Route.Relay) }) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(stringResource(R.string.home_relay), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall, color = G.c.ink)
                    Pill(stringResource(when { !s.settings.relayOn -> R.string.relay_state_off; s.settings.relayPaused -> R.string.relay_state_paused; else -> R.string.relay_state_on }),
                        if (s.settings.relayOn && !s.settings.relayPaused) Tone.OK else Tone.MUTE)
                }
                Text(stringResource(R.string.home_relay_body), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            }
            GButton(stringResource(R.string.home_emergency_numbers), { nav.push(Route.Emergency) }, kind = BtnKind.SECONDARY, icon = Icons.Rounded.Call)
        }
    }
}

@Composable
private fun SosButton(onHold: (Location?) -> Unit) {
    val context = LocalContext.current
    val send by rememberUpdatedState(onHold)
    var holding by remember { mutableStateOf(false) }
    val foreground = if (G.c.isDark) G.c.forestDeep else androidx.compose.ui.graphics.Color.White
    val background = if (G.c.isDark) G.c.coral else G.c.err
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
            .background(background.copy(alpha = if (holding) 0.8f else 1f))
            .semantics(mergeDescendants = true) { role = Role.Button }
            .pointerInput(context) {
                awaitEachGesture {
                    awaitFirstDown().consume()
                    holding = true
                    val canLocate = DeviceEnv.hasLocation(context)
                    var location = if (canLocate) Gps.recent(context) else null
                    val cancelGps = if (canLocate) {
                        Gps.once(context) { fix -> if (fix != null) location = fix }
                    } else null
                    try {
                        val releasedOrCancelled = withTimeoutOrNull(3_000L) {
                            waitForUpOrCancellation()
                            true
                        }
                        if (releasedOrCancelled == null) send(location)
                    } finally {
                        cancelGps?.invoke()
                        holding = false
                    }
                }
            }.padding(22.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            androidx.compose.material3.Icon(Icons.Rounded.Sos, null, Modifier.height(40.dp).width(40.dp), tint = foreground)
            Text(stringResource(R.string.home_sos), style = MaterialTheme.typography.headlineSmall, color = foreground)
        }
        Text(stringResource(R.string.home_sos_sub), style = MaterialTheme.typography.bodyMedium, color = foreground)
    }
}

@Composable
private fun RequestCard(r: SosRequest, s: UiState, onClick: () -> Unit) {
    val d = Status.derive(r, s.now, anyPath(s))
    Card(onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(if (r.kind == RequestKind.SOS) stringResource(R.string.sos_title) else r.category.label(), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, color = G.c.ink)
            Text(ltr(r.ref), style = MaterialTheme.typography.labelMedium, color = G.c.ink3)
        }
        Pill(d.headline.title(), d.headline.tone())
        Text(stringResource(R.string.req_created_ago, ago(r.createdAt, s.now)), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
    }
}

@Composable
fun RequestsScreen(s: UiState, nav: Nav) {
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.tab_requests), null)
        Page {
            if (s.requests.isEmpty()) {
                Banner(stringResource(R.string.reqs_empty_body), Tone.INFO, title = stringResource(R.string.reqs_empty_title))
                GButton(stringResource(R.string.aid_title), { nav.push(Route.Aid) })
            } else s.requests.forEach { r -> RequestCard(r, s) { nav.push(Route.Request(r.id)) } }
        }
    }
}

@Composable
fun RequestDetailScreen(id: String, s: UiState, vm: AppViewModel, nav: Nav) {
    val r = s.requests.firstOrNull { it.id == id }
    if (r == null) { LaunchedBack(nav); return }
    val d = Status.derive(r, s.now, anyPath(s))
    val plan = LayerSelector.plan(s.settings, s.env, r.urgency)
    var confirmWithdraw by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(if (r.kind == RequestKind.SOS) R.string.sos_title else R.string.req_title), onBack = { nav.back() })
        Page {
            // The headline says what is proven and by whom. A later transport receipt never replaces a response.
            Column(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(d.headline.tone().bg()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    androidx.compose.material3.Icon(d.headline.tone().icon(), null, tint = d.headline.tone().fg())
                    Text(d.headline.title(), style = MaterialTheme.typography.titleLarge, color = G.c.ink)
                }
                d.source?.let { e ->
                    Text(e.kind.sentence(), style = MaterialTheme.typography.bodyMedium, color = G.c.ink)
                    Text(stringResource(R.string.req_source, e.carrier.label(), ltr(clock(e.at)), e.kind.authority.label()), style = MaterialTheme.typography.bodySmall, color = G.c.ink2)
                    if (e.detail == "unsynced-clock") Text(stringResource(R.string.req_clock_note), style = MaterialTheme.typography.bodySmall, color = G.c.ink2)
                }
                if (d.laterTransportIgnored) Text(stringResource(R.string.req_later_transport), style = MaterialTheme.typography.bodySmall, color = G.c.ink2)
            }
            if (d.withdrawalPending) Banner(stringResource(R.string.req_withdrawal_pending), Tone.WARN, title = stringResource(R.string.req_withdrawal_title))
            if (d.headline == Headline.NO_ROUTE) Banner(stringResource(R.string.req_no_route_body), Tone.WARN)
            if (d.headline == Headline.EXPIRED) Banner(stringResource(R.string.req_expired_body), Tone.ERR, title = stringResource(R.string.hl_expired))
            if (d.headline == Headline.RESCUE_CLAIM) Banner(stringResource(R.string.req_rescue_note), Tone.WARN)
            if (d.headline == Headline.PARTIAL) Banner(stringResource(R.string.req_partial_note), Tone.INFO)

            SectionLabel(stringResource(R.string.req_timeline))
            Card {
                val steps = r.events.sortedBy { it.at }
                steps.forEachIndexed { i, e ->
                    TimelineStep(e.kind.sentence(), ltr(clock(e.at)), e.carrier.label(), e.kind.tone(),
                        note = if (e.kind.authority == Authority.FIELD) stringResource(R.string.req_provisional) else e.detail?.takeIf { it.startsWith("r") }?.let { stringResource(R.string.req_revision, it.drop(1)) },
                        last = i == steps.lastIndex)
                }
            }

            SectionLabel(stringResource(R.string.req_details))
            Card {
                if (r.kind == RequestKind.AID) {
                    KV(stringResource(R.string.rv_need), r.category.label())
                    KV(stringResource(R.string.rv_urgency), r.urgency.label())
                    KV(stringResource(R.string.rv_people), ltr(r.people.toString()))
                }
                KV(stringResource(R.string.req_ref), ltr(r.ref))
                KV(stringResource(R.string.req_rev_label), ltr(r.revision.toString()))
                KV(stringResource(R.string.rv_where), when (r.locationSource) {
                    LocationSource.GPS -> ltr("%.4f, %.4f".format(r.lat ?: 0.0, r.lon ?: 0.0)) + " ±" + (r.accuracyM ?: "?") + "m"
                    LocationSource.LANDMARK -> r.locationText ?: "—"
                    LocationSource.UNKNOWN -> stringResource(if (r.kind == RequestKind.SOS) R.string.loc_unavailable else R.string.loc_unknown)
                })
                if (r.locationSource == LocationSource.GPS && r.locationAt != null) KV(stringResource(R.string.loc_time), ltr(dayClock(r.locationAt)))
                if (r.note.isNotBlank()) KV(stringResource(R.string.rv_note), r.note)
            }

            SectionLabel(stringResource(R.string.rv_delivery))
            Card {
                plan.layers.forEach { l ->
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Pill(l.layer.label(), if (l.eligible) Tone.OK else Tone.MUTE)
                        Text(if (l.eligible) stringResource(R.string.rv_layer_ready) else l.block.reason(), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    }
                }
                GButton(stringResource(R.string.delivery_open), { nav.push(Route.Delivery) }, kind = BtnKind.SECONDARY)
            }
            if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_transport), Tone.WARN)

            if (!d.terminal) {
                if (d.headline == Headline.NO_ROUTE || d.headline == Headline.EXPIRED) {
                    Banner(stringResource(R.string.req_resend_guidance), Tone.INFO)
                    GButton(stringResource(R.string.req_resend), { vm.resend(r.id) }, icon = Icons.Rounded.Refresh)
                }
                if (!d.withdrawalPending) GButton(stringResource(R.string.req_withdraw), { confirmWithdraw = true }, kind = BtnKind.SECONDARY, icon = Icons.AutoMirrored.Rounded.Undo)
                GButton(stringResource(R.string.home_emergency_numbers), { nav.push(Route.Emergency) }, kind = BtnKind.GHOST, icon = Icons.Rounded.Call)
            } else GButton(stringResource(R.string.req_delete), { confirmDelete = true }, kind = BtnKind.SECONDARY, icon = Icons.Rounded.Delete)

            if (s.settings.demoMode && !d.terminal) {
                Banner(stringResource(R.string.demo_advance_note), Tone.WARN)
                GButton(stringResource(R.string.demo_advance), { vm.demoAdvance(r.id) }, kind = BtnKind.SECONDARY, icon = Icons.Rounded.FastForward)
            }
        }
    }
    if (confirmWithdraw) AlertDialog(
        onDismissRequest = { confirmWithdraw = false },
        title = { Text(stringResource(R.string.wd_title)) }, text = { Text(stringResource(R.string.wd_body)) },
        confirmButton = { TextButton({ vm.withdraw(r.id); confirmWithdraw = false }) { Text(stringResource(R.string.wd_confirm)) } },
        dismissButton = { TextButton({ confirmWithdraw = false }) { Text(stringResource(R.string.cancel)) } },
    )
    if (confirmDelete) AlertDialog(
        onDismissRequest = { confirmDelete = false },
        title = { Text(stringResource(R.string.del_title)) }, text = { Text(stringResource(R.string.del_body)) },
        confirmButton = { TextButton({ vm.deleteRequest(r.id); confirmDelete = false; nav.back() }) { Text(stringResource(R.string.del_confirm)) } },
        dismissButton = { TextButton({ confirmDelete = false }) { Text(stringResource(R.string.cancel)) } },
    )
}

/** A request that no longer exists (erased, deleted) must not leave the person on a blank page. */
@Composable
fun LaunchedBack(nav: Nav) { androidx.compose.runtime.LaunchedEffect(Unit) { nav.back() } }
