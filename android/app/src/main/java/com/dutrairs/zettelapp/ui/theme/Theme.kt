package com.dutrairs.zettelapp.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.text.selection.LocalTextSelectionColors
import androidx.compose.foundation.text.selection.TextSelectionColors
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalContext

/** The desktop's theme names (settings key ui/theme): system, light, dark, black, contrast. */
object ThemeMode {
    const val SYSTEM = "system"
    const val LIGHT = "light"
    const val DARK = "dark"
    const val BLACK = "black"
    const val CONTRAST = "contrast"
    val all = listOf(SYSTEM, LIGHT, DARK, BLACK, CONTRAST)
}

// ZettelApp blue: the launcher icon's #1B5FD9 as primary, with Material 3 tonal roles around it.
private val LightScheme = lightColorScheme(
    primary = Color(0xFF1B5FD9),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFD8E2FF),
    onPrimaryContainer = Color(0xFF001A41),
    inversePrimary = Color(0xFFAEC6FF),
    secondary = Color(0xFF565E71),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFDAE2F9),
    onSecondaryContainer = Color(0xFF131C2B),
    tertiary = Color(0xFF705575),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFFAD8FD),
    onTertiaryContainer = Color(0xFF28132E),
    background = Color(0xFFF9F9FF),
    onBackground = Color(0xFF191C20),
    surface = Color(0xFFF9F9FF),
    onSurface = Color(0xFF191C20),
    surfaceVariant = Color(0xFFE0E2EC),
    onSurfaceVariant = Color(0xFF44474E),
    surfaceTint = Color(0xFF1B5FD9),
    inverseSurface = Color(0xFF2E3036),
    inverseOnSurface = Color(0xFFF0F0F7),
    error = Color(0xFFBA1A1A),
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFFFDAD6),
    onErrorContainer = Color(0xFF410002),
    outline = Color(0xFF74777F),
    outlineVariant = Color(0xFFC4C6D0),
    scrim = Color(0xFF000000),
    surfaceBright = Color(0xFFF9F9FF),
    surfaceDim = Color(0xFFD9D9E0),
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFF3F3FA),
    surfaceContainer = Color(0xFFEDEDF4),
    surfaceContainerHigh = Color(0xFFE7E8EE),
    surfaceContainerHighest = Color(0xFFE2E2E9),
)

private val DarkScheme = darkColorScheme(
    primary = Color(0xFFAEC6FF),
    onPrimary = Color(0xFF002E69),
    primaryContainer = Color(0xFF00458F),
    onPrimaryContainer = Color(0xFFD8E2FF),
    inversePrimary = Color(0xFF1B5FD9),
    secondary = Color(0xFFBEC6DC),
    onSecondary = Color(0xFF283141),
    secondaryContainer = Color(0xFF3E4759),
    onSecondaryContainer = Color(0xFFDAE2F9),
    tertiary = Color(0xFFDDBCE0),
    onTertiary = Color(0xFF3F2844),
    tertiaryContainer = Color(0xFF573E5C),
    onTertiaryContainer = Color(0xFFFAD8FD),
    background = Color(0xFF111318),
    onBackground = Color(0xFFE2E2E9),
    surface = Color(0xFF111318),
    onSurface = Color(0xFFE2E2E9),
    surfaceVariant = Color(0xFF44474E),
    onSurfaceVariant = Color(0xFFC4C6D0),
    surfaceTint = Color(0xFFAEC6FF),
    inverseSurface = Color(0xFFE2E2E9),
    inverseOnSurface = Color(0xFF2E3036),
    error = Color(0xFFFFB4AB),
    onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A),
    onErrorContainer = Color(0xFFFFDAD6),
    outline = Color(0xFF8E9099),
    outlineVariant = Color(0xFF44474E),
    scrim = Color(0xFF000000),
    surfaceBright = Color(0xFF37393E),
    surfaceDim = Color(0xFF111318),
    surfaceContainerLowest = Color(0xFF0C0E13),
    surfaceContainerLow = Color(0xFF191C20),
    surfaceContainer = Color(0xFF1D2024),
    surfaceContainerHigh = Color(0xFF282A2F),
    surfaceContainerHighest = Color(0xFF33353A),
)

/** The desktop's high-contrast theme: pure black under pure white, one loud yellow accent. */
private val ContrastScheme = darkColorScheme(
    primary = Color(0xFFFFD60A),
    onPrimary = Color(0xFF000000),
    primaryContainer = Color(0xFFFFD60A),
    onPrimaryContainer = Color(0xFF000000),
    inversePrimary = Color(0xFF000000),
    secondary = Color(0xFFFFFFFF),
    onSecondary = Color(0xFF000000),
    secondaryContainer = Color(0xFF2B2B2B),
    onSecondaryContainer = Color(0xFFFFFFFF),
    tertiary = Color(0xFF7FE0FF),
    onTertiary = Color(0xFF000000),
    tertiaryContainer = Color(0xFF2B2B2B),
    onTertiaryContainer = Color(0xFFFFFFFF),
    background = Color(0xFF000000),
    onBackground = Color(0xFFFFFFFF),
    surface = Color(0xFF000000),
    onSurface = Color(0xFFFFFFFF),
    surfaceVariant = Color(0xFF1A1A1A),
    onSurfaceVariant = Color(0xFFE6E6E6),
    surfaceTint = Color(0x00000000),
    inverseSurface = Color(0xFFFFFFFF),
    inverseOnSurface = Color(0xFF000000),
    error = Color(0xFFFF6B6B),
    onError = Color(0xFF000000),
    errorContainer = Color(0xFFFF6B6B),
    onErrorContainer = Color(0xFF000000),
    outline = Color(0xFFFFFFFF),
    outlineVariant = Color(0xFF8A8A8A),
    scrim = Color(0xFF000000),
    surfaceBright = Color(0xFF1A1A1A),
    surfaceDim = Color(0xFF000000),
    surfaceContainerLowest = Color(0xFF000000),
    surfaceContainerLow = Color(0xFF0D0D0D),
    surfaceContainer = Color(0xFF121212),
    surfaceContainerHigh = Color(0xFF1A1A1A),
    surfaceContainerHighest = Color(0xFF242424),
)

/** A dark scheme over pure black, for OLED screens (the desktop's "Black" theme). */
private fun ColorScheme.onBlack(): ColorScheme = copy(
    background = Color.Black,
    surface = Color.Black,
    surfaceDim = Color.Black,
    surfaceContainerLowest = Color.Black,
    surfaceContainerLow = Color(0xFF0B0B0D),
    surfaceContainer = Color(0xFF111114),
    surfaceContainerHigh = Color(0xFF1A1A1E),
    surfaceContainerHighest = Color(0xFF242428),
)

/** Colours the screens need beyond the Material roles. */
@Immutable
data class ZettelColors(
    val isDark: Boolean,
    val isContrast: Boolean,
    /** Tag and cluster colours, the desktop's palette (light or dark variant). */
    val groups: List<Color>,
    /** Links, in notes and in the app: the chosen secondary colour, else the primary. */
    val link: Color = Color(0xFF1B5FD9),
    /** Selected text: the chosen highlight colour, else the primary. */
    val highlight: Color = Color(0xFF1B5FD9),
)

private val GroupsLight = listOf(
    0xFF2A78D6, 0xFFEB6834, 0xFF1BAF7A, 0xFFEDA100, 0xFFE87BA4, 0xFF008300, 0xFF6250D6, 0xFFE34948,
).map(::Color)
private val GroupsDark = listOf(
    0xFF3987E5, 0xFFD95926, 0xFF199E70, 0xFFC98500, 0xFFD55181, 0xFF008300, 0xFF9085E9, 0xFFE66767,
).map(::Color)

val LocalZettelColors = staticCompositionLocalOf { ZettelColors(false, false, GroupsLight) }

/** The colours a user may choose over any theme, as the desktop names them (settings ui/colour/…). */
val THEME_COLOURS = listOf("primary", "secondary", "highlight", "text")

/** Black or white, whichever reads better on [color]. */
private fun readableOn(color: Color): Color = if (color.luminance() > 0.5f) Color.Black else Color.White

/** [color] at [share] over [background], as one opaque colour. */
private fun mix(color: Color, background: Color, share: Float): Color = lerp(background, color, share).copy(alpha = 1f)

/** The scheme with the user's chosen colours over its own, as the desktop's theme.customised. */
private fun ColorScheme.customised(chosen: Map<String, Color>): ColorScheme {
    var s = this
    chosen["primary"]?.let { p ->
        val tint = mix(p, s.surface, 0.3f)
        s = s.copy(
            primary = p,
            onPrimary = readableOn(p),
            surfaceTint = p,
            primaryContainer = tint,
            onPrimaryContainer = readableOn(tint),
            secondaryContainer = mix(p, s.surface, 0.22f),
        )
    }
    chosen["text"]?.let { t ->
        s = s.copy(onSurface = t, onBackground = t, onSurfaceVariant = mix(t, s.surface, 0.75f))
    }
    return s
}

@Composable
fun ZettelTheme(
    mode: String = ThemeMode.SYSTEM,
    wallpaperColors: Boolean = true,
    colours: Map<String, String> = emptyMap(),
    content: @Composable () -> Unit,
) {
    val systemDark = isSystemInDarkTheme()
    val dark = when (mode) {
        ThemeMode.LIGHT -> false
        ThemeMode.DARK, ThemeMode.BLACK, ThemeMode.CONTRAST -> true
        else -> systemDark
    }
    val context = LocalContext.current
    val dynamic = wallpaperColors && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
    val scheme = when {
        mode == ThemeMode.CONTRAST -> ContrastScheme
        dynamic && dark -> dynamicDarkColorScheme(context)
        dynamic -> dynamicLightColorScheme(context)
        dark -> DarkScheme
        else -> LightScheme
    }.let { if (mode == ThemeMode.BLACK) it.onBlack() else it }
    val chosen = colours.filterKeys { it in THEME_COLOURS }.mapNotNull { (k, v) -> parseColorOrNull(v)?.let { k to it } }.toMap()
    val custom = scheme.customised(chosen)
    val highlight = chosen["highlight"] ?: custom.primary
    val extra = ZettelColors(
        dark,
        mode == ThemeMode.CONTRAST,
        if (dark) GroupsDark else GroupsLight,
        link = chosen["secondary"] ?: custom.primary,
        highlight = highlight,
    )
    val selection = TextSelectionColors(handleColor = highlight, backgroundColor = highlight.copy(alpha = 0.4f))
    CompositionLocalProvider(LocalZettelColors provides extra, LocalTextSelectionColors provides selection) {
        MaterialTheme(colorScheme = custom, content = content)
    }
}

/** A colour written as #rrggbb, or null when it is not one. */
fun parseColorOrNull(hex: String): Color? =
    if (hex.isBlank()) null else runCatching { Color(android.graphics.Color.parseColor(hex)) }.getOrNull()

/** A colour written as #rrggbb by the core, or [fallback]. */
fun parseColor(hex: String, fallback: Color = Color(0xFF898781)): Color =
    runCatching { Color(android.graphics.Color.parseColor(hex)) }.getOrDefault(fallback)
