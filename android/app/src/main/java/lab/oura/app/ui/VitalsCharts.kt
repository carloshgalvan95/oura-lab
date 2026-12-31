package lab.oura.app.ui

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import java.time.OffsetDateTime
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.VitalFormat
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.VitalBand
import lab.oura.app.story.VitalNight
import lab.oura.app.story.VitalsStory
import lab.oura.app.story.axisTicks
import lab.oura.app.story.vitalDomain
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The line color of a vital. The roles already exist in the palette, so no token is added. */
fun vitalColor(metric: VitalMetric, palette: OuraLabPalette): Color = when (metric) {
    VitalMetric.Hrv -> palette.moss
    VitalMetric.NightHr -> palette.indigo
    VitalMetric.Breathing -> palette.indigo
    VitalMetric.Temperature -> palette.stone
}

/** The key under the trend chart of a vital. The band words appear only when a personal range is drawn. */
fun vitalLegend(metric: VitalMetric, hasBand: Boolean): String {
    val series = if (metric == VitalMetric.Temperature) {
        "Bars: ${metric.label} (${metric.unit})"
    } else {
        "Dots: nights ${StoryFormat.MIDDOT} Line: ${metric.label} (${metric.unit})"
    }
    return if (hasBand) "$series ${StoryFormat.MIDDOT} Band: personal range" else series
}

/** The key under the overnight curves. */
const val OvernightLegend = "Lines: overnight HRV (ms) and heart rate (bpm) ${StoryFormat.MIDDOT} bedtime to wake"

/** Splits points at every missing value, so a line stops at a night with no reading. */
internal fun segmentsOf(points: List<Offset?>): List<List<Offset>> {
    val segments = ArrayList<List<Offset>>()
    var current = ArrayList<Offset>()
    points.forEach { point ->
        if (point == null) {
            if (current.isNotEmpty()) segments += current
            current = ArrayList()
        } else {
            current += point
        }
    }
    if (current.isNotEmpty()) segments += current
    return segments
}

private fun DrawScope.drawBand(plot: Plot, band: VitalBand, low: Float, high: Float, palette: OuraLabPalette) {
    val top = plot.y(band.high, low, high)
    val bottom = plot.y(band.low, low, high)
    drawRect(palette.band, Offset(plot.left, top), Size(plot.width, bottom - top))
}

private fun trendDescription(metric: VitalMetric, nights: List<VitalNight>, n: Int): String {
    val last = nights.lastOrNull { it.value(metric) != null }?.value(metric)
        ?: return "${metric.label} chart, no readings"
    return "${metric.label} chart. Last night ${VitalFormat.value(metric, last, fine = true)}. n $n."
}

/**
 * A small line of the last nights of a vital for a Today card: the personal range as a faint band
 * when one exists, a line that stops at a missing night, and the chosen night marked. No axis.
 */
@Composable
fun VitalSpark(
    values: List<Float?>,
    metric: VitalMetric,
    band: VitalBand?,
    markedIndex: Int?,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val color = vitalColor(metric, palette)
    val domain = remember(values, band, metric) { vitalDomain(metric, values, band) }
    Spacer(
        modifier
            .fillMaxWidth()
            .clearAndSetSemantics { }
            .drawWithCache {
                val plot = plotIn(size, OuraLabSpace.M, OuraLabSpace.M, OuraLabSpace.M)
                val count = values.size
                val points = values.mapIndexed { i, value ->
                    value?.let { Offset(plot.x(i, count), plot.y(it, domain.first, domain.second)) }
                }
                val line = Path()
                segmentsOf(points).forEach { segment ->
                    segment.forEachIndexed { k, at -> if (k == 0) line.moveTo(at.x, at.y) else line.lineTo(at.x, at.y) }
                }
                onDrawBehind {
                    if (band != null) drawBand(plot, band, domain.first, domain.second, palette)
                    drawPath(line, color, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    val marked = markedIndex?.let { points.getOrNull(it) }
                    if (marked != null) {
                        drawCircle(palette.well, OuraLabChart.TodayRadius.toPx() + OuraLabStroke.TodayHalo.toPx(), marked)
                        drawCircle(palette.ink, OuraLabChart.TodayRadius.toPx(), marked)
                    }
                }
            },
    )
}

/**
 * One vital over the nights in [window]: dots for the nights, a line that stops at a missing night, a
 * wash under it, the personal range as a band when the snapshot carries one, and three ticks in the
 * right margin. A tap or drag reads one night.
 */
@Composable
fun VitalTrendChart(
    story: VitalsStory,
    metric: VitalMetric,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(story, window) { story.nights.takeLast(window) }
    val values = remember(shown, metric) { shown.map { it.value(metric) } }
    val band = if (story.n >= 7) story.band(metric) else null
    val domain = remember(values, band, metric) { vitalDomain(metric, values, band) }
    val color = vitalColor(metric, palette)
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Spacer(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = trendDescription(metric, shown, story.n) }
            .drawWithCache {
                val plot = plotIn(size, OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
                val count = shown.size
                val ticks = axisTicks(domain.first, domain.second, 3)
                fun yOf(value: Float): Float = plot.y(value, domain.first, domain.second)
                val points = values.mapIndexed { i, value -> value?.let { Offset(plot.x(i, count), yOf(it)) } }
                val segments = segmentsOf(points)
                val line = Path()
                val wash = Path()
                segments.forEach { segment ->
                    segment.forEachIndexed { k, at -> if (k == 0) line.moveTo(at.x, at.y) else line.lineTo(at.x, at.y) }
                }
                segments.filter { it.size >= 2 }.forEach { segment ->
                    wash.moveTo(segment.first().x, plot.bottom)
                    segment.forEach { wash.lineTo(it.x, it.y) }
                    wash.lineTo(segment.last().x, plot.bottom)
                    wash.close()
                }
                val washTop = segments.flatten().minOfOrNull { it.y } ?: plot.top
                val washColor = if (metric == VitalMetric.Hrv) palette.mossWash else color.copy(alpha = 0.14f)
                val washBrush = Brush.verticalGradient(listOf(washColor, Color.Transparent), startY = washTop, endY = plot.bottom)
                onDrawBehind {
                    ticks.forEach { tick ->
                        drawLine(palette.hairline, Offset(plot.left, yOf(tick)), Offset(plot.right, yOf(tick)), OuraLabStroke.Hairline.toPx())
                    }
                    drawAxisTicks(measurer, micro, plot, ticks.map { VitalFormat.axisTick(metric, it) to yOf(it) })
                    if (band != null) drawBand(plot, band, domain.first, domain.second, palette)
                    if (story.early) drawHatch(Offset(plot.left, plot.top), Size(plot.width, plot.height), palette.earlyHatch)
                    if (metric == VitalMetric.Temperature) {
                        val zero = yOf(0f)
                        drawLine(palette.stone, Offset(plot.left, zero), Offset(plot.right, zero), OuraLabStroke.DataSecondary.toPx())
                        val slot = plot.width / count.coerceAtLeast(1)
                        values.forEachIndexed { i, value ->
                            val cx = plot.x(i, count)
                            if (value == null) {
                                drawLine(palette.noReading, Offset(cx - slot / 6f, zero), Offset(cx + slot / 6f, zero), OuraLabStroke.DataPrimary.toPx())
                            } else {
                                val y = yOf(value)
                                val bar = when {
                                    value > 0.5f -> palette.clay
                                    value < -0.5f -> palette.indigo
                                    else -> palette.stone
                                }
                                drawLine(bar, Offset(cx, zero), Offset(cx, y), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
                                drawCircle(bar, OuraLabChart.RawPointRadius.toPx(), Offset(cx, y))
                            }
                        }
                    } else {
                        drawPath(wash, washBrush)
                        points.forEach { at -> if (at != null) drawCircle(palette.rawPoint, OuraLabChart.RawPointRadius.toPx(), at) }
                        drawPath(line, color, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    }
                    points.lastOrNull { it != null }?.let { center ->
                        drawCircle(palette.well, OuraLabChart.TodayRadius.toPx() + OuraLabStroke.TodayHalo.toPx(), center)
                        drawCircle(palette.ink, OuraLabChart.TodayRadius.toPx(), center)
                    }
                    selected?.takeIf { it in shown.indices }?.let { index ->
                        drawSelection(plot, index, count, values[index]?.let(::yOf), palette)
                    }
                    drawDateAxis(measurer, shown.map { it.date }, micro, plot, "Latest")
                }
            },
    )
}

/**
 * One overnight series in 5 minute steps on the bedtime to wake axis of [origin] and [spanS]. The plot
 * keeps the same side margins as the hypnogram, so a sample sits under the stage it happened in. With
 * [markLowest] the lowest sample is ringed. [axis] draws the clock under the plot.
 */
@Composable
fun OvernightCurve(
    series: List<Int?>,
    startOffsetS: Long,
    stepS: Int,
    spanS: Long,
    origin: OffsetDateTime,
    metric: VitalMetric,
    description: String,
    modifier: Modifier = Modifier,
    markLowest: Boolean = false,
    axis: Boolean = true,
    tickCount: Int = 3,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val color = vitalColor(metric, palette)
    val values = remember(series) { series.map { it?.toFloat() } }
    val domain = remember(values, metric) { vitalDomain(metric, values, null) }
    val micro = type.micro.copy(color = palette.ink3)
    val axisBottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val bottom = if (axis) axisBottom else OuraLabSpace.S
    Spacer(
        modifier
            .fillMaxWidth()
            .semantics { contentDescription = description }
            .drawWithCache {
                val plot = plotIn(size, OuraLabSpace.M, OuraLabSpace.S, bottom, AxisLabelMargin)
                val span = spanS.coerceAtLeast(1L).toFloat()
                fun xOf(index: Int): Float = plot.left + plot.width * ((startOffsetS + index.toLong() * stepS) / span).coerceIn(0f, 1f)
                fun yOf(value: Float): Float = plot.y(value, domain.first, domain.second)
                val points = values.mapIndexed { i, value -> value?.let { Offset(xOf(i), yOf(it)) } }
                val line = Path()
                segmentsOf(points).forEach { segment ->
                    segment.forEachIndexed { k, at -> if (k == 0) line.moveTo(at.x, at.y) else line.lineTo(at.x, at.y) }
                }
                val ticks = axisTicks(domain.first, domain.second, tickCount)
                val floor = if (markLowest) values.filterNotNull().minOrNull() else null
                val lowest = if (floor == null) -1 else values.indexOfFirst { it == floor }
                onDrawBehind {
                    ticks.forEach { tick ->
                        drawLine(palette.hairline, Offset(plot.left, yOf(tick)), Offset(plot.right, yOf(tick)), OuraLabStroke.Hairline.toPx())
                    }
                    drawAxisTicks(measurer, micro, plot, ticks.map { VitalFormat.axisTick(metric, it) to yOf(it) })
                    drawPath(line, color, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    points.getOrNull(lowest)?.let { at ->
                        drawCircle(palette.well, OuraLabChart.TodayRadius.toPx() + OuraLabStroke.TodayHalo.toPx(), at)
                        drawCircle(color, OuraLabChart.TodayRadius.toPx(), at, style = Stroke(OuraLabStroke.DataSecondary.toPx()))
                    }
                    if (axis) {
                        val y = plot.bottom + OuraLabSpace.S.toPx()
                        val steps = (spanS / stepS.coerceAtLeast(1)).coerceAtLeast(1L)
                        listOf(0f to 0L, 0.5f to (steps / 2) * stepS, 1f to spanS).forEach { (align, offsetS) ->
                            val clock = origin.plusSeconds(offsetS).toLocalTime()
                            drawAxisLabel(measurer, StoryFormat.clock(clock), micro, plot.left + plot.width * align, y, align, plot)
                        }
                    }
                }
            },
    )
}
