package lab.oura.app.chart

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.ui.LocalOuraPalette
import lab.oura.app.ui.LocalOuraType
import lab.oura.app.ui.OuraPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun LagMapChart(block: ChartBlock, modifier: Modifier, footprint: ColumnsFootprint) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(modifier) {
        BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
            val variant = lagVariant(footprint, maxWidth.value, maxHeight.value)
            val measurer = rememberTextMeasurer()
            val model = layoutLagMap(
                cells = block.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
                width = maxWidth.value,
                height = maxHeight.value,
                variant = variant,
                fontSize = type.micro.fontSize.value,
                labelLine = type.micro.lineHeight.value,
                well = OuraLabSpace.S2xl.value,
                gap = OuraLabSpace.Xs.value,
                pebble = OuraLabStroke.Pebble.value,
                inset = OuraLabSpace.S2xs.value,
                floorDiameter = OuraLabSpace.S.value,
            )
            Canvas(Modifier.fillMaxSize()) {
                drawLagMap(model, colors, measurer, type.micro, block.n)
            }
        }
    }
}

private fun DrawScope.drawLagMap(
    model: LagMapLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    micro: TextStyle,
    n: Int,
) {
    if (model.empty) return
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.RefDashOn.toPx(), OuraLabStroke.RefDashOff.toPx()),
    )
    model.wells.forEach { well ->
        val box = well.box
        drawRoundRect(
            colors.sunken,
            Offset(box.left * density, box.top * density),
            Size((box.right - box.left) * density, (box.bottom - box.top) * density),
            androidx.compose.ui.geometry.CornerRadius(OuraLabRadius.Xs.toPx()),
        )
        val cell = well.cell
        if (cell != null && cell.early && cell.rho != null) {
            clipRect(box.left * density, box.top * density, box.right * density, box.bottom * density) {
                hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), 0.55f)
            }
        }
        well.nText?.let { text ->
            val style = micro.copy(color = colors.ink3)
            drawText(measurer.measure(text, style), topLeft = Offset(box.left * density, (box.top + 8f) * density))
        }
        well.stone?.let { stone -> drawStone(stone, colors, dash) }
    }
    if (model.variant == LagVariant.MATRIX) {
        listOf(0 to "same day", 1 to "next day", 2 to "2 days later").forEachIndexed { index, (lag, word) ->
            val on = lag == model.selectedLag
            val style = micro.copy(
                color = if (on) colors.ink else colors.ink2,
                fontWeight = if (on) FontWeight.SemiBold else FontWeight.Normal,
            )
            drawText(measurer.measure(word, style), topLeft = Offset((8f + index * 88f) * density, 4f * density))
        }
    }
    model.labels.forEach { label ->
        val style = micro.copy(
            color = when {
                label.ink3 -> colors.ink3
                label.strong -> colors.ink
                else -> colors.ink2
            },
            fontWeight = if (label.strong) FontWeight.SemiBold else FontWeight.Normal,
            lineHeight = micro.fontSize,
        )
        clipRect(label.box.left * density, label.box.top * density, label.box.right * density, label.box.bottom * density) {
            drawText(measurer.measure(label.text, style), topLeft = Offset(label.box.left * density, label.box.top * density))
        }
    }
    if (model.key) {
        val style = micro.copy(color = colors.ink2)
        val y = if (model.variant == LagVariant.TWO_BY_ONE) {
            28f * density
        } else {
            ((model.wells.maxOfOrNull { it.box.bottom } ?: 0f) + 22f) * density
        }
        val x0 = if (model.variant == LagVariant.TWO_BY_ONE) size.width - 88f * density else 8f * density
        if (y < size.height - 8f) {
            drawCircle(colors.moss, 4f * density, Offset(x0, y))
            drawText(measurer.measure("together", style), topLeft = Offset(x0 + 8f * density, y - 8f * density))
            val side = model.variant == LagVariant.TWO_BY_ONE
            val xOpp = if (side) x0 else x0 + 78f * density
            val yOpp = if (side) y + 16f * density else y
            drawOval(
                colors.clay,
                Offset(xOpp - 5f * density, yOpp - 2.5f * density),
                Size(10f * density, 5f * density),
            )
            drawText(measurer.measure("opposite", style), topLeft = Offset(xOpp + 8f * density, yOpp - 8f * density))
            if (!side && y + 18f * density < size.height) {
                val x3 = xOpp + 78f * density
                listOf(2f, 3.2f, 4.6f).forEachIndexed { index, radius ->
                    drawCircle(colors.moss, radius * density, Offset(x3 + index * 12f * density, y))
                }
                drawText(measurer.measure("stronger", style), topLeft = Offset(x3 + 40f * density, y - 8f * density))
            }
        }
    }
    model.swatch?.let { box ->
        clipRect(box.left * density, box.top * density, box.right * density, box.bottom * density) {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), 0.55f)
        }
        drawRoundRect(
            colors.ochre,
            Offset(box.left * density, box.top * density),
            Size((box.right - box.left) * density, (box.bottom - box.top) * density),
            androidx.compose.ui.geometry.CornerRadius(OuraLabRadius.Xs.toPx()),
            style = Stroke(OuraLabStroke.Hairline.toPx()),
        )
        val radius = OuraLabStroke.Pebble.toPx() / 2f
        repeat(14) { index ->
            val cx = (box.right + 8f + index * 7f) * density
            if (cx + radius > size.width) return@repeat
            val cy = ((box.top + box.bottom) / 2f) * density
            if (index < n.coerceAtMost(14)) drawCircle(colors.ink2, radius * 0.8f, Offset(cx, cy))
            else drawCircle(colors.stone, radius * 0.7f, Offset(cx, cy), style = Stroke(OuraLabStroke.Hairline.toPx()))
        }
    }
}

private fun DrawScope.drawStone(stone: LagStone, colors: OuraPalette, dash: PathEffect) {
    val center = Offset(stone.cx * density, stone.cy * density)
    val color = if (stone.positive) colors.moss else colors.clay
    val rx = stone.rx * density
    val ry = stone.ry * density
    val halo = OuraLabStroke.PointHalo.toPx()
    if (stone.hollow) {
        drawOval(colors.tile, Offset(center.x - rx, center.y - ry), Size(rx * 2f, ry * 2f))
        drawOval(
            color,
            Offset(center.x - rx, center.y - ry),
            Size(rx * 2f, ry * 2f),
            style = Stroke(OuraLabStroke.DataSecondary.toPx(), pathEffect = dash),
        )
    } else {
        drawOval(colors.tile, Offset(center.x - rx - halo, center.y - ry - halo), Size((rx + halo) * 2f, (ry + halo) * 2f))
        drawOval(color, Offset(center.x - rx, center.y - ry), Size(rx * 2f, ry * 2f))
    }
}
