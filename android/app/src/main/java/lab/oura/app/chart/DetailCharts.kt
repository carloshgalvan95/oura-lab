package lab.oura.app.chart

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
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
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke
import kotlin.math.max
import kotlin.math.min

@Composable
fun DetailPlot(block: ChartBlock, hero: Boolean, modifier: Modifier = Modifier, selected: Int? = null) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val values = if (block.type == "columns") block.balance else block.index
    BoxWithConstraints(modifier) {
        Canvas(Modifier.fillMaxSize()) {
            if (block.n == 0 || values.isEmpty()) return@Canvas
            drawDetailPlot(
                values = values,
                days = block.days,
                columns = block.type == "columns",
                hero = hero,
                early = block.early || block.n < CALIBRATION_NIGHTS,
                low = block.n < 5,
                colors = colors,
                measurer = measurer,
                micro = type.micro,
                label = type.label,
                selected = selected,
                ewma = block.ewma,
                holdLow = block.holdLow,
                holdHigh = block.holdHigh,
                baseLow = block.baseLow,
                baseHigh = block.baseHigh,
            )
        }
    }
}

private fun DrawScope.drawDetailPlot(
    values: List<Float?>,
    days: List<String>,
    columns: Boolean,
    hero: Boolean,
    early: Boolean,
    low: Boolean,
    colors: OuraPalette,
    measurer: TextMeasurer,
    micro: TextStyle,
    label: TextStyle,
    selected: Int? = null,
    ewma: List<Float?> = emptyList(),
    holdLow: Float? = null,
    holdHigh: Float? = null,
    baseLow: Float? = null,
    baseHigh: Float? = null,
) {
    val lane = OuraLabSpace.S3xl.toPx()
    val axis = OuraLabSpace.Xl.toPx()
    val plotTop = lane
    val plotBottom = size.height - axis
    val plotLeft = 0f
    val plotRight = size.width - if (hero) 56f * density else 8f * density
    if (plotBottom <= plotTop) return
    val present = values.filterNotNull()
    if (present.isEmpty()) return
    val hold = holdBand(holdLow, holdHigh)
    val band = if (hero) hold else baseBand(baseLow, baseHigh)
    val edges = when {
        hero -> listOf(hold.first, hold.second)
        band != null -> listOf(band.first, band.second)
        else -> emptyList()
    }
    val domain = plotDomain(values, includeZero = !hero, edges = edges)
    val lo = domain.first
    val hi = domain.second
    fun yOf(value: Float): Float {
        val span = max(hi - lo, 0.2f)
        return plotBottom - (value - lo) / span * (plotBottom - plotTop)
    }
    fun xOf(index: Int): Float {
        val n = max(values.size - 1, 1)
        return plotLeft + (plotRight - plotLeft) * index / n
    }
    val gap = OuraLabSpace.S.toPx()
    val lastWord = if (columns) "last night" else "today"
    val lastStyle = micro.copy(color = colors.ink, fontWeight = FontWeight.SemiBold)
    val lastMeasured = measurer.measure(lastWord, lastStyle)
    val lastX = (size.width - lastMeasured.size.width).coerceAtLeast(0f)
    val todayTop = plotBottom + 4f * density
    val todayBox = InkBox(
        lastX,
        todayTop,
        lastX + lastMeasured.size.width,
        todayTop + lastMeasured.size.height,
    )
    if (band != null) {
        val bandTop = yOf(band.second)
        val bandBottom = yOf(band.first)
        drawRect(
            colors.baseBand,
            Offset(plotLeft, min(bandTop, bandBottom)),
            Size(plotRight - plotLeft, kotlin.math.abs(bandBottom - bandTop)),
        )
        val dots = PathEffect.dashPathEffect(floatArrayOf(OuraLabStroke.RefDashOn.toPx(), OuraLabStroke.RefDashOff.toPx()))
        drawLine(colors.stone, Offset(plotLeft, bandTop), Offset(plotRight, bandTop), OuraLabStroke.Hairline.toPx(), pathEffect = dots)
        drawLine(colors.stone, Offset(plotLeft, bandBottom), Offset(plotRight, bandBottom), OuraLabStroke.Hairline.toPx(), pathEffect = dots)
    }
    if (hero) {
        val bandTop = yOf(hold.second)
        val bandBottom = yOf(hold.first)
        val quiet = micro.copy(color = colors.ink3)
        val occupied = mutableListOf(todayBox)
        fun zoneWord(text: String, anchorY: Float) {
            val measured = measurer.measure(text, quiet)
            val box = placeZoneWord(
                anchorX = plotRight + 4f * density,
                anchorY = anchorY,
                textWidth = measured.size.width.toFloat(),
                textHeight = measured.size.height.toFloat(),
                plotTop = plotTop,
                plotBottom = plotBottom,
                avoid = occupied,
                gap = gap,
            )
            occupied.add(box)
            drawText(measured, topLeft = Offset(box.left, box.top))
        }
        zoneWord("recover", yOf(hold.second + 0.2f))
        zoneWord("hold", (bandTop + bandBottom) / 2f)
        zoneWord("push", yOf(hold.first - 0.2f))
    }
    if (columns) {
        val zero = yOf(0f)
        drawLine(colors.stone, Offset(plotLeft, zero), Offset(plotRight, zero), OuraLabStroke.Hairline.toPx())
        val slot = (plotRight - plotLeft) / max(values.size, 1)
        val weekends = weekendIndices(days).toSet()
        values.forEachIndexed { index, value ->
            if (value == null) return@forEachIndexed
            val left = plotLeft + index * slot + slot * 0.14f
            val right = left + slot * 0.72f
            val y = yOf(value)
            val top = min(y, zero)
            val bottom = max(y, zero)
            drawRect(if (value >= 0f) colors.moss else colors.clay, Offset(left, top), Size(right - left, bottom - top))
            if (index == selected) {
                val outset = OuraLabSpace.S2xs.toPx()
                drawRect(
                    colors.ink,
                    Offset(left - outset, top - outset),
                    Size(right - left + outset * 2f, bottom - top + outset * 2f),
                    style = Stroke(OuraLabStroke.DataSecondary.toPx()),
                )
            }
            if (index in weekends) {
                clipRect(left, top, right, bottom) {
                    hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.weekendHatch.alpha, colors.weekendHatch)
                }
            }
        }
        val words = micro.copy(color = colors.ink2)
        drawText(measurer.measure("recovery", words), topLeft = Offset(plotRight - 64f * density, plotTop))
        drawText(measurer.measure("stress", words), topLeft = Offset(plotRight - 48f * density, plotBottom - 16f * density))
    } else {
        values.forEachIndexed { index, value ->
            if (value == null) return@forEachIndexed
            val radius = if (low) OuraLabStroke.Pebble.toPx() / 2f else OuraLabStroke.Point.toPx() / 2f
            val center = Offset(xOf(index), yOf(value))
            if (low) {
                drawCircle(colors.rawPoint, radius, center, style = Stroke(OuraLabStroke.DataSecondary.toPx()))
            } else {
                drawCircle(colors.rawPoint, radius, center)
            }
            if (index == selected) {
                val ring = OuraLabStroke.Today.toPx() / 2f + OuraLabStroke.TodayHalo.toPx() + OuraLabSpace.S2xs.toPx()
                drawCircle(colors.ink, ring, center, style = Stroke(OuraLabStroke.DataSecondary.toPx()))
            }
        }
        if (!low) {
            val mean = if (ewma.size == values.size && ewma.any { it != null }) ewma else rollingMean(values)
            val dash = if (early) PathEffect.dashPathEffect(floatArrayOf(OuraLabStroke.DashOn.toPx(), OuraLabStroke.DashOff.toPx())) else null
            var previous: Offset? = null
            mean.forEachIndexed { index, value ->
                val point = if (value == null) null else Offset(xOf(index), yOf(value))
                if (previous != null && point != null) {
                    drawLine(colors.moss, previous, point, if (hero) OuraLabStroke.Hero.toPx() else OuraLabStroke.DataPrimary.toPx(), pathEffect = dash)
                }
                previous = point
            }
        }
        val last = values.indexOfLast { it != null }
        if (last >= 0 && !hero) {
            val text = values[last]?.let { formatMark(it) } ?: ""
            val style = label.copy(color = colors.ink, fontWeight = FontWeight.SemiBold)
            val measured = measurer.measure(text, style)
            val textWidth = measured.size.width.toFloat()
            val textHeight = measured.size.height.toFloat()
            val radius = if (low) OuraLabStroke.Pebble.toPx() / 2f else OuraLabStroke.Point.toPx() / 2f
            val cx = xOf(last)
            val cy = yOf(values[last] ?: 0f)
            val clear = radius + gap
            val x = (cx - textWidth - gap).coerceIn(plotLeft, (plotRight - textWidth).coerceAtLeast(plotLeft))
            val y = (cy - clear - textHeight).coerceIn(plotTop, (plotBottom - textHeight).coerceAtLeast(plotTop))
            val preferred = InkBox(x, y, x + textWidth, y + textHeight)
            val blocked = values.mapIndexedNotNull { index, value ->
                if (value == null) null else {
                    val px = xOf(index)
                    val py = yOf(value)
                    InkBox(px - clear, py - clear, px + clear, py + clear)
                }
            } + todayBox
            val box = nudgeClear(
                preferred = preferred,
                bounds = InkBox(plotLeft, plotTop, plotRight, plotBottom),
                blocked = blocked,
                gap = 1f,
            )
            drawText(measured, topLeft = Offset(box.left, box.top))
        }
    }
    if (early) {
        clipRect(plotLeft, plotTop, plotRight, plotBottom) {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.earlyRegion.alpha, colors.earlyRegion)
        }
    }
    val ticks = detailTicks(values.size, if (size.width < 340f * density) 3 else 5, plotLeft, plotRight, lastWord)
    val tickStyle = micro.copy(color = colors.ink3)
    ticks.forEach { tick ->
        val last = tick.index == values.lastIndex
        if (last) {
            drawText(lastMeasured, topLeft = Offset(lastX, plotBottom + 4f * density))
            return@forEach
        }
        val text = shortDay(days.getOrNull(tick.index))
        val measured = measurer.measure(text, tickStyle)
        val right = tick.x + measured.size.width
        if (right + OuraLabSpace.S.toPx() > lastX) return@forEach
        drawText(measured, topLeft = Offset(tick.x, plotBottom + 4f * density))
    }
}
