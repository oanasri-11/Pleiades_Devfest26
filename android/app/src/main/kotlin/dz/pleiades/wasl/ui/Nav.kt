package dz.pleiades.wasl.ui

import androidx.compose.runtime.Stable
import androidx.compose.runtime.mutableStateListOf

sealed interface Route {
    // Bottom tabs
    data object Home : Route
    data object Requests : Route
    data object Relay : Route
    data object More : Route

    // Stack screens
    data object Sos : Route
    data class Request(val id: String) : Route
    data object Pairing : Route
    data object Delivery : Route
    data object Gateway : Route
    data object SmsIngress : Route
    data object RescueGate : Route
    data object RescueInbox : Route
    data class RescueDetail(val id: String) : Route
    data object Settings : Route
    data object Emergency : Route
    data object About : Route
}

val Route.isTab get() = this is Route.Home || this is Route.Requests || this is Route.Relay || this is Route.More

/** A tiny back stack. Tabs replace the stack; everything else pushes on top of the current tab. */
@Stable
class Nav {
    val stack = mutableStateListOf<Route>(Route.Home)
    val current: Route get() = stack.last()
    val tab: Route get() = stack.last { it.isTab }

    fun push(r: Route) { if (stack.last() != r) stack.add(r) }
    fun tab(r: Route) { stack.clear(); stack.add(r) }
    fun back(): Boolean { if (stack.size > 1) { stack.removeAt(stack.lastIndex); return true }; return false }
    /** Replaces the top screen, for example sending a finished SOS to its status page without leaving the form behind. */
    fun replace(r: Route) { if (stack.size > 1) stack.removeAt(stack.lastIndex); stack.add(r) }
}
