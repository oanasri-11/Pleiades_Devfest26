package dz.pleiades.wasl.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.material.icons.rounded.Sensors
import androidx.compose.material.icons.automirrored.rounded.Assignment
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.AppViewModel
import dz.pleiades.wasl.ui.components.BottomBar
import dz.pleiades.wasl.ui.components.BottomBarItem
import dz.pleiades.wasl.ui.screens.*
import dz.pleiades.wasl.ui.theme.G

@Composable
fun App(vm: AppViewModel = viewModel()) {
    val s by vm.state.collectAsStateWithLifecycle()
    val nav = remember { Nav() }
    val snack = remember { SnackbarHostState() }
    val cur = nav.current

    // Link state is read again whenever the app returns to the front: a permission or radio may have changed in system settings.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { vm.refreshEnv() }
    BackHandler(enabled = nav.stack.size > 1) { nav.back() }

    // One-shot notices from the view model, shown as a short message at the bottom.
    var msg by remember { mutableStateOf<dz.pleiades.wasl.data.Msg?>(null) }
    LaunchedEffect(Unit) { vm.messages.collect { msg = it } }
    val msgText = msg?.text()
    LaunchedEffect(msg) { if (msg != null && msgText != null) { snack.currentSnackbarData?.dismiss(); snack.showSnackbar(msgText); msg = null } }

    Column(Modifier.fillMaxSize().background(G.c.bg)) {
        Box(Modifier.weight(1f).fillMaxSize()) {
            when (val r = cur) {
                Route.Home -> HomeScreen(s, nav)
                Route.Requests -> RequestsScreen(s, nav)
                Route.Relay -> RelayScreen(s, vm, nav)
                Route.More -> MoreScreen(s, nav)
                Route.Sos -> SosScreen(s, vm, nav) { id -> nav.replace(Route.Request(id)) }
                is Route.Request -> RequestDetailScreen(r.id, s, vm, nav)
                Route.Pairing -> PairingScreen(s, vm, nav)
                Route.Delivery -> DeliveryScreen(s, vm, nav)
                Route.Gateway -> GatewayScreen(s, vm, nav)
                Route.SmsIngress -> SmsIngressScreen(s, vm, nav)
                Route.RescueGate -> RescueGateScreen(s, vm, nav)
                Route.RescueInbox -> RescueInboxScreen(s, vm, nav)
                is Route.RescueDetail -> RescueDetailScreen(r.id, s, vm, nav)
                Route.Settings -> SettingsScreen(s, vm, nav)
                Route.Emergency -> EmergencyScreen(nav)
                Route.About -> AboutScreen(nav)
            }
        }
        // Notices take their own row above the tab bar, so they push content up instead of covering a button.
        SnackbarHost(snack, Modifier.padding(horizontal = 12.dp, vertical = 4.dp))
        // The tab bar stays while a screen opened from a tab is on top, except in the focused emergency form.
        if (cur != Route.Sos) BottomBar {
            val tab = nav.tab
            BottomBarItem(stringResource(R.string.tab_home), Icons.Rounded.Home, tab == Route.Home, { nav.tab(Route.Home) }, Modifier.weight(1f))
            BottomBarItem(stringResource(R.string.tab_requests), Icons.AutoMirrored.Rounded.Assignment, tab == Route.Requests, { nav.tab(Route.Requests) }, Modifier.weight(1f))
            BottomBarItem(stringResource(R.string.tab_relay), Icons.Rounded.Sensors, tab == Route.Relay, { nav.tab(Route.Relay) }, Modifier.weight(1f))
            BottomBarItem(stringResource(R.string.tab_more), Icons.Rounded.MoreHoriz, tab == Route.More, { nav.tab(Route.More) }, Modifier.weight(1f))
        }
    }
}
