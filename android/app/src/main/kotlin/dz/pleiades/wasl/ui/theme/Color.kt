package dz.pleiades.wasl.ui.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/**
 * Tokens from the GAITH brand sheet (Deep Forest Green, Sage, Amber, Terracotta, Ivory, Dark Slate) and the web design,
 * so the handset and the browser read as one product. Status colours always travel with text or an icon.
 */
@Immutable
class GaithColors(
    val isDark: Boolean,
    val bg: Color, val surface: Color, val raised: Color, val sunken: Color,
    val line: Color, val lineInput: Color,
    val ink: Color, val ink2: Color, val ink3: Color, val mute: Color,
    val forest: Color, val forestDeep: Color, val onForest: Color, val onForest2: Color,
    val sage: Color, val amber: Color, val coral: Color, val link: Color,
    val ok: Color, val okBg: Color, val warn: Color, val warnBg: Color,
    val err: Color, val errBg: Color, val info: Color, val infoBg: Color,
)

val LightGaith = GaithColors(
    isDark = false,
    bg = Color(0xFFEFECE1), surface = Color(0xFFF8F6EE), raised = Color(0xFFFCFBF7), sunken = Color(0xFFE6E2D3),
    line = Color(0xFFD2CDBA), lineInput = Color(0xFF7B8C84),
    ink = Color(0xFF132A24), ink2 = Color(0xFF3E5750), ink3 = Color(0xFF566B64), mute = Color(0xFF8A958F),
    forest = Color(0xFF1A4338), forestDeep = Color(0xFF112E26), onForest = Color(0xFFF8F6EE), onForest2 = Color(0xFFC3D3CB),
    sage = Color(0xFF3FA383), amber = Color(0xFFE59B3C), coral = Color(0xFFD86B4D), link = Color(0xFF25705A),
    ok = Color(0xFF25705A), okBg = Color(0xFFD9EEE5), warn = Color(0xFF8A5200), warnBg = Color(0xFFFAEBD2),
    err = Color(0xFFB3402A), errBg = Color(0xFFFBE9E4), info = Color(0xFF2C6477), infoBg = Color(0xFFDCEBF0),
)

/** Night and emergency reading: Dark Slate ground, lifted greens, same meaning for every status colour. */
val DarkGaith = GaithColors(
    isDark = true,
    bg = Color(0xFF0E1F1A), surface = Color(0xFF142923), raised = Color(0xFF1A322B), sunken = Color(0xFF0A1713),
    line = Color(0xFF2A4a40), lineInput = Color(0xFF7E9A90),
    ink = Color(0xFFEFECE1), ink2 = Color(0xFFC3D3CB), ink3 = Color(0xFFA2B7AE), mute = Color(0xFF7E9A90),
    forest = Color(0xFF2A6152), forestDeep = Color(0xFF112E26), onForest = Color(0xFFF8F6EE), onForest2 = Color(0xFFC3D3CB),
    sage = Color(0xFF3FA383), amber = Color(0xFFE59B3C), coral = Color(0xFFE5826A), link = Color(0xFF6CCBAA),
    ok = Color(0xFF6CCBAA), okBg = Color(0xFF16382F), warn = Color(0xFFEFB562), warnBg = Color(0xFF3A2A12),
    err = Color(0xFFF0907A), errBg = Color(0xFF3F1E17), info = Color(0xFF8CC3D6), infoBg = Color(0xFF16323B),
)
