package dz.pleiades.wasl.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.runtime.CompositionLocalProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.mesh.MeshController
import dz.pleiades.wasl.ui.Nav
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.rememberPermissionRequest
import dz.pleiades.wasl.ui.theme.G

/** Developer screen for the BLE mesh. Shows only non-sensitive metadata: truncated ids, counts, states, reasons. Never payloads or keys. */
@Composable
fun MeshDebugScreen(nav: Nav) {
    val c = LocalContext.current
    val mesh = remember { MeshController.get(c) }
    val u by mesh.ui.collectAsStateWithLifecycle()
    var permsOk by remember { mutableStateOf(DeviceEnv.hasAll(c, meshPermissions())) }
    var permAsked by remember { mutableStateOf(false) }
    val ask = rememberPermissionRequest(meshPermissions()) { ok -> permsOk = ok; permAsked = true; if (ok) mesh.start() }

    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
        Column(Modifier.fillMaxSize()) {
            TopBar("Mesh debug (BLE)", onBack = { nav.back() })
            Page {
                SectionLabel("Status")
                Card {
                    KV("Bluetooth", mesh.availability())
                    KV("Permissions", if (permsOk) "granted" else if (permAsked) "DENIED" else "not requested")
                    KV("Mesh", if (u.running) "RUNNING" else "stopped")
                    KV("Encryption key", u.keyMode)
                    Row2(
                        { GButton("Start mesh", { if (permsOk) mesh.start() else ask() }, enabled = !u.running) },
                        { GButton("Stop", { mesh.stop() }, kind = BtnKind.SECONDARY, enabled = u.running) },
                    )
                }
                SectionLabel("Peers")
                Card {
                    KV("Discovered", u.discovered.joinToString().ifBlank { "none" })
                    KV("Connected", u.connected ?: "none")
                    KV("Transfer", u.transfer)
                }
                SectionLabel("Messages (${u.messages.size})")
                Card {
                    GButton("Create test SOS (synthetic)", { mesh.createTestSos() })
                    if (u.messages.isEmpty()) Text("No stored messages", style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    u.messages.forEach {
                        Text("${it.id}  ${if (it.own) "OWN" else "relay"}  hops ${it.hops}/${it.maxHops}  p${it.prio}  ${it.state}${if (it.uploaded) "  uploaded" else ""}  ${it.size}B",
                            style = MaterialTheme.typography.bodySmall, color = G.c.ink)
                    }
                    Text(u.counters, style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                }
                SectionLabel("Backend")
                Card {
                    KV("Sync", u.backend)
                    GButton("Sync now", { mesh.syncBackend() }, kind = BtnKind.SECONDARY)
                }
                SectionLabel("Rejected packets")
                Card {
                    if (u.rejected.isEmpty()) Text("none", style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    u.rejected.entries.sortedBy { it.key }.forEach { KV(it.key, it.value.toString()) }
                }
                SectionLabel("Recent errors")
                Card {
                    if (u.errors.isEmpty()) Text("none", style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
                    u.errors.forEach { Text(it, style = MaterialTheme.typography.bodySmall, color = G.c.ink) }
                }
            }
        }
    }
}

private fun meshPermissions() = DeviceEnv.nearbyPermissions().filter { it != "android.permission.NEARBY_WIFI_DEVICES" }

@Composable
private fun Row2(a: @Composable () -> Unit, b: @Composable () -> Unit) {
    androidx.compose.foundation.layout.Row(horizontalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(8.dp)) {
        androidx.compose.foundation.layout.Box(Modifier.weight(1f)) { a() }; androidx.compose.foundation.layout.Box(Modifier.weight(1f)) { b() }
    }
}
