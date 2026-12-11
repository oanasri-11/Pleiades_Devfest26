package dz.pleiades.wasl.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Fastfood
import androidx.compose.material.icons.automirrored.rounded.Help
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.LocalHospital
import androidx.compose.material.icons.rounded.MyLocation
import androidx.compose.material.icons.rounded.Place
import androidx.compose.material.icons.rounded.WaterDrop
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.Engineering
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.text.input.KeyboardType
import dz.pleiades.wasl.R
import dz.pleiades.wasl.data.DeviceEnv
import dz.pleiades.wasl.data.Gps
import dz.pleiades.wasl.data.UiState
import dz.pleiades.wasl.model.*
import dz.pleiades.wasl.ui.*
import dz.pleiades.wasl.ui.components.*
import dz.pleiades.wasl.ui.theme.G

private fun Category.icon() = when (this) {
    Category.WATER -> Icons.Rounded.WaterDrop; Category.FOOD -> Icons.Rounded.Fastfood; Category.MEDICAL -> Icons.Rounded.LocalHospital
    Category.SHELTER -> Icons.Rounded.Home; Category.RESCUE -> Icons.Rounded.Engineering; Category.OTHER -> Icons.AutoMirrored.Rounded.Help
}

/** The emergency form: no account, large controls, a short default path. Every edit is stored, so nothing is lost if a permission prompt interrupts it. */
@Composable
fun SosScreen(s: UiState, vm: dz.pleiades.wasl.data.AppViewModel, nav: Nav, onSent: (String) -> Unit) {
    val d = s.draft
    val step = d.step.coerceIn(0, 3)
    fun go(n: Int) = vm.editDraft { it.copy(step = n) }
    val title = when (step) { 0 -> R.string.sos_step_need; 1 -> R.string.sos_step_where; 2 -> R.string.sos_step_more; else -> R.string.sos_step_review }
    val canNext = when (step) {
        0 -> d.category != null
        1 -> when (d.locationSource) {
            LocationSource.GPS -> d.gpsConfirmed && d.lat != null
            LocationSource.LANDMARK -> d.locationText.isNotBlank()
            LocationSource.UNKNOWN -> true
            null -> false
        }
        else -> true
    }
    Column(Modifier.fillMaxSize()) {
        TopBar(stringResource(R.string.sos_title), onBack = { if (step > 0) go(step - 1) else { vm.discardIfEmpty(); nav.back() } })
        Progress(step)
        Box(Modifier.weight(1f)) {
            Page {
                ScreenTitle(stringResource(title), stringResource(R.string.sos_step_of, step + 1, 4))
                when (step) {
                    0 -> StepNeed(d, vm)
                    1 -> StepWhere(d, vm)
                    2 -> StepMore(d, vm)
                    else -> StepReview(s, d)
                }
            }
        }
        Column(Modifier.fillMaxWidth().background(G.c.surface).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (step < 3) GButton(stringResource(R.string.next), onClick = { go(step + 1) }, enabled = canNext)
            else GButton(stringResource(R.string.sos_send), onClick = { vm.sendSos()?.let(onSent) }, icon = Icons.AutoMirrored.Rounded.Send, kind = BtnKind.DANGER)
            GButton(stringResource(R.string.sos_keep_draft), onClick = { nav.back() }, kind = BtnKind.GHOST)
        }
    }
}

@Composable
private fun Progress(step: Int) {
    Row(Modifier.fillMaxWidth().background(G.c.surface).padding(horizontal = 16.dp, vertical = 10.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        repeat(4) { i ->
            Box(Modifier.weight(1f).height(6.dp).background(if (i <= step) G.c.ok else G.c.line, androidx.compose.foundation.shape.RoundedCornerShape(3.dp)))
        }
    }
}

@Composable
private fun StepNeed(d: SosDraft, vm: dz.pleiades.wasl.data.AppViewModel) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Category.entries.forEach { c -> Choice(c.label(), d.category == c, { vm.editDraft { it.copy(category = c) } }, icon = c.icon()) }
    }
    SectionLabel(stringResource(R.string.sos_urgency))
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Urgency.entries.forEach { u ->
            Choice(u.label(), d.urgency == u, { vm.editDraft { it.copy(urgency = u) } },
                sub = if (u == Urgency.LIFE_THREATENING) stringResource(R.string.sos_urgency_life_hint) else null,
                icon = if (u == Urgency.LIFE_THREATENING) Icons.Rounded.Warning else null)
        }
    }
    Banner(stringResource(R.string.sos_emergency_note), Tone.INFO)
}

@Composable
private fun StepWhere(d: SosDraft, vm: dz.pleiades.wasl.data.AppViewModel) {
    val c = LocalContext.current
    var locating by remember { mutableStateOf(false) }
    var denied by remember { mutableStateOf(false) }
    fun fix() {
        locating = true
        Gps.once(c) { l ->
            locating = false
            if (l == null) { vm.gpsFailed(); denied = false }
            else vm.editDraft { it.copy(locationSource = LocationSource.GPS, lat = l.latitude, lon = l.longitude, accuracyM = l.accuracy.toInt(), locationAt = l.time.takeIf { t -> t > 0 } ?: System.currentTimeMillis(), gpsConfirmed = false) }
        }
    }
    val ask = rememberPermissionRequest(DeviceEnv.locationPermissions().take(1) + DeviceEnv.locationPermissions().drop(1)) { ok ->
        if (ok || DeviceEnv.hasLocation(c)) fix() else denied = true
    }
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Choice(stringResource(R.string.loc_gps), d.locationSource == LocationSource.GPS, {
            vm.editDraft { it.copy(locationSource = LocationSource.GPS) }
            if (DeviceEnv.hasLocation(c)) fix() else ask()
        }, sub = stringResource(R.string.loc_gps_sub), icon = Icons.Rounded.MyLocation)
        Choice(stringResource(R.string.loc_landmark), d.locationSource == LocationSource.LANDMARK, { vm.editDraft { it.copy(locationSource = LocationSource.LANDMARK, gpsConfirmed = false) } },
            sub = stringResource(R.string.loc_landmark_sub), icon = Icons.Rounded.Place)
        Choice(stringResource(R.string.loc_unknown), d.locationSource == LocationSource.UNKNOWN, { vm.editDraft { it.copy(locationSource = LocationSource.UNKNOWN, gpsConfirmed = false) } },
            sub = stringResource(R.string.loc_unknown_sub), icon = Icons.AutoMirrored.Rounded.Help)
    }
    when (d.locationSource) {
        LocationSource.GPS -> {
            if (locating) Banner(stringResource(R.string.loc_locating), Tone.INFO)
            else if (denied && d.lat == null) Banner(stringResource(R.string.loc_denied), Tone.WARN, title = stringResource(R.string.loc_denied_title), action = {
                GButton(stringResource(R.string.open_settings), { openAppSettings(c) }, kind = BtnKind.SECONDARY)
            })
            else if (d.lat != null) Card {
                Text(stringResource(R.string.loc_fix_title), style = MaterialTheme.typography.titleSmall, color = G.c.ink)
                KV(stringResource(R.string.loc_source), stringResource(R.string.loc_source_gps))
                KV(stringResource(R.string.loc_coords), ltr("%.5f, %.5f".format(d.lat, d.lon)))
                KV(stringResource(R.string.loc_accuracy), ltr("±${d.accuracyM ?: "?"} m"))
                KV(stringResource(R.string.loc_time), d.locationAt?.let { ltr(dayClock(it)) } ?: "—")
                if (!d.gpsConfirmed) {
                    GButton(stringResource(R.string.loc_confirm), { vm.editDraft { it.copy(gpsConfirmed = true) } }, icon = Icons.Rounded.Add)
                    GButton(stringResource(R.string.loc_retry), { if (DeviceEnv.hasLocation(c)) fix() else ask() }, kind = BtnKind.SECONDARY)
                } else Pill(stringResource(R.string.loc_confirmed), Tone.OK)
            } else GButton(stringResource(R.string.loc_try), { if (DeviceEnv.hasLocation(c)) fix() else ask() }, kind = BtnKind.SECONDARY)
        }
        LocationSource.LANDMARK -> Field(stringResource(R.string.loc_landmark_label), d.locationText, { t -> vm.editDraft { it.copy(locationText = t) } }, hint = stringResource(R.string.loc_landmark_hint))
        LocationSource.UNKNOWN -> Banner(stringResource(R.string.loc_unknown_note), Tone.WARN)
        null -> {}
    }
}

@Composable
private fun StepMore(d: SosDraft, vm: dz.pleiades.wasl.data.AppViewModel) {
    Stepper(stringResource(R.string.sos_people), d.people, { n -> vm.editDraft { it.copy(people = n) } })
    Field(stringResource(R.string.sos_note), d.note, { t -> vm.editDraft { it.copy(note = t.take(240)) } }, singleLine = false, minLines = 3,
        hint = stringResource(R.string.sos_note_hint, 240 - d.note.length))
    Banner(stringResource(R.string.sos_privacy), Tone.INFO)
}

@Composable
private fun StepReview(s: UiState, d: SosDraft) {
    val plan = LayerSelector.plan(s.settings, s.env, d.urgency)
    Card {
        KV(stringResource(R.string.rv_need), d.category?.label() ?: "—")
        KV(stringResource(R.string.rv_urgency), d.urgency.label())
        KV(stringResource(R.string.rv_people), ltr(d.people.toString()))
        KV(stringResource(R.string.rv_where), when (d.locationSource) {
            LocationSource.GPS -> stringResource(R.string.loc_source_gps) + " " + ltr("%.4f, %.4f".format(d.lat ?: 0.0, d.lon ?: 0.0))
            LocationSource.LANDMARK -> d.locationText
            else -> stringResource(R.string.loc_unknown)
        })
        if (d.note.isNotBlank()) KV(stringResource(R.string.rv_note), d.note)
    }
    SectionLabel(stringResource(R.string.rv_delivery))
    Banner(stringResource(R.string.rv_stored_first), Tone.INFO)
    if (!plan.anyEligible) Banner(stringResource(R.string.rv_no_layer), Tone.WARN)
    else Card {
        plan.layers.forEach { l ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Pill(l.layer.label(), if (l.eligible) Tone.OK else Tone.MUTE)
                Text(if (l.eligible) stringResource(R.string.rv_layer_ready) else l.block.reason(), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            }
        }
        if (d.urgency == Urgency.LIFE_THREATENING) Text(stringResource(R.string.rv_all_layers), style = MaterialTheme.typography.bodySmall, color = G.c.ink2)
    }
    if (!s.settings.demoMode) Banner(stringResource(R.string.provisional_transport), Tone.WARN)
}
