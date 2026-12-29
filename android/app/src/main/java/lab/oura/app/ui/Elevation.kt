package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import kotlin.math.min
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabElevation
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabStroke

/** One shadow layer of a card: the blur and the vertical offset, both from the generated tokens. */
internal data class ShadowLayer(val blur: Dp, val offsetY: Dp)

/** The soft ambient layer under a card for a theme. */
internal fun ambientShadowFor(dark: Boolean): ShadowLayer =
    if (dark) ShadowLayer(OuraLabElevation.DarkBlur, OuraLabElevation.DarkOffsetY)
    else ShadowLayer(OuraLabElevation.LightBlur, OuraLabElevation.LightOffsetY)

/** The tight contact layer under a card for a theme. */
internal fun contactShadowFor(dark: Boolean): ShadowLayer =
    if (dark) ShadowLayer(OuraLabElevation.DarkContactBlur, OuraLabElevation.DarkContactOffsetY)
    else ShadowLayer(OuraLabElevation.LightContactBlur, OuraLabElevation.LightContactOffsetY)

/**
 * The two native paints of a card shadow. A paint is built once per palette and density, so a draw
 * pass allocates nothing. A layer with no blur has no paint and is skipped.
 */
internal class CardShadowPaints(palette: OuraLabPalette, density: Density, ambient: Boolean = true) {
    private val contact = paintOf(contactShadowFor(palette.dark), palette.shadowContact, palette.tile, density)
    private val soft = if (ambient) paintOf(ambientShadowFor(palette.dark), palette.shadowColor, palette.tile, density) else null

    fun draw(canvas: android.graphics.Canvas, width: Float, height: Float, radiusPx: Float) {
        soft?.let { canvas.drawRoundRect(0f, 0f, width, height, radiusPx, radiusPx, it) }
        contact?.let { canvas.drawRoundRect(0f, 0f, width, height, radiusPx, radiusPx, it) }
    }

    private fun paintOf(layer: ShadowLayer, shadow: Color, fill: Color, density: Density): android.graphics.Paint? {
        val blurPx = with(density) { layer.blur.toPx() }
        if (blurPx <= 0f) return null
        val offsetPx = with(density) { layer.offsetY.toPx() }
        return android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            color = fill.toArgb()
            setShadowLayer(blurPx, 0f, offsetPx, shadow.toArgb())
        }
    }
}

/**
 * A raised surface: the two warm shadow layers drawn with `Paint.setShadowLayer`, outside the shape.
 * With [ambient] off only the tight contact layer is drawn, which is what a day of the 7 day strip uses.
 */
@Composable
internal fun Modifier.cardShadow(radius: Dp = OuraLabRadius.Story, ambient: Boolean = true): Modifier {
    val palette = LocalOuraPalette.current
    val density = LocalDensity.current
    val paints = remember(palette, density, ambient) { CardShadowPaints(palette, density, ambient) }
    return drawBehind {
        val radiusPx = radius.toPx()
        drawIntoCanvas { canvas -> paints.draw(canvas.nativeCanvas, size.width, size.height, radiusPx) }
    }
}

/**
 * A 1 dp specular line just inside the border, bright at the top edge and fading down the arc. Only a
 * theme whose `card-rim` has alpha draws it, which is dark.
 */
@Composable
private fun Modifier.specularRim(radius: Dp): Modifier {
    val palette = LocalOuraPalette.current
    if (palette.cardRim.alpha <= 0f) return this
    val density = LocalDensity.current
    val brush = remember(palette, density, radius) {
        Brush.verticalGradient(
            listOf(palette.cardRim, Color.Transparent),
            startY = 0f,
            endY = with(density) { radius.toPx() * RimFadeRadii },
        )
    }
    return drawBehind {
        val inset = OuraLabStroke.Hairline.toPx()
        drawRoundRect(
            brush,
            topLeft = Offset(inset, inset),
            size = Size(size.width - 2 * inset, size.height - 2 * inset),
            cornerRadius = CornerRadius(radius.toPx() - inset),
            style = Stroke(inset),
        )
    }
}

/** How many corner radii the rim takes to fade out, so it traces the top edge and the two arcs. */
private const val RimFadeRadii = 2.5f

/**
 * An elevated story card: the tile color, a 1 dp hairline border, two warm shadow layers, and in
 * dark a specular top rim. A canvas that draws no blur still shows the hairline, so the card edge
 * never disappears.
 */
@Composable
fun Modifier.storyCardElevation(radius: Dp = OuraLabRadius.Story): Modifier {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(radius)
    return this
        .cardShadow(radius)
        .clip(shape)
        .background(palette.tile)
        .border(OuraLabStroke.Hairline, palette.hairline, shape)
        .specularRim(radius)
}

/** A 3 dp shadow along the top inside edge of a well, so a chart sits pressed into its card. */
@Composable
fun Modifier.wellInnerShadow(): Modifier {
    val palette = LocalOuraPalette.current
    val density = LocalDensity.current
    val insetPx = with(density) { OuraLabChart.WellInset.toPx() }
    val brush = remember(palette, insetPx) {
        Brush.verticalGradient(listOf(palette.wellShadow, Color.Transparent), startY = 0f, endY = insetPx)
    }
    return drawBehind { drawRect(brush, size = Size(size.width, min(size.height, insetPx))) }
}
