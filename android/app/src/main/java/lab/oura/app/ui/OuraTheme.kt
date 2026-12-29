package lab.oura.app.ui

import android.content.SharedPreferences
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabPalettes
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabType

val LocalOuraPalette = staticCompositionLocalOf { OuraLabPalettes.Light }
val LocalOuraType = staticCompositionLocalOf { OuraLabType(OuraLabSizeClass.COMPACT) }
val LocalOuraSizeClass = staticCompositionLocalOf { OuraLabSizeClass.COMPACT }
val LocalReducedMotion = staticCompositionLocalOf { false }

/** The user's choice of theme. System follows the phone. */
enum class ThemePreference(val label: String) {
    System("System"),
    Light("Light"),
    Dark("Dark");

    /** Whether the dark palette applies, given what the system reports. */
    fun resolveDark(systemDark: Boolean): Boolean = when (this) {
        System -> systemDark
        Light -> false
        Dark -> true
    }

    companion object {
        fun parse(value: String?): ThemePreference = entries.firstOrNull { it.name == value } ?: System
    }
}

/** Keeps the theme choice in plain preferences. It holds no health data and no identifier. */
class ThemeStore(private val prefs: SharedPreferences) {
    fun read(): ThemePreference = ThemePreference.parse(prefs.getString(KEY, null))

    fun write(preference: ThemePreference) {
        prefs.edit().putString(KEY, preference.name).apply()
    }

    companion object {
        const val FILE = "oura_lab_theme"
        const val KEY = "theme"
    }
}

/** Palette, type, size class and motion for one screen, with the ground painted behind it. */
@Composable
fun OuraTheme(
    dark: Boolean,
    sizeClass: OuraLabSizeClass,
    reducedMotion: Boolean,
    content: @Composable () -> Unit,
) {
    val palette = OuraLabPalettes.of(dark)
    OuraOverlayTheme(dark, sizeClass, reducedMotion) {
        Box(
            Modifier
                .fillMaxSize()
                .background(palette.ground),
        ) {
            content()
        }
    }
}

/** Palette and type only, with no ground fill. For controls drawn over a screen that has its own. */
@Composable
fun OuraOverlayTheme(
    dark: Boolean,
    sizeClass: OuraLabSizeClass,
    reducedMotion: Boolean,
    content: @Composable () -> Unit,
) {
    val palette = OuraLabPalettes.of(dark)
    CompositionLocalProvider(
        LocalOuraPalette provides palette,
        LocalOuraType provides OuraLabType(sizeClass),
        LocalOuraSizeClass provides sizeClass,
        LocalReducedMotion provides reducedMotion,
    ) {
        MaterialTheme(colorScheme = materialScheme(palette), content = content)
    }
}

/** Only the pull to refresh indicator reads these. Everything else draws from the palette. */
private fun materialScheme(p: OuraLabPalette) = if (p.dark) {
    darkColorScheme(
        primary = p.moss,
        onPrimary = p.ctaOnMoss,
        background = p.ground,
        surface = p.tile,
        onSurface = p.ink,
        surfaceContainer = p.tile,
        surfaceContainerHigh = p.tile,
    )
} else {
    lightColorScheme(
        primary = p.moss,
        onPrimary = p.ctaOnMoss,
        background = p.ground,
        surface = p.tile,
        onSurface = p.ink,
        surfaceContainer = p.tile,
        surfaceContainerHigh = p.tile,
    )
}

@Composable
fun resolveDark(preference: ThemePreference): Boolean = preference.resolveDark(isSystemInDarkTheme())
