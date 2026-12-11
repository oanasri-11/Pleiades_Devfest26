package dz.pleiades.wasl.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Pause
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.Link
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.background
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.data.UiState
import dz.pleiades.wasl.model.*
import dz.pleiades.wasl.ui.*
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.theme.G

@Composable
fun RelayScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val c = LocalContext.current
    var denied by remember { mutableStateOf(false) }
    val ask = rememberPermissionRequest(DeviceEnv.nearbyPermissions()) { ok -> vm.refreshEnv(); if (ok) { denied = false; vm.setRelay(true) } else denied = true }
    val on = s.settings.relayOn
    val paused = s.settings.relayPaused
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.tab_relay), null)
        Page {
            if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_radio), Tone.WARN)
            Card {
                ToggleRow(stringResource(R.string.relay_toggle), stringResource(R.string.relay_toggle_sub), on, { want ->
                    if (!want) { vm.setRelay(false); denied = false }
                    else if (DeviceEnv.hasAll(c, DeviceEnv.nearbyPermissions())) { vm.refreshEnv(); vm.setRelay(true) }
                    else ask()
                })
                Pill(stringResource(when { !on -> R.string.relay_state_off; paused -> R.string.relay_state_paused; else -> R.string.relay_state_on }), if (on && !paused) Tone.OK else Tone.MUTE)
            }
            // Specific recovery for each failure; the draft and stored requests stay as they are.
            if (denied || (on && !s.env.nearbyPermission)) Banner(stringResource(R.string.relay_denied), Tone.WARN, title = stringResource(R.string.relay_denied_title), action = {
                GButton(stringResource(R.string.open_settings), { openAppSettings(c) }, kind = BtnKind.SECONDARY)
            })
            if (on) {
                GButton(stringResource(if (paused) R.string.relay_resume else R.string.relay_pause), { vm.setSettings { it.copy(relayPaused = !it.relayPaused) } },
                    kind = BtnKind.SECONDARY, icon = if (paused) Icons.Rounded.PlayArrow else Icons.Rounded.Pause)
                GButton(stringResource(R.string.relay_pair), { vm.startPairing(); nav.push(Route.Pairing) }, icon = Icons.Rounded.Link, enabled = !paused)
            }

            SectionLabel(stringResource(R.string.relay_storage))
            Card {
                KV(stringResource(R.string.relay_own), ltr(s.requests.count { r -> r.events.none { it.kind.rank >= StepKind.PLATFORM_RECEIPT.rank } }.toString()))
                KV(stringResource(R.string.relay_carried), ltr(s.stats.queued.toString()))
                KV(stringResource(R.string.relay_last_sync), s.stats.lastSyncAt?.let { ltr(dayClock(it)) } ?: stringResource(R.string.none_yet))
                Text(stringResource(R.string.relay_storage_note), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            }
            GButton(stringResource(R.string.delivery_open), { nav.push(Route.Delivery) }, kind = BtnKind.SECONDARY)
            Banner(stringResource(R.string.relay_privacy), Tone.INFO)
        }
    }
}

/** Both phones show the same four digits. Nothing is paired until the person says they match. No personal details appear here. */
@Composable
fun PairingScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val p = s.pairing
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.pair_title), onBack = { vm.finishPairing(false); nav.back() })
        Page {
            if (p == null) { Banner(stringResource(R.string.pair_none), Tone.INFO); GButton(stringResource(R.string.back), { nav.back() }); return@Page }
            Text(stringResource(R.string.pair_intro, ltr(p.peer)), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
            Column(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(G.c.raised).padding(28.dp),
                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(stringResource(R.string.pair_code_label), style = MaterialTheme.typography.titleSmall, color = G.c.ink3)
                Text(ltr(p.code.chunked(2).joinToString(" ")), style = MaterialTheme.typography.displayMedium.copy(letterSpacing = 4.sp), color = G.c.ink, textAlign = TextAlign.Center)
            }
            Banner(stringResource(R.string.pair_compare), Tone.WARN)
            GButton(stringResource(R.string.pair_match), { vm.finishPairing(true); nav.back() }, icon = Icons.Rounded.Check)
            GButton(stringResource(R.string.pair_no_match), { vm.finishPairing(false); nav.back() }, kind = BtnKind.DANGER, icon = Icons.Rounded.Close)
        }
    }
}

/** Delivery options: what each carrier needs, why a layer is off, and the consent SMS requires. */
@Composable
fun DeliveryScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val c = LocalContext.current
    val plan = LayerSelector.plan(s.settings, s.env, Urgency.URGENT)
    var smsDenied by remember { mutableStateOf(false) }
    val askSms = rememberPermissionRequest(DeviceEnv.smsPermissions()) { ok -> vm.refreshEnv(); smsDenied = !ok }
    var showSms by remember { mutableStateOf(s.settings.smsConsent) }
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.delivery_title), onBack = { nav.back() })
        Page {
            Text(stringResource(R.string.delivery_intro), style = MaterialTheme.typography.bodyMedium, color = G.c.ink2)
            plan.layers.forEach { l ->
                Card {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(l.layer.label(), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, color = G.c.ink)
                        Pill(stringResource(if (l.eligible) R.string.layer_ready else R.string.layer_off), if (l.eligible) Tone.OK else Tone.MUTE)
                    }
                    Text(stringResource(when (l.layer) { Layer.NETWORK -> R.string.layer_network_sub; Layer.SMS -> R.string.layer_sms_sub; Layer.MESH -> R.string.layer_mesh_sub }),
                        style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    if (!l.eligible) Text(l.block.reason(), style = MaterialTheme.typography.bodySmall, color = G.c.warn)
                }
            }

            SectionLabel(stringResource(R.string.sms_section))
            Card {
                Text(stringResource(R.string.sms_disclosure), style = MaterialTheme.typography.bodyMedium, color = G.c.ink)
                ToggleRow(stringResource(R.string.sms_consent), null, s.settings.smsConsent, { on ->
                    showSms = on
                    vm.setSettings { it.copy(smsConsent = on) }
                    if (on && !DeviceEnv.hasAll(c, DeviceEnv.smsPermissions())) askSms()
                })
                if (s.settings.smsConsent || showSms) {
                    Field(stringResource(R.string.sms_number), s.settings.ingressNumber, { n -> vm.setSettings { it.copy(ingressNumber = n.filter { ch -> ch.isDigit() || ch == '+' }) } },
                        keyboard = KeyboardType.Phone, isLtr = true, hint = stringResource(R.string.sms_number_hint))
                    if (smsDenied || (s.settings.smsConsent && !s.env.smsPermission)) Banner(stringResource(R.string.sms_denied), Tone.WARN, action = {
                        GButton(stringResource(R.string.open_settings), { openAppSettings(c) }, kind = BtnKind.SECONDARY)
                    })
                    if (!s.env.cellular) Banner(stringResource(R.string.sms_no_cell), Tone.INFO)
                }
            }
            Banner(stringResource(R.string.delivery_not_confirmation), Tone.INFO)
        }
    }
}

/** Opt-in cluster gateway role. Shows transport metadata only, never packet content, and the stop control is always on screen. */
@Composable
fun GatewayScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val st = s.stats
    val active = s.settings.gatewayConsent && s.settings.relayOn
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.gw_title), onBack = { nav.back() })
        Page {
            if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_radio), Tone.WARN)
            if (!active) {
                Text(stringResource(R.string.gw_intro), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
                Card {
                    Text(stringResource(R.string.gw_cost_title), style = MaterialTheme.typography.titleSmall, color = G.c.ink)
                    listOf(R.string.gw_cost_battery, R.string.gw_cost_notice, R.string.gw_cost_rotate, R.string.gw_cost_metadata, R.string.gw_cost_stop).forEach {
                        Text("• " + stringResource(it), style = MaterialTheme.typography.bodyMedium, color = G.c.ink2)
                    }
                }
                if (!s.settings.relayOn) Banner(stringResource(R.string.gw_needs_relay), Tone.WARN, action = { GButton(stringResource(R.string.tab_relay), { nav.tab(Route.Relay) }, kind = BtnKind.SECONDARY) })
                GButton(stringResource(R.string.gw_accept), { vm.setSettings { it.copy(gatewayConsent = true) } }, enabled = s.settings.relayOn)
            } else {
                Banner(stringResource(R.string.gw_active_notice), Tone.OK, title = stringResource(R.string.gw_active_title))
                Card {
                    KV(stringResource(R.string.gw_role), stringResource(R.string.gw_role_value))
                    KV(stringResource(R.string.gw_cluster), ltr(st.clusterSize.toString()))
                    KV(stringResource(R.string.gw_last_inter), st.lastInterClusterAt?.let { ltr(dayClock(it)) } ?: stringResource(R.string.none_yet))
                }
                Metrics(s)
                GButton(stringResource(R.string.gw_sync), { vm.syncNow() }, icon = Icons.Rounded.Sync, enabled = !s.syncing)
                if (s.syncing) Text(stringResource(R.string.gw_syncing), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                // The stop control is always reachable while the role is on.
                GButton(stringResource(R.string.gw_stop), { vm.setSettings { it.copy(gatewayConsent = false) } }, kind = BtnKind.DANGER, icon = Icons.Rounded.Stop)
            }
        }
    }
}

@Composable
private fun Metrics(s: UiState) {
    val st = s.stats
    SectionLabel(stringResource(R.string.gw_queue_title))
    Card {
        KV(stringResource(R.string.gw_queued), ltr(st.queued.toString()))
        KV(stringResource(R.string.gw_attempts), ltr(st.uploadAttempts.toString()))
        KV(stringResource(R.string.gw_last_sync), st.lastSyncAt?.let { ltr(dayClock(it)) } ?: stringResource(R.string.none_yet))
        KV(stringResource(R.string.gw_return), ltr(st.returnQueue.toString()))
        Text(stringResource(R.string.gw_opaque), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
    }
}

@Composable
fun SmsIngressScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val st = s.stats
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.ing_title), onBack = { nav.back() })
        Page {
            Text(stringResource(R.string.ing_intro), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
            if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_radio), Tone.WARN)
            SectionLabel(stringResource(R.string.ing_sms_title))
            Card {
                KV(stringResource(R.string.ing_queue), ltr(st.smsQueue.toString()))
                KV(stringResource(R.string.ing_reply_map), ltr(st.replyMapSize.toString()))
                KV(stringResource(R.string.ing_reply_expiry), if (st.replyMapSize == 0) "—" else stringResource(R.string.ing_minutes, st.replyMapExpiryMin))
                KV(stringResource(R.string.ing_rate), ltr(st.rateLimited.toString()))
                KV(stringResource(R.string.ing_operator), stringResource(R.string.ing_operator_na))
                Text(stringResource(R.string.ing_no_content), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            }
            Metrics(s)
            GButton(stringResource(R.string.gw_sync), { vm.syncNow() }, icon = Icons.Rounded.Sync, enabled = !s.syncing)
            Banner(stringResource(R.string.ing_privacy), Tone.INFO)
        }
    }
}
