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
    bgSurface = Color(0xFF1A1A1E),
    border = Color(0xFF26262D),
    textPrimary = Color(0xFFFFFFFF),
    textSecondary = Color(0xFF8E8E93),
    textMuted = Color(0xFF636366),
    accent = Color(0xFF0A84FF),
    green = Color(0xFF34C759),
    red = Color(0xFFFF453A),
    amber = Color(0xFFFF9F0A),
    switchOff = Color(0xFF333338),
    segmentActiveBg = Color(0xFF2E2E36),
)

val AmoledPalette = NetBlockerColors(
    isDark = true,
    bgWindow = Color(0xFF000000),
    bgSurface = Color(0xFF111114),
    border = Color(0xFF222228),
    textPrimary = Color(0xFFFFFFFF),
    textSecondary = Color(0xFF98989F),
    textMuted = Color(0xFF636366),
    accent = Color(0xFF0A84FF),
    green = Color(0xFF30D158),
    red = Color(0xFFFF453A),
    amber = Color(0xFFFF9F0A),
    switchOff = Color(0xFF2C2C30),
    segmentActiveBg = Color(0xFF242429),
)

val MidnightPalette = NetBlockerColors(
    isDark = true,
    bgWindow = Color(0xFF0D1117),
    bgSurface = Color(0xFF161B22),
    border = Color(0xFF262E3A),
    textPrimary = Color(0xFFF0F6FC),
    textSecondary = Color(0xFF8B949E),
    textMuted = Color(0xFF6E7681),
    accent = Color(0xFF2F81F7),
    green = Color(0xFF3FB950),
    red = Color(0xFFF85149),
    amber = Color(0xFFD29922),
    switchOff = Color(0xFF30363D),
    segmentActiveBg = Color(0xFF262F3B),
)

val LightPalette = NetBlockerColors(
    isDark = false,
    bgWindow = Color(0xFFF2F2F7),
    bgSurface = Color(0xFFFFFFFF),
    border = Color(0xFFE2E2E8),
    textPrimary = Color(0xFF1C1C1E),
    textSecondary = Color(0xFF6C6C70),
    textMuted = Color(0xFF8E8E93),
    accent = Color(0xFF007AFF),
    green = Color(0xFF28CD41),
    red = Color(0xFFFF3B30),
    amber = Color(0xFFFF9500),
    switchOff = Color(0xFFD2D2D7),
    segmentActiveBg = Color(0xFFE5E5EA),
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
