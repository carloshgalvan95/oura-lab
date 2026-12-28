package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import lab.oura.design.OuraLabDarkColors
import lab.oura.design.OuraLabLightColors
import lab.oura.design.OuraLabType

data class OuraPalette(
    val dark: Boolean,
    val ground: Color,
    val tile: Color,
    val sunken: Color,
    val hairline: Color,
    val ink: Color,
    val ink2: Color,
    val ink3: Color,
    val clay: Color,
    val ochre: Color,
    val moss: Color,
    val stone: Color,
    val sand: Color,
    val rawPoint: Color,
    val earlyRegion: Color,
    val weekendHatch: Color,
    val baseBand: Color,
    val push: Color,
    val hold: Color,
    val recover: Color,
    val scrim: Color,
    val glassDense: Color,
    val glassBorder: Color,
)

fun palette(dark: Boolean): OuraPalette = if (dark) {
    OuraPalette(
        dark = true,
        ground = OuraLabDarkColors.Ground,
        tile = OuraLabDarkColors.Tile,
        sunken = OuraLabDarkColors.Sunken,
        hairline = OuraLabDarkColors.Hairline,
        ink = OuraLabDarkColors.Ink,
        ink2 = OuraLabDarkColors.Ink2,
        ink3 = OuraLabDarkColors.Ink3,
        clay = OuraLabDarkColors.Clay,
        ochre = OuraLabDarkColors.Ochre,
        moss = OuraLabDarkColors.Moss,
        stone = OuraLabDarkColors.Stone,
        sand = OuraLabDarkColors.Sand,
        rawPoint = OuraLabDarkColors.RawPoint,
        earlyRegion = OuraLabDarkColors.EarlyRegion,
        weekendHatch = OuraLabDarkColors.WeekendHatch,
        baseBand = OuraLabDarkColors.BaseBand,
        push = OuraLabDarkColors.Push,
        hold = OuraLabDarkColors.Hold,
        recover = OuraLabDarkColors.Recover,
        scrim = OuraLabDarkColors.Scrim,
        glassDense = OuraLabDarkColors.GlassDense,
        glassBorder = OuraLabDarkColors.GlassBorder,
    )
} else {
    OuraPalette(
        dark = false,
        ground = OuraLabLightColors.Ground,
        tile = OuraLabLightColors.Tile,
        sunken = OuraLabLightColors.Sunken,
        hairline = OuraLabLightColors.Hairline,
        ink = OuraLabLightColors.Ink,
        ink2 = OuraLabLightColors.Ink2,
        ink3 = OuraLabLightColors.Ink3,
        clay = OuraLabLightColors.Clay,
        ochre = OuraLabLightColors.Ochre,
        moss = OuraLabLightColors.Moss,
        stone = OuraLabLightColors.Stone,
        sand = OuraLabLightColors.Sand,
        rawPoint = OuraLabLightColors.RawPoint,
        earlyRegion = OuraLabLightColors.EarlyRegion,
        weekendHatch = OuraLabLightColors.WeekendHatch,
        baseBand = OuraLabLightColors.BaseBand,
        push = OuraLabLightColors.Push,
        hold = OuraLabLightColors.Hold,
        recover = OuraLabLightColors.Recover,
        scrim = OuraLabLightColors.Scrim,
        glassDense = OuraLabLightColors.GlassDense,
        glassBorder = OuraLabLightColors.GlassBorder,
    )
}

val LocalOuraPalette = staticCompositionLocalOf { palette(dark = false) }
val LocalOuraType = staticCompositionLocalOf { OuraLabType(16f) }
val LocalReducedMotion = staticCompositionLocalOf { false }

@Composable
fun OuraTheme(
    dark: Boolean,
    typeBase: Float,
    reducedMotion: Boolean,
    content: @Composable () -> Unit,
) {
    val colors = palette(dark)
    CompositionLocalProvider(
        LocalOuraPalette provides colors,
        LocalOuraType provides OuraLabType(typeBase),
        LocalReducedMotion provides reducedMotion,
    ) {
        Box(
            Modifier
                .fillMaxSize()
                .background(colors.ground),
        ) {
            content()
        }
    }
}

/** Palette and type only, with no ground fill. For controls drawn over a screen that has its own. */
@Composable
fun OuraOverlayTheme(
    dark: Boolean,
    typeBase: Float,
    reducedMotion: Boolean,
    content: @Composable () -> Unit,
) {
    CompositionLocalProvider(
        LocalOuraPalette provides palette(dark),
        LocalOuraType provides OuraLabType(typeBase),
        LocalReducedMotion provides reducedMotion,
        content = content,
    )
}
