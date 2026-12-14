package com.rawh00l.appnetblocker.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import com.rawh00l.appnetblocker.data.AppThemeKey

@Immutable
data class NetBlockerColors(
    val isDark: Boolean,
    val bgWindow: Color,
    val bgSurface: Color,
    val border: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val textMuted: Color,
    val accent: Color,
    val green: Color,
    val red: Color,
    val amber: Color,
    val switchOff: Color,
    val segmentActiveBg: Color,
)

val ObsidianPalette = NetBlockerColors(
    isDark = true,
    bgWindow = Color(0xFF121214),
    bgSurface = Color(0xFF1B1B1F),
    border = Color(0xFF2B2B32),
    textPrimary = Color(0xFFF5F5F7),
    textSecondary = Color(0xFFAEAEB2),
    textMuted = Color(0xFF8E8E93),
    accent = Color(0xFF0A84FF),
    green = Color(0xFF34C759),
    red = Color(0xFFFF5A52),
    amber = Color(0xFFFFB340),
    switchOff = Color(0xFF36363C),
    segmentActiveBg = Color(0xFF2E2E36),
)

val AmoledPalette = NetBlockerColors(
    isDark = true,
    bgWindow = Color(0xFF000000),
    bgSurface = Color(0xFF121215),
    border = Color(0xFF24242B),
    textPrimary = Color(0xFFFFFFFF),
    textSecondary = Color(0xFFAEAEB5),
    textMuted = Color(0xFF8E8E96),
    accent = Color(0xFF0A84FF),
    green = Color(0xFF30D158),
    red = Color(0xFFFF5A52),
    amber = Color(0xFFFFB340),
    switchOff = Color(0xFF2E2E34),
    segmentActiveBg = Color(0xFF24242A),
)

val MidnightPalette = NetBlockerColors(
    isDark = true,
    bgWindow = Color(0xFF0D1117),
    bgSurface = Color(0xFF161B22),
    border = Color(0xFF2A3340),
    textPrimary = Color(0xFFF0F6FC),
    textSecondary = Color(0xFFA5B0BC),
    textMuted = Color(0xFF8B949E),
    accent = Color(0xFF2F81F7),
    green = Color(0xFF3FB950),
    red = Color(0xFFFF6B63),
    amber = Color(0xFFE3B341),
    switchOff = Color(0xFF30363D),
    segmentActiveBg = Color(0xFF262F3B),
)

val LightPalette = NetBlockerColors(
    isDark = false,
    bgWindow = Color(0xFFEFEFF4),
    bgSurface = Color(0xFFFFFFFF),
    border = Color(0xFFD8D8DF),
    textPrimary = Color(0xFF141416),
    textSecondary = Color(0xFF48484E),
    textMuted = Color(0xFF5C5C64),
    accent = Color(0xFF0062CC),
    green = Color(0xFF157A32),
    red = Color(0xFFC81E1E),
    amber = Color(0xFF9A5400),
    switchOff = Color(0xFFC6C6CE),
    segmentActiveBg = Color(0xFFFFFFFF),
)

val LocalNetBlockerColors = staticCompositionLocalOf { ObsidianPalette }

fun paletteFor(key: AppThemeKey, systemIsDark: Boolean): NetBlockerColors = when (key) {
    AppThemeKey.SYSTEM -> if (systemIsDark) ObsidianPalette else LightPalette
    AppThemeKey.OBSIDIAN -> ObsidianPalette
    AppThemeKey.AMOLED -> AmoledPalette
    AppThemeKey.MIDNIGHT -> MidnightPalette
    AppThemeKey.LIGHT -> LightPalette
}

@Composable
fun AppNetBlockerTheme(
    themeKey: AppThemeKey = AppThemeKey.SYSTEM,
    content: @Composable () -> Unit,
) {
    val systemDark = isSystemInDarkTheme()
    val palette = paletteFor(themeKey, systemDark)
    val scheme = if (palette.isDark) {
        darkColorScheme(
            primary = palette.accent,
            background = palette.bgWindow,
            surface = palette.bgSurface,
            onPrimary = Color.White,
            onBackground = palette.textPrimary,
            onSurface = palette.textPrimary,
        )
    } else {
        lightColorScheme(
            primary = palette.accent,
            background = palette.bgWindow,
            surface = palette.bgSurface,
            onPrimary = Color.White,
            onBackground = palette.textPrimary,
            onSurface = palette.textPrimary,
        )
    }

    CompositionLocalProvider(LocalNetBlockerColors provides palette) {
        MaterialTheme(
            colorScheme = scheme,
            content = content,
        )
    }
}
