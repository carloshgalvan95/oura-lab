package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.Dp
import lab.oura.design.OuraLabElevation
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabStroke

/** The card's blur and vertical offset for a theme, from the generated elevation tokens. */
internal fun shadowFor(dark: Boolean): Pair<Dp, Dp> =
    if (dark) OuraLabElevation.DarkBlur to OuraLabElevation.DarkOffsetY
    else OuraLabElevation.LightBlur to OuraLabElevation.LightOffsetY

/**
 * An elevated story card: the tile color, a 1 dp hairline border, and a warm shadow drawn with
 * `Paint.setShadowLayer`. A canvas that draws no blur still shows the hairline, so the card edge
 * never disappears.
 */
@Composable
fun Modifier.storyCardElevation(radius: Dp = OuraLabRadius.Story): Modifier {
    val palette = LocalOuraPalette.current
    val (blur, offsetY) = shadowFor(palette.dark)
    val shape = RoundedCornerShape(radius)
    return this
        .drawBehind {
            val blurPx = blur.toPx()
            if (blurPx <= 0f) return@drawBehind
            drawIntoCanvas { canvas ->
                val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                    color = palette.tile.toArgb()
                    setShadowLayer(blurPx, 0f, offsetY.toPx(), palette.shadowColor.toArgb())
                }
                val r = radius.toPx()
                canvas.nativeCanvas.drawRoundRect(0f, 0f, size.width, size.height, r, r, paint)
            }
        }
        .clip(shape)
        .background(palette.tile)
        .border(OuraLabStroke.Hairline, palette.hairline, shape)
}
