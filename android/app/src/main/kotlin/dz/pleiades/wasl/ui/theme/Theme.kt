package dz.pleiades.wasl.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.platform.LocalLayoutDirection

val LocalGaith = staticCompositionLocalOf { LightGaith }

/** Shorthand for the active palette: `G.ink`, `G.forest`, ... */
object G {
    val c: GaithColors @Composable get() = LocalGaith.current
}

@Composable
fun WASLTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    val g = if (dark) DarkGaith else LightGaith
    val scheme = if (dark) darkColorScheme(
        primary = g.sage, onPrimary = g.forestDeep, secondary = g.forest, background = g.bg, onBackground = g.ink,
        surface = g.surface, onSurface = g.ink, surfaceVariant = g.sunken, onSurfaceVariant = g.ink2,
        error = g.err, outline = g.lineInput, outlineVariant = g.line,
    ) else lightColorScheme(
        primary = g.forest, onPrimary = g.onForest, secondary = g.sage, background = g.bg, onBackground = g.ink,
        surface = g.surface, onSurface = g.ink, surfaceVariant = g.sunken, onSurfaceVariant = g.ink2,
        error = g.err, outline = g.lineInput, outlineVariant = g.line,
    )
    // Arabic first: the layout is right-to-left whatever the handset's language is.
    CompositionLocalProvider(LocalGaith provides g, LocalLayoutDirection provides LayoutDirection.Rtl) {
        MaterialTheme(colorScheme = scheme, typography = GaithTypography, content = content)
    }
}
