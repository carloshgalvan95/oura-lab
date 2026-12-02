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
)

fun palette(dark: Boolean): OuraPalette = if (dark) {
    OuraPalette(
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
    )
} else {
    OuraPalette(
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
