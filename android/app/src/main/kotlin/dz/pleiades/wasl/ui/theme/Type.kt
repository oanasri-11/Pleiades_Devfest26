package dz.pleiades.wasl.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// System Arabic face (Noto Sans Arabic on Android). The web uses IBM Plex Sans Arabic; no font file ships in the repo yet.
private val Face = FontFamily.Default
private fun t(w: FontWeight, size: Int, line: Int) = TextStyle(fontFamily = Face, fontWeight = w, fontSize = size.sp, lineHeight = line.sp)

val GaithTypography = Typography(
    headlineLarge = t(FontWeight.Bold, 30, 42),
    headlineMedium = t(FontWeight.Bold, 26, 38),
    headlineSmall = t(FontWeight.Bold, 22, 32),
    titleLarge = t(FontWeight.Bold, 20, 30),
    titleMedium = t(FontWeight.SemiBold, 17, 26),
    titleSmall = t(FontWeight.SemiBold, 15, 24),
    bodyLarge = t(FontWeight.Normal, 17, 28),
    bodyMedium = t(FontWeight.Normal, 15, 24),
    bodySmall = t(FontWeight.Normal, 13, 20),
    labelLarge = t(FontWeight.SemiBold, 16, 24),
    labelMedium = t(FontWeight.Medium, 13, 20),
    labelSmall = t(FontWeight.Medium, 12, 18),
)
