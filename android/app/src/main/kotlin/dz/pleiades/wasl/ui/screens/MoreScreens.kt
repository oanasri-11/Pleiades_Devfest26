package dz.pleiades.wasl.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Call
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Router
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.Sms
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.Sensors
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.data.UiState
import dz.pleiades.wasl.ui.*
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.theme.G

@Composable
fun MoreScreen(s: UiState, nav: Nav) {
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.tab_more), null)
        Page {
            Card {
                NavRow(stringResource(R.string.delivery_title), stringResource(R.string.more_delivery_sub), Icons.AutoMirrored.Rounded.Send, { nav.push(Route.Delivery) })
                Divider()
                NavRow(stringResource(R.string.rescue_title), stringResource(R.string.more_rescue_sub), Icons.Rounded.Security, { nav.push(Route.RescueGate) },
                    trailing = if (s.rescue.enrolled) stringResource(R.string.more_enrolled) else null)
            }
            SectionLabel(stringResource(R.string.more_roles))
            Card {
                NavRow(stringResource(R.string.gw_title), stringResource(R.string.more_gateway_sub), Icons.Rounded.Router, { nav.push(Route.Gateway) },
                    trailing = if (s.settings.gatewayConsent) stringResource(R.string.layer_ready) else null)
                Divider()
                NavRow(stringResource(R.string.ing_title), stringResource(R.string.more_ingress_sub), Icons.Rounded.Sms, { nav.push(Route.SmsIngress) })
            }
            SectionLabel(stringResource(R.string.more_general))
            Card {
                NavRow(stringResource(R.string.emergency_title), stringResource(R.string.more_emergency_sub), Icons.Rounded.Call, { nav.push(Route.Emergency) })
                Divider()
                NavRow(stringResource(R.string.settings_title), stringResource(R.string.more_settings_sub), Icons.Rounded.Settings, { nav.push(Route.Settings) })
                Divider()
                NavRow(stringResource(R.string.about_title), null, Icons.Rounded.Info, { nav.push(Route.About) })
            }
        }
    }
}

@Composable
fun SettingsScreen(s: UiState, vm: AppViewModel, nav: Nav) {
    val c = LocalContext.current
    var confirmErase by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.settings_title), onBack = { nav.back() })
        Page {
            SectionLabel(stringResource(R.string.set_permissions))
            Card {
                PermRow(stringResource(R.string.perm_location), DeviceEnv.hasLocation(c))
                PermRow(stringResource(R.string.perm_nearby), s.env.nearbyPermission)
                PermRow(stringResource(R.string.perm_sms), s.env.smsPermission)
                Text(stringResource(R.string.perm_note), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                GButton(stringResource(R.string.open_settings), { openAppSettings(c) }, kind = BtnKind.SECONDARY)
            }
            SectionLabel(stringResource(R.string.set_link))
            Card {
                PermRow(stringResource(R.string.link_network), s.env.network)
                PermRow(stringResource(R.string.link_cellular), s.env.cellular)
                GButton(stringResource(R.string.set_recheck), { vm.refreshEnv() }, kind = BtnKind.SECONDARY)
            }
            SectionLabel(stringResource(R.string.set_demo))
            Card {
                ToggleRow(stringResource(R.string.demo_toggle), stringResource(R.string.demo_toggle_sub), s.settings.demoMode, { on -> vm.setSettings { it.copy(demoMode = on) } })
            }
            SectionLabel(stringResource(R.string.set_data))
            Card {
                Text(stringResource(R.string.erase_body), style = MaterialTheme.typography.bodyMedium, color = G.c.ink2)
                GButton(stringResource(R.string.erase), { confirmErase = true }, kind = BtnKind.DANGER, icon = Icons.Rounded.Delete)
            }
        }
    }
    if (confirmErase) AlertDialog(
        onDismissRequest = { confirmErase = false },
        title = { Text(stringResource(R.string.erase_title)) }, text = { Text(stringResource(R.string.erase_confirm_body)) },
        confirmButton = { TextButton({ vm.eraseAll(); confirmErase = false; nav.tab(Route.Home) }) { Text(stringResource(R.string.erase)) } },
        dismissButton = { TextButton({ confirmErase = false }) { Text(stringResource(R.string.cancel)) } },
    )
}

@Composable
private fun PermRow(label: String, granted: Boolean) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = G.c.ink)
        Pill(stringResource(if (granted) R.string.perm_granted else R.string.perm_not_granted), if (granted) Tone.OK else Tone.MUTE)
    }
}

/** Numbers come from reviewed configuration. The screen says plainly that listing a number is not a promise of coverage or dispatch. */
@Composable
fun EmergencyScreen(nav: Nav) {
    val c = LocalContext.current
    data class N(val name: Int, val number: String)
    val list = listOf(N(R.string.em_civil, "14"), N(R.string.em_police, "17"), N(R.string.em_gendarmerie, "1055"))
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.emergency_title), onBack = { nav.back() })
        Page {
            Banner(stringResource(R.string.em_disclaimer), Tone.WARN)
            list.forEach { n ->
                Card(onClick = { dial(c, n.number) }) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(stringResource(n.name), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, color = G.c.ink)
                        Text(ltr(n.number), style = MaterialTheme.typography.headlineSmall, color = G.c.ink)
                        androidx.compose.material3.Icon(Icons.Rounded.Call, null, tint = G.c.ok)
                    }
                }
            }
            Text(stringResource(R.string.em_review), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
        }
    }
}

@Composable
fun AboutScreen(nav: Nav) {
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.about_title), onBack = { nav.back() })
        Page {
            Text(stringResource(R.string.about_body), style = MaterialTheme.typography.bodyLarge, color = G.c.ink)
            SectionLabel(stringResource(R.string.about_provisional))
            Card {
                listOf(R.string.about_p1, R.string.about_p2, R.string.about_p3, R.string.about_p4, R.string.about_p5, R.string.about_p6).forEach {
                    Text("• " + stringResource(it), style = MaterialTheme.typography.bodyMedium, color = G.c.ink2)
                }
            }
        }
    }
}
