package lab.oura.app.chart

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Density
import java.time.LocalDate
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.ui.LocalOuraPalette
import lab.oura.app.ui.LocalOuraType
import lab.oura.app.ui.OuraPalette
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun ScatterChart(
    block: ChartBlock,
    modifier: Modifier,
    hero: Boolean,
    footprint: ColumnsFootprint,
    selected: Int? = null,
    suppressEarlyChip: Boolean = false,
) {
    val early = block.early || block.n in 1 until CALIBRATION_NIGHTS
    val oneByOne = footprint == ColumnsFootprint.ONE_BY_ONE
    BoxWithConstraints(modifier) {
        val room = !oneByOne && maxHeight >= 120.trayDp()
        Column(Modifier.fillMaxSize()) {
            if (early && room && footprint != ColumnsFootprint.DETAIL && !suppressEarlyChip) {
                EarlyChip()
                Spacer(Modifier.height(OuraLabSpace.Xs))
                PebbleRow(block.n)
            }
            val colors = LocalOuraPalette.current
            val type = LocalOuraType.current
            val measurer = rememberTextMeasurer()
            val density = LocalDensity.current
            val label = type.micro.copy(color = colors.ink, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
            val note = type.annotation.copy(color = colors.ink2)
            val headline = block.kg.lastOrNull { it != null }?.let { formatMark(it) } ?: ""
            val slopeText = block.weeklySlope?.let { slope ->
                val number = formatMark(slope)
                if (footprint == ColumnsFootprint.DETAIL) {
                    val signed = if (slope > 0f && !number.startsWith("+")) "+$number" else number
                    "$signed kg/wk"
                } else {
                    number
                }
            } ?: ""
            BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
                val model = layoutScatter(
                    values = block.kg,
                    days = block.days,
                    n = block.n,
                    earlyFlag = block.early,
                    weeklySlope = block.weeklySlope,
                    slopeLow = block.slopeLow,
                    slopeHigh = block.slopeHigh,
                    width = maxWidth.value,
                    height = maxHeight.value,
                    oneByOne = oneByOne,
                    labelLine = with(density) { type.micro.lineHeight.toDp().value },
                    lastLabelWidth = textWidth(measurer, density, headline, label),
                    annotationWidth = textWidth(measurer, density, slopeText, note),
                    todayIso = LocalDate.now().toString(),
                    slopeLabel = if (footprint == ColumnsFootprint.DETAIL) slopeText else null,
                    showValue = footprint != ColumnsFootprint.DETAIL,
                    anchorIndex = block.anchorDay?.let { day ->
                        block.days.indexOf(day).takeIf { it >= 0 && block.anchorKg != null }
                    },
                    anchorKg = block.anchorKg,
                )
                Canvas(Modifier.fillMaxSize()) {
                    drawScatter(model, colors, measurer, label, note, hero, early)
                    model.points.firstOrNull { it.index == selected }?.let { point ->
                        val center = Offset(point.x * this.density, point.y * this.density)
                        val ring = OuraLabStroke.Today.toPx() / 2f + OuraLabStroke.TodayHalo.toPx() + OuraLabSpace.S2xs.toPx()
                        drawCircle(colors.ink, ring, center, style = Stroke(width = OuraLabStroke.DataSecondary.toPx()))
                    }
                }
            }
        }
    }
}

@Composable
fun StackedChart(
    block: ChartBlock,
    modifier: Modifier,
    footprint: ColumnsFootprint,
    selected: Int? = null,
    suppressEarlyChip: Boolean = false,
) {
    val early = block.early || block.n in 1 until CALIBRATION_NIGHTS
    val oneByOne = footprint == ColumnsFootprint.ONE_BY_ONE
    BoxWithConstraints(modifier) {
        val room = !oneByOne && maxHeight >= 120.trayDp()
        Column(Modifier.fillMaxSize()) {
            if (early && room && footprint != ColumnsFootprint.DETAIL && !suppressEarlyChip) {
                EarlyChip()
                Spacer(Modifier.height(OuraLabSpace.Xs))
                PebbleRow(block.n)
            }
            val colors = LocalOuraPalette.current
            val type = LocalOuraType.current
            val measurer = rememberTextMeasurer()
            val density = LocalDensity.current
            val label = type.micro.copy(color = colors.ink2)
            val strong = type.micro.copy(color = colors.ink, fontWeight = FontWeight.SemiBold)
            val ordered = orderSeries(block.series, block.rampOrder)
            val widest = ordered.maxOfOrNull { textWidth(measurer, density, seriesDisplayName(it), label) } ?: 0f
            BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
                val model = layoutStacked(
                    series = ordered.map { seriesDisplayName(it) to it.values },
                    days = block.days,
                    n = block.n,
                    earlyFlag = block.early,
                    width = maxWidth.value,
                    height = maxHeight.value,
                    oneByOne = oneByOne,
                    labelLine = with(density) { type.micro.lineHeight.toDp().value },
                    labelWidth = widest,
                    layerGap = OuraLabStroke.DataSecondary.value,
                    footprint = footprint,
                )
                Canvas(Modifier.fillMaxSize()) {
                    drawStacked(model, colors, measurer, label, strong, early)
                    if (selected != null) {
                        val column = model.layers.filter { it.day == selected }
                        if (column.isNotEmpty()) {
                            val px = this.density
                            val left = column.minOf { it.x } * px - OuraLabSpace.S2xs.toPx()
                            val top = column.minOf { it.top } * px - OuraLabSpace.S2xs.toPx()
                            val right = column.maxOf { it.x + it.width } * px + OuraLabSpace.S2xs.toPx()
                            val bottom = column.maxOf { it.top + it.height } * px + OuraLabSpace.S2xs.toPx()
                            drawRoundRect(
                                colors.ink,
                                Offset(left, top),
                                Size(right - left, bottom - top),
                                CornerRadius(OuraLabSpace.S2xs.toPx()),
                                style = Stroke(width = OuraLabStroke.DataSecondary.toPx()),
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun textWidth(measurer: TextMeasurer, density: Density, text: String, style: TextStyle): Float {
    if (text.isEmpty()) return 0f
    val width = measurer.measure(text, style).size.width
    return with(density) { width.toDp().value }
}

private fun DrawScope.drawScatter(
    model: ScatterLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    label: TextStyle,
    note: TextStyle,
    hero: Boolean,
    early: Boolean,
) {
    if (model.empty) return
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.DashOn.toPx(), OuraLabStroke.DashOff.toPx()),
    )
    model.gridY.forEach { y ->
        drawLine(
            colors.hairline,
            Offset(model.plot.left * density, y * density),
            Offset(model.plot.right * density, y * density),
            strokeWidth = OuraLabStroke.Hairline.toPx(),
        )
    }
    val low = model.bandLow
    val high = model.bandHigh
    if (low != null && high != null) {
        val path = Path().apply {
            moveTo(low.x1 * density, low.y1 * density)
            lineTo(low.x2 * density, low.y2 * density)
            lineTo(high.x2 * density, high.y2 * density)
            lineTo(high.x1 * density, high.y1 * density)
            close()
        }
        drawPath(path, colors.ink.copy(alpha = 0.05f))
    }
    model.trend?.let { line ->
        val stroke = if (hero) OuraLabStroke.Hero else OuraLabStroke.DataPrimary
        drawLine(
            colors.moss,
            Offset(line.x1 * density, line.y1 * density),
            Offset(line.x2 * density, line.y2 * density),
            strokeWidth = stroke.toPx(),
        )
    }
    val radius = OuraLabSpace.S2xs.toPx()
    model.points.forEach { point ->
        val center = Offset(point.x * density, point.y * density)
        val color = colors.rawPoint
        if (model.hollow) {
            drawCircle(color, radius, center, style = Stroke(width = OuraLabStroke.DataSecondary.toPx(), pathEffect = dash))
        } else {
            drawCircle(color, radius, center)
        }
    }
    model.todayIndex?.let { index ->
        model.points.firstOrNull { it.index == index }?.let { point ->
            val center = Offset(point.x * density, point.y * density)
            drawCircle(colors.tile, OuraLabStroke.Today.toPx() / 2f + OuraLabStroke.TodayHalo.toPx(), center)
            drawCircle(colors.stone, OuraLabStroke.Today.toPx() / 2f, center)
        }
    }
    if (early) {
        clipRect(
            model.plot.left * density,
            model.plot.top * density,
            model.plot.right * density,
            model.plot.bottom * density,
        ) {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.earlyRegion.alpha, colors.earlyRegion)
        }
    }
    paintRow(measurer, model.lastLabel, label)
    paintRow(measurer, model.annotation, note.copy(fontStyle = FontStyle.Italic))
    model.ticks.filter { it.kept }.forEach { tick ->
        paintAxis(measurer, tick, if (tick.priority >= 3) label else label.copy(color = colors.ink3, fontWeight = FontWeight.Normal))
    }
}

private fun DrawScope.drawStacked(
    model: StackedLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    label: TextStyle,
    strong: TextStyle,
    early: Boolean,
) {
    if (model.empty) return
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.DashOn.toPx(), OuraLabStroke.DashOff.toPx()),
    )
    val radius = OuraLabSpace.S2xs.toPx()
    model.layers.forEach { layer ->
        val color = layerColor(colors, layer)
        val left = layer.x * density
        val top = layer.top * density
        val size = Size(layer.width * density, layer.height * density)
        if (model.hollow) {
            drawRoundRect(
                color,
                Offset(left, top),
                size,
                CornerRadius(if (layer.outer) radius else 0f),
                style = Stroke(width = OuraLabStroke.DataSecondary.toPx(), pathEffect = dash),
            )
        } else if (layer.outer) {
            drawRoundRect(color, Offset(left, top), size, CornerRadius(radius))
            if (layer.height > 0f) {
                drawRect(color, Offset(left, top + size.height - radius), Size(size.width, radius.coerceAtMost(size.height)))
            }
        } else {
            drawRect(color, Offset(left, top), size)
        }
        if (layer.outlined && !model.hollow) {
            drawRoundRect(
                colors.stone,
                Offset(left, top),
                size,
                CornerRadius(if (layer.outer) radius else 0f),
                style = Stroke(width = OuraLabStroke.Hairline.toPx()),
            )
        }
        if (layer.weekend) {
            clipRect(left, top, left + size.width, top + size.height) {
                hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.weekendHatch.alpha, colors.weekendHatch)
            }
        }
    }
    drawLine(
        colors.hairline,
        Offset(model.plot.left * density, model.plot.bottom * density),
        Offset(model.plot.right * density, model.plot.bottom * density),
        strokeWidth = OuraLabStroke.Hairline.toPx(),
    )
    if (early) {
        clipRect(
            model.plot.left * density,
            model.plot.top * density,
            model.plot.right * density,
            model.plot.bottom * density,
        ) {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.earlyRegion.alpha, colors.earlyRegion)
        }
    }
    model.labels.forEach { mark -> paintRow(measurer, mark, label) }
    model.ticks.filter { it.kept }.forEach { tick ->
        paintAxis(measurer, tick, if (tick.text == "last night") strong else label)
    }
}

private fun layerColor(colors: OuraPalette, layer: StackLayer): Color {
    if (layer.outlined) return colors.tile
    return when (layer.series % 3) {
        0 -> colors.ink
        1 -> colors.stone
        else -> colors.sand
    }
}

private fun DrawScope.paintRow(measurer: TextMeasurer, mark: TextMark?, style: TextStyle) {
    if (mark == null || !mark.kept) return
    val box = mark.box
    clipRect(box.left * density, box.top * density, box.right * density, box.bottom * density) {
        val laid = measurer.measure(mark.text, style)
        drawText(laid, topLeft = Offset(box.left * density, box.top * density))
    }
}

private fun DrawScope.paintAxis(measurer: TextMeasurer, mark: TextMark, style: TextStyle) {
    val laid = measurer.measure(mark.text, style)
    val box = mark.box
    clipRect(box.left * density, box.top * density, box.right * density, box.bottom * density) {
        drawText(laid, topLeft = Offset(box.left * density, box.top * density))
    }
}
