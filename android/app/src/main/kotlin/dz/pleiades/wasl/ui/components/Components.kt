package dz.pleiades.wasl.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Error
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import dz.pleiades.wasl.R
import dz.pleiades.wasl.ui.theme.G
import androidx.compose.ui.res.stringResource

enum class Tone { OK, WARN, ERR, INFO, MUTE }

@Composable fun Tone.fg(): Color = when (this) { Tone.OK -> G.c.ok; Tone.WARN -> G.c.warn; Tone.ERR -> G.c.err; Tone.INFO -> G.c.info; Tone.MUTE -> G.c.ink3 }
@Composable fun Tone.bg(): Color = when (this) { Tone.OK -> G.c.okBg; Tone.WARN -> G.c.warnBg; Tone.ERR -> G.c.errBg; Tone.INFO -> G.c.infoBg; Tone.MUTE -> G.c.sunken }
fun Tone.icon(): ImageVector = when (this) { Tone.OK -> Icons.Rounded.CheckCircle; Tone.WARN -> Icons.Rounded.Warning; Tone.ERR -> Icons.Rounded.Error; Tone.INFO -> Icons.Rounded.Info; Tone.MUTE -> Icons.Rounded.Schedule }

/** Wraps a run so coordinates, IDs, numbers and phone numbers keep their order inside Arabic text. */
fun ltr(s: String) = "⁦$s⁩"

/** Status is an icon plus words, never colour alone. */
@Composable
fun Pill(text: String, tone: Tone, modifier: Modifier = Modifier) {
    Row(
        modifier.clip(RoundedCornerShape(50)).background(tone.bg()).padding(horizontal = 12.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(tone.icon(), null, Modifier.size(16.dp), tint = tone.fg())
        Text(text, style = MaterialTheme.typography.labelMedium, color = tone.fg())
    }
}

@Composable
fun Banner(text: String, tone: Tone, modifier: Modifier = Modifier, title: String? = null, action: (@Composable () -> Unit)? = null) {
    Column(
        modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(tone.bg()).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.Top) {
            Icon(tone.icon(), null, Modifier.size(22.dp), tint = tone.fg())
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                if (title != null) Text(title, style = MaterialTheme.typography.titleSmall, color = tone.fg())
                Text(text, style = MaterialTheme.typography.bodyMedium, color = G.c.ink)
            }
        }
        action?.invoke()
    }
}

@Composable
fun Card(modifier: Modifier = Modifier, onClick: (() -> Unit)? = null, content: @Composable ColumnScope.() -> Unit) {
    val m = modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(G.c.raised)
        .border(BorderStroke(1.dp, G.c.line), RoundedCornerShape(16.dp))
    Column(
        (if (onClick != null) m.clickable(role = Role.Button, onClick = onClick) else m).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp), content = content,
    )
}

enum class BtnKind { PRIMARY, SECONDARY, DANGER, GHOST }

/** Minimum 52dp tall and full width by default: usable with one thumb and with gloves. */
@Composable
fun GButton(
    text: String, onClick: () -> Unit, modifier: Modifier = Modifier, kind: BtnKind = BtnKind.PRIMARY,
    icon: ImageVector? = null, enabled: Boolean = true,
) {
    val (bgc, fgc, border) = when (kind) {
        BtnKind.PRIMARY -> Triple(G.c.forest, G.c.onForest, Color.Transparent)
        BtnKind.SECONDARY -> Triple(G.c.raised, G.c.forest.takeIf { !G.c.isDark } ?: G.c.link, G.c.lineInput)
        BtnKind.DANGER -> Triple(G.c.err.takeIf { !G.c.isDark } ?: G.c.coral, Color.White.takeIf { !G.c.isDark } ?: G.c.forestDeep, Color.Transparent)
        BtnKind.GHOST -> Triple(Color.Transparent, G.c.link, Color.Transparent)
    }
    val alpha = if (enabled) 1f else 0.45f
    Row(
        modifier.fillMaxWidth().heightIn(min = 52.dp).clip(RoundedCornerShape(14.dp))
            .background(bgc.copy(alpha = bgc.alpha * alpha)).border(BorderStroke(1.5.dp, border), RoundedCornerShape(14.dp))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick).padding(horizontal = 18.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) { Icon(icon, null, Modifier.size(22.dp), tint = fgc.copy(alpha = alpha)); Spacer(Modifier.width(10.dp)) }
        Text(text, style = MaterialTheme.typography.labelLarge, color = fgc.copy(alpha = alpha), textAlign = TextAlign.Center)
    }
}

@Composable
fun ScreenTitle(title: String, sub: String? = null, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(title, style = MaterialTheme.typography.headlineSmall, color = G.c.ink)
        if (sub != null) Text(sub, style = MaterialTheme.typography.bodyMedium, color = G.c.ink3)
    }
}

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, modifier.padding(top = 8.dp), style = MaterialTheme.typography.titleSmall, color = G.c.ink2)
}

/** Top bar with an optional back arrow. The arrow mirrors in right-to-left so it points the way "back" goes. */
@Composable
fun TopBar(title: String, onBack: (() -> Unit)?, trailing: (@Composable RowScope.() -> Unit)? = null) {
    Row(
        Modifier.fillMaxWidth().background(G.c.forest).statusBarsPadding().heightIn(min = 60.dp).padding(horizontal = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (onBack != null) {
            Box(
                Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = onBack),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, stringResource(R.string.back), tint = G.c.onForest) }
        } else Spacer(Modifier.width(12.dp))
        Text(title, Modifier.weight(1f).padding(horizontal = 8.dp), style = MaterialTheme.typography.titleLarge, color = G.c.onForest, maxLines = 1)
        trailing?.invoke(this)
    }
}

@Composable
fun Page(content: @Composable ColumnScope.() -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp), content = content,
    )
}

/** Labelled input. The label stays visible above the field; hints and errors are text, not colour. */
@Composable
fun Field(
    label: String, value: String, onChange: (String) -> Unit, modifier: Modifier = Modifier,
    hint: String? = null, error: String? = null, singleLine: Boolean = true, minLines: Int = 1,
    keyboard: KeyboardType = KeyboardType.Text, isLtr: Boolean = false, visual: Boolean = false,
) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(label, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
        OutlinedTextField(
            value = value, onValueChange = onChange, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
            singleLine = singleLine, minLines = minLines, isError = error != null,
            visualTransformation = if (visual) androidx.compose.ui.text.input.PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
            keyboardOptions = KeyboardOptions(keyboardType = keyboard),
            textStyle = MaterialTheme.typography.bodyLarge.copy(
                color = G.c.ink, textDirection = if (isLtr) androidx.compose.ui.text.style.TextDirection.Ltr else androidx.compose.ui.text.style.TextDirection.Content,
            ),
            shape = RoundedCornerShape(12.dp),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = G.c.forest.takeIf { !G.c.isDark } ?: G.c.sage, unfocusedBorderColor = G.c.lineInput,
                errorBorderColor = G.c.err, focusedContainerColor = G.c.raised, unfocusedContainerColor = G.c.raised,
                errorContainerColor = G.c.raised, cursorColor = G.c.ink,
            ),
        )
        if (error != null) Text(error, style = MaterialTheme.typography.bodySmall, color = G.c.err)
        else if (hint != null) Text(hint, style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
    }
}

/** One option in a single-choice group: whole row is the target, selection shown by mark and border, not colour alone. */
@Composable
fun Choice(label: String, selected: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier, sub: String? = null, icon: ImageVector? = null) {
    val shape = RoundedCornerShape(14.dp)
    Row(
        modifier.fillMaxWidth().heightIn(min = 56.dp).clip(shape)
            .background(if (selected) G.c.okBg else G.c.raised)
            .border(BorderStroke(if (selected) 2.dp else 1.dp, if (selected) G.c.ok else G.c.line), shape)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick).padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (icon != null) Icon(icon, null, Modifier.size(24.dp), tint = if (selected) G.c.ok else G.c.ink2)
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
            if (sub != null) Text(sub, style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
        }
        Box(Modifier.size(24.dp).clip(CircleShape).border(BorderStroke(2.dp, if (selected) G.c.ok else G.c.lineInput), CircleShape), contentAlignment = Alignment.Center) {
            if (selected) Box(Modifier.size(12.dp).clip(CircleShape).background(G.c.ok))
        }
    }
}

@Composable
fun ToggleRow(title: String, sub: String?, checked: Boolean, onChange: (Boolean) -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    Row(
        modifier.fillMaxWidth().heightIn(min = 56.dp)
            .toggleable(value = checked, enabled = enabled, role = Role.Switch, onValueChange = onChange).padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
            if (sub != null) Text(sub, style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
        }
        Switch(
            checked = checked, onCheckedChange = null, enabled = enabled,
            colors = SwitchDefaults.colors(checkedTrackColor = G.c.forest.takeIf { !G.c.isDark } ?: G.c.sage, checkedThumbColor = Color.White, uncheckedTrackColor = G.c.sunken, uncheckedBorderColor = G.c.lineInput),
        )
    }
}

/** Key and value on one line, value isolated so numbers and IDs keep their order. */
@Composable
fun KV(label: String, value: String, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
        Text(label, Modifier.weight(0.45f), style = MaterialTheme.typography.bodyMedium, color = G.c.ink3)
        Text(value, Modifier.weight(0.55f), style = MaterialTheme.typography.bodyMedium, color = G.c.ink, textAlign = TextAlign.End)
    }
}

@Composable
fun Divider() { Box(Modifier.fillMaxWidth().height(1.dp).background(G.c.line)) }

/** Row that opens another screen. The chevron mirrors in right-to-left. */
@Composable
fun NavRow(title: String, sub: String?, icon: ImageVector, onClick: () -> Unit, trailing: String? = null) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 60.dp).clickable(role = Role.Button, onClick = onClick).padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Box(Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(G.c.okBg), contentAlignment = Alignment.Center) {
            Icon(icon, null, Modifier.size(22.dp), tint = G.c.ok)
        }
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
            if (sub != null) Text(sub, style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
        }
        if (trailing != null) Text(trailing, style = MaterialTheme.typography.labelMedium, color = G.c.ink3)
        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, null, tint = G.c.mute)
    }
}

@Composable
fun BottomBarItem(label: String, icon: ImageVector, selected: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier, badge: Int = 0) {
    Column(
        modifier.heightIn(min = 64.dp).selectable(selected = selected, role = Role.Tab, onClick = onClick).padding(vertical = 8.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Box(
            Modifier.clip(RoundedCornerShape(50)).background(if (selected) G.c.okBg else Color.Transparent).padding(horizontal = 18.dp, vertical = 4.dp),
            contentAlignment = Alignment.Center,
        ) { Icon(icon, null, Modifier.size(24.dp), tint = if (selected) G.c.ok else G.c.ink3) }
        Text(label, style = MaterialTheme.typography.labelSmall, color = if (selected) G.c.ok else G.c.ink3, maxLines = 1)
    }
}

@Composable
fun BottomBar(content: @Composable RowScope.() -> Unit) {
    Column(Modifier.fillMaxWidth().background(G.c.surface).navigationBarsPadding()) {
        Divider()
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceAround, content = content)
    }
}

/** A numeric stepper with 52dp targets, for the number of people. */
@Composable
fun Stepper(label: String, value: Int, onChange: (Int) -> Unit, min: Int = 1, max: Int = 99, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(label, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            StepBtn("−", enabled = value > min) { onChange(value - 1) }
            Text(ltr(value.toString()), style = MaterialTheme.typography.headlineSmall, color = G.c.ink, modifier = Modifier.width(56.dp), textAlign = TextAlign.Center)
            StepBtn("+", enabled = value < max) { onChange(value + 1) }
        }
    }
}

@Composable
private fun StepBtn(t: String, enabled: Boolean, onClick: () -> Unit) {
    Box(
        Modifier.size(52.dp).clip(RoundedCornerShape(14.dp)).background(G.c.raised).border(BorderStroke(1.5.dp, G.c.lineInput), RoundedCornerShape(14.dp))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) { Text(t, style = MaterialTheme.typography.headlineSmall, color = if (enabled) G.c.ink else G.c.mute) }
}

/** One timeline step: dot, carrier chip, wording and time. */
@Composable
fun TimelineStep(title: String, time: String, carrier: String, tone: Tone, note: String? = null, last: Boolean = false) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(28.dp).clip(CircleShape).background(tone.bg()), contentAlignment = Alignment.Center) {
                Icon(tone.icon(), null, Modifier.size(18.dp), tint = tone.fg())
            }
            if (!last) Box(Modifier.width(2.dp).height(34.dp).background(G.c.line))
        }
        Column(Modifier.weight(1f).padding(bottom = if (last) 0.dp else 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = G.c.ink)
            Text("$carrier · $time", style = MaterialTheme.typography.bodySmall, color = G.c.ink3)
            if (note != null) Text(note, style = MaterialTheme.typography.bodySmall, color = G.c.ink2)
        }
    }
}
