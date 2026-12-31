package lab.oura.app.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalViewConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTag
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sqrt
import lab.oura.app.story.AssociationRow
import lab.oura.app.story.BalanceStory
import lab.oura.app.story.LagRow
import lab.oura.app.story.Night
import lab.oura.app.story.RecoveryStory
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.WeightStory
import lab.oura.app.story.Zone
import lab.oura.app.story.ZoneShare
import lab.oura.app.story.axisTicks
import lab.oura.app.story.balanceExtent
import lab.oura.app.story.weightDomain
import lab.oura.app.story.monotoneSpline
import lab.oura.app.story.recoveryDomain
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStone
import lab.oura.design.OuraLabStroke

/** The plot rectangle of a chart and the two maps from data to pixels. */
internal class Plot(val left: Float, val top: Float, val width: Float, val height: Float) {
    val right: Float get() = left + width
    val bottom: Float get() = top + height

    fun x(index: Int, count: Int): Float = if (count <= 1) left + width / 2f else left + width * index / (count - 1)

    fun x(position: Float, count: Int): Float = if (count <= 1) left + width / 2f else left + width * position / (count - 1)

    fun y(value: Float, min: Float, max: Float): Float =
        top + (max - value.coerceIn(min, max)) / (max - min) * height
}

internal fun Density.plotIn(size: Size, padX: Dp, top: Dp, bottom: Dp, right: Dp = padX): Plot {
    val left = padX.toPx()
    return Plot(left, top.toPx(), size.width - left - right.toPx(), size.height - top.toPx() - bottom.toPx())
}

internal fun DrawScope.plotOf(padX: Dp, top: Dp, bottom: Dp, right: Dp = padX): Plot = plotIn(size, padX, top, bottom, right)

/** The margin right of the recovery plot. The zone words sit in it, so no curve ever runs under a word. */
internal val ZoneLabelMargin = OuraLabChart.AxisMargin

internal val ZoneLabelGap = OuraLabChart.AxisGap

/** The margin right of a weight or balance detail plot. The axis values sit in it. */
internal val AxisLabelMargin = OuraLabChart.AxisMargin

const val WeightLegend = "Dots: readings ${StoryFormat.MIDDOT} Line: trend"
const val BalanceLegend = "Recovery ahead of stress ${StoryFormat.MIDDOT} Stress ahead of recovery"

/** The dot that ends the 7-night mean curve. */
private val CurveEndRadius = OuraLabChart.CurveEndRadius

const val RecoveryLegend = "Dots: nightly ${StoryFormat.MIDDOT} Line: 7-night mean"

internal fun TextMeasurer.label(text: String, style: TextStyle) = measure(text, style, maxLines = 1)

/** Index of the night under [x], given the plot spans [left] to [right] across [count] nights. */
fun scrubIndex(x: Float, left: Float, right: Float, count: Int): Int {
    if (count <= 1) return 0
    val fraction = ((x - left) / (right - left)).coerceIn(0f, 1f)
    return (fraction * (count - 1)).roundToInt()
}

/** What a press on a chart is turning into. */
enum class ScrubIntent { Pending, Scrub, Scroll }

/**
 * Reads a drag by its total movement since the press. Inside [slop] nothing is decided. A drag that
 * is mostly vertical is a scroll for the parent, and one that is mostly horizontal is a scrub.
 */
fun scrubIntent(dx: Float, dy: Float, slop: Float): ScrubIntent = when {
    abs(dx) <= slop && abs(dy) <= slop -> ScrubIntent.Pending
    abs(dy) > abs(dx) -> ScrubIntent.Scroll
    else -> ScrubIntent.Scrub
}

private enum class PressEnd { Tap, Scrub, Cancel }

/**
 * One gesture that reads a night. A tap reads the night under the finger when it lifts. A horizontal
 * drag, or a press held for half a long press, starts a scrub that follows the finger and keeps the
 * parent from scrolling. A vertical drag is left to the parent, so a list scrolls cleanly across a chart.
 */
internal fun Modifier.scrub(count: Int, padX: Dp, onIndex: (Int) -> Unit, padRight: Dp = padX): Modifier =
    pointerInput(count, padX, padRight) {
        val left = padX.toPx()
        val right = size.width - padRight.toPx()
        val slop = viewConfiguration.touchSlop
        val hold = viewConfiguration.longPressTimeoutMillis / 2
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false)
            var at = down.position.x
            val ended = withTimeoutOrNull(hold) {
                while (true) {
                    val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: return@withTimeoutOrNull PressEnd.Cancel
                    if (change.isConsumed) return@withTimeoutOrNull PressEnd.Cancel
                    if (!change.pressed) return@withTimeoutOrNull PressEnd.Tap
                    at = change.position.x
                    val moved = change.position - down.position
                    when (scrubIntent(moved.x, moved.y, slop)) {
                        ScrubIntent.Scroll -> return@withTimeoutOrNull PressEnd.Cancel
                        ScrubIntent.Scrub -> return@withTimeoutOrNull PressEnd.Scrub
                        ScrubIntent.Pending -> Unit
                    }
                }
            } ?: PressEnd.Scrub
            when (ended) {
                PressEnd.Cancel -> return@awaitEachGesture
                PressEnd.Tap -> onIndex(scrubIndex(down.position.x, left, right, count))
                PressEnd.Scrub -> {
                    onIndex(scrubIndex(at, left, right, count))
                    do {
                        val event = awaitPointerEvent()
                        val change = event.changes.firstOrNull { it.id == down.id } ?: break
                        if (change.pressed) {
                            onIndex(scrubIndex(change.position.x, left, right, count))
                            change.consume()
                        }
                    } while (event.changes.any { it.pressed })
                }
            }
        }
    }

/** The bottom margin of a chart with a date axis: the base, or the gap plus one label line when text is larger. */
internal fun axisBottomMargin(base: Dp, labelHeight: Dp): Dp = max(base.value, (OuraLabSpace.S + labelHeight).value).dp

/** The height of a zone bar: the base, or one text line when the system font is larger. */
internal fun zoneBarHeight(base: Dp, textHeight: Dp): Dp = max(base.value, textHeight.value).dp

@Composable
internal fun axisBottom(base: Dp, style: TextStyle, measurer: TextMeasurer): Dp {
    val density = LocalDensity.current
    val lineHeight = remember(style, density) { with(density) { measurer.label("Mon 00", style).size.height.toDp() } }
    return axisBottomMargin(base, lineHeight)
}

internal fun DrawScope.drawAxisLabel(
    measurer: TextMeasurer,
    text: String,
    style: TextStyle,
    anchorX: Float,
    y: Float,
    align: Float,
    plot: Plot,
) {
    val layout = measurer.label(text, style)
    val x = (anchorX - layout.size.width * align).coerceIn(plot.left, max(plot.left, plot.right - layout.size.width))
    drawText(layout, topLeft = Offset(x, y))
}

/** Axis values in the right margin, each centered on its height and kept inside the canvas. */
internal fun DrawScope.drawAxisTicks(measurer: TextMeasurer, style: TextStyle, plot: Plot, ticks: List<Pair<String, Float>>) {
    ticks.forEach { (text, y) ->
        val layout = measurer.label(text, style)
        val top = (y - layout.size.height / 2f).coerceIn(0f, max(0f, size.height - layout.size.height))
        drawText(layout, topLeft = Offset(plot.right + ZoneLabelGap.toPx(), top))
    }
}

internal fun DrawScope.drawDateAxis(
    measurer: TextMeasurer,
    dates: List<LocalDate>,
    style: TextStyle,
    plot: Plot,
    lastWord: String,
) {
    if (dates.isEmpty()) return
    val y = plot.bottom + OuraLabSpace.S.toPx()
    drawAxisLabel(measurer, StoryFormat.monthDay(dates.first()), style, plot.x(0, dates.size), y, 0f, plot)
    if (dates.size >= 5) {
        val mid = dates.size / 2
        drawAxisLabel(measurer, StoryFormat.monthDay(dates[mid]), style, plot.x(mid, dates.size), y, 0.5f, plot)
    }
    if (dates.size > 1) drawAxisLabel(measurer, lastWord, style, plot.right, y, 1f, plot)
}

/**
 * The recovery chart: the hold band, raw nights as dots, a 7-night monotone spline in moss that ends
 * in a dot, and the marked night as a double ring joined to the curve by a dashed guide. The three
 * zone words sit in a reserved right margin. [window] is the number of nights shown, and a tap or drag
 * reads one night. With no [markedDate] the latest night is marked.
 */
@Composable
fun RecoveryChart(
    story: RecoveryStory,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
    markedDate: LocalDate? = null,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(story.nights, window) { story.nights.takeLast(window) }
    val smooth = remember(story.smooth, window) { story.smooth.takeLast(window) }
    val domain = remember(shown, smooth) { recoveryDomain(shown.map { it.index } + smooth) }
    val curve = remember(smooth) { meanCurve(smooth) }
    val marked = story.nightOn(markedDate)
    val description = recoveryDescription(story, marked)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, ZoneLabelMargin)
    val microStyle = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, microStyle, measurer)
    val chosen: State<Int?> = rememberUpdatedState(selected)
    Spacer(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = description }
            .drawWithCache {
                val plot = plotIn(size, OuraLabSpace.M, OuraLabSpace.M + topLane, bottom, ZoneLabelMargin)
                val (min, max) = domain
                val count = shown.size
                val points = curve.map { (position, value) -> Offset(plot.x(position, count), plot.y(value, min, max)) }
                val line = Path()
                points.forEachIndexed { k, at -> if (k == 0) line.moveTo(at.x, at.y) else line.lineTo(at.x, at.y) }
                val wash = Path()
                val washBrush = if (points.size >= 2) {
                    wash.addPath(line)
                    wash.lineTo(points.last().x, plot.bottom)
                    wash.lineTo(points.first().x, plot.bottom)
                    wash.close()
                    Brush.verticalGradient(listOf(palette.mossWash, Color.Transparent), startY = points.minOf { it.y }, endY = plot.bottom)
                } else {
                    null
                }
                val end = smooth.indexOfLast { it != null }.takeIf { it >= 0 }?.let { i ->
                    Offset(plot.x(i, count), plot.y(smooth[i] ?: 0f, min, max))
                }
                onDrawBehind {
                    val bandTop = plot.y(story.holdHigh, min, max)
                    val bandBottom = plot.y(story.holdLow, min, max)
                    drawRect(palette.holdBand, Offset(plot.left, bandTop), Size(plot.width, bandBottom - bandTop))
                    drawBandEdge(plot, bandTop, palette.hold)
                    drawBandEdge(plot, bandBottom, palette.hold)
                    if (story.early) drawHatch(Offset(plot.left, plot.top), Size(plot.width, plot.height), palette.earlyHatch)
                    val zeroY = plot.y(0f, min, max)
                    drawLine(palette.hairline, Offset(plot.left, zeroY), Offset(plot.right, zeroY), OuraLabStroke.Hairline.toPx())
                    drawZoneLabels(measurer, microStyle, plot, min, max, story.holdLow, story.holdHigh)

                    if (washBrush != null) drawPath(wash, washBrush)
                    shown.forEachIndexed { i, night ->
                        val value = night.index ?: return@forEachIndexed
                        drawCircle(palette.rawPoint, OuraLabChart.RawPointRadius.toPx(), Offset(plot.x(i, count), plot.y(value, min, max)))
                    }
                    if (points.size >= 2) {
                        drawPath(line, palette.moss, style = Stroke(OuraLabStroke.Hero.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    }
                    if (end != null) drawCircle(palette.moss, CurveEndRadius.toPx(), end)
                    val markedIndex = shown.indexOfLast { it.date == marked?.date && it.index != null }
                    if (markedIndex >= 0) {
                        val x = plot.x(markedIndex, count)
                        val dot = Offset(x, plot.y(shown[markedIndex].index ?: 0f, min, max))
                        smooth.getOrNull(markedIndex)?.let { mean -> drawGuide(dot, Offset(x, plot.y(mean, min, max)), palette.ink3) }
                        val zone = shown[markedIndex].zone
                        drawMarked(dot, zone?.let { zoneColor(it, palette) } ?: palette.ink, palette)
                    }
                    chosen.value?.let { drawSelection(plot, it, count, shown.getOrNull(it)?.index?.let { v -> plot.y(v, min, max) }, palette) }
                    drawDateAxis(measurer, shown.map { it.date }, microStyle, plot, "Today")
                }
            },
    )
}

/** The 7-night mean as a monotone spline in night-index space, so it is built once per series and mapped to pixels per size. */
private fun meanCurve(smooth: List<Float?>): List<Pair<Float, Float>> {
    val xs = ArrayList<Float>()
    val ys = ArrayList<Float>()
    smooth.forEachIndexed { i, value ->
        if (value != null) {
            xs += i.toFloat()
            ys += value
        }
    }
    return if (xs.size >= 2) monotoneSpline(xs, ys) else emptyList()
}

/** A dashed hairline at one edge of the hold band, in the hold stone color. */
private fun DrawScope.drawBandEdge(plot: Plot, y: Float, color: Color) {
    val dash = PathEffect.dashPathEffect(floatArrayOf(OuraLabStroke.RefDashOn.toPx(), OuraLabStroke.RefDashOff.toPx()))
    drawLine(color, Offset(plot.left, y), Offset(plot.right, y), OuraLabStroke.Hairline.toPx(), pathEffect = dash)
}

/** recover above the hold band, hold in its middle, push below it, each centered in its own span. */
private fun DrawScope.drawZoneLabels(
    measurer: TextMeasurer,
    style: TextStyle,
    plot: Plot,
    min: Float,
    max: Float,
    low: Float,
    high: Float,
) {
    val gap = ZoneLabelGap.toPx()
    listOf(Triple("recover", max, high), Triple("hold", high, low), Triple("push", low, min)).forEach { (word, upper, lower) ->
        val layout = measurer.label(word, style)
        val centerY = (plot.y(upper, min, max) + plot.y(lower, min, max)) / 2f
        val x = (plot.right + gap).coerceAtMost(size.width - layout.size.width - gap / 2f)
        drawText(layout, topLeft = Offset(x, centerY - layout.size.height / 2f))
    }
}

/** A dashed vertical guide from a night to the 7-night mean at the same position. */
private fun DrawScope.drawGuide(from: Offset, to: Offset, color: Color) {
    val dash = PathEffect.dashPathEffect(floatArrayOf(OuraLabStroke.RefDashOn.toPx(), OuraLabStroke.RefDashOff.toPx()))
    drawLine(color, from, to, OuraLabStroke.Hairline.toPx(), pathEffect = dash)
}

/** The marked night: a well halo, a ring and a center in the color of its zone. */
private fun DrawScope.drawMarked(center: Offset, color: Color, palette: OuraLabPalette) {
    val radius = OuraLabChart.TodayRadius.toPx()
    drawCircle(palette.well, radius + OuraLabStroke.TodayHalo.toPx() * 1.75f, center)
    drawCircle(color, radius, center, style = Stroke(OuraLabStroke.DataSecondary.toPx()))
    drawCircle(color, radius * 0.55f, center)
}

internal fun DrawScope.drawSelection(plot: Plot, index: Int, count: Int, y: Float?, palette: OuraLabPalette) {
    val x = plot.x(index, count)
    drawLine(palette.ink3, Offset(x, plot.top), Offset(x, plot.bottom), OuraLabStroke.Hairline.toPx())
    if (y != null) {
        drawCircle(palette.ink, OuraLabChart.TodayRadius.toPx(), Offset(x, y), style = Stroke(OuraLabStroke.DataSecondary.toPx()))
    }
}

private fun recoveryDescription(story: RecoveryStory, night: Night?): String {
    if (story.latest == null) return "Recovery chart, no readings"
    val index = night?.index ?: return "Recovery chart. ${night?.let { StoryFormat.dayAndDate(it.date) } ?: "Chosen night"}, no reading. n ${story.n}."
    val zone = night.zone ?: return "Recovery chart"
    val which = if (night.date == story.latest.date) "Last night" else StoryFormat.dayAndDate(night.date)
    return "Recovery chart. $which ${StoryFormat.signed(index, 2)}, ${zone.word} zone. n ${story.n}."
}

/** The text of a night for a callout: date, figure and zone word. */
fun nightCallout(night: Night): String {
    val index = night.index ?: return "${StoryFormat.monthDay(night.date)} ${StoryFormat.MIDDOT} no reading"
    val zone = night.zone?.word ?: ""
    return "${StoryFormat.monthDay(night.date)} ${StoryFormat.MIDDOT} ${StoryFormat.signed(index, 2)} $zone".trim()
}

/** The weight scatter with its trend line. */
@Composable
fun WeightChart(
    story: WeightStory,
    window: Int,
    modifier: Modifier = Modifier,
    detail: Boolean = false,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val dates = story.dates.takeLast(window)
    val values = story.kg.takeLast(window)
    val present = values.filterNotNull()
    val description = story.last?.let { "Weight chart. Last ${StoryFormat.kg(it)}. n ${story.n}." } ?: "Weight chart, no readings"
    val rightMargin = if (detail) AxisLabelMargin else OuraLabSpace.M
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(values.size, OuraLabSpace.M, onScrub, rightMargin)
    val detailBottom = axisBottom(OuraLabSpace.S2xl, type.micro.copy(color = palette.ink3), measurer)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = description },
    ) {
        val bottom = if (detail) detailBottom else OuraLabSpace.S
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, rightMargin)
        if (present.isEmpty()) return@Canvas
        val (min, maxV) = weightDomain(values) ?: return@Canvas
        if (detail) {
            drawAxisTicks(measurer, type.micro.copy(color = palette.ink3), plot, axisTicks(min, maxV).map { StoryFormat.kg(it) to plot.y(it, min, maxV) })
        }
        if (story.early) drawHatch(Offset(plot.left, plot.top), Size(plot.width, plot.height), palette.earlyHatch)
        val trend = trendEnds(values, story)?.let { (first, last) ->
            Offset(plot.x(0, values.size), plot.y(first, min, maxV)) to Offset(plot.x(values.size - 1, values.size), plot.y(last, min, maxV))
        }
        trend?.let { (from, to) ->
            val wash = Path().apply {
                moveTo(from.x, from.y)
                lineTo(to.x, to.y)
                lineTo(to.x, plot.bottom)
                lineTo(from.x, plot.bottom)
                close()
            }
            drawPath(wash, Brush.verticalGradient(listOf(palette.mossWash, Color.Transparent), startY = minOf(from.y, to.y), endY = plot.bottom))
        }
        values.forEachIndexed { i, kg ->
            if (kg != null) drawCircle(palette.rawPoint, OuraLabChart.RawPointRadius.toPx(), Offset(plot.x(i, values.size), plot.y(kg, min, maxV)))
        }
        trend?.let { (from, to) -> drawLine(palette.moss, from, to, OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round) }
        val lastIndex = values.indexOfLast { it != null }
        if (lastIndex >= 0) {
            val center = Offset(plot.x(lastIndex, values.size), plot.y(values[lastIndex] ?: 0f, min, maxV))
            drawCircle(palette.well, OuraLabChart.TodayRadius.toPx() + OuraLabStroke.TodayHalo.toPx(), center)
            drawCircle(palette.ink, OuraLabChart.TodayRadius.toPx(), center)
        }
        selected?.let { drawSelection(plot, it, values.size, values.getOrNull(it)?.let { v -> plot.y(v, min, maxV) }, palette) }
        if (detail) drawDateAxis(measurer, dates, type.micro.copy(color = palette.ink3), plot, "Latest")
    }
}

/** Trend values at the first and last position. It uses the snapshot slope when present, else least squares. */
fun trendEnds(values: List<Float?>, story: WeightStory): Pair<Float, Float>? {
    val points = values.mapIndexedNotNull { i, v -> v?.let { i to it } }
    if (points.size < 2) return null
    val lastIndex = values.size - 1
    val meanX = points.map { it.first }.average().toFloat()
    val meanY = points.map { it.second }.average().toFloat()
    val slopePerNight = story.weeklySlope?.let { it / 7f } ?: run {
        val num = points.sumOf { ((it.first - meanX) * (it.second - meanY)).toDouble() }
        val den = points.sumOf { ((it.first - meanX) * (it.first - meanX)).toDouble() }
        if (den == 0.0) return null else (num / den).toFloat()
    }
    val anchorAt = story.anchorKg?.let { lastIndex.toFloat() to it } ?: (meanX to meanY)
    val at = { x: Int -> anchorAt.second + slopePerNight * (x - anchorAt.first) }
    return at(0) to at(lastIndex)
}

/** Balance as bars around zero: moss above (rises), clay below (falls). No weekend hatch. */
@Composable
fun BalanceChart(
    story: BalanceStory,
    window: Int,
    modifier: Modifier = Modifier,
    detail: Boolean = false,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val dates = story.dates.takeLast(window)
    val values = story.values.takeLast(window)
    val description = story.last?.let { "Balance chart. Last night ${StoryFormat.minutes(it)}. n ${story.n}." } ?: "Balance chart, no readings"
    val rightMargin = if (detail) AxisLabelMargin else OuraLabSpace.M
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(values.size, OuraLabSpace.M, onScrub, rightMargin)
    val detailBottom = axisBottom(OuraLabSpace.S2xl, type.micro.copy(color = palette.ink3), measurer)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = description },
    ) {
        val bottom = if (detail) detailBottom else OuraLabSpace.S
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, rightMargin)
        val extent = balanceExtent(values)
        val mid = plot.top + plot.height / 2f
        val slot = plot.width / values.size.coerceAtLeast(1)
        val barWidth = max(slot * 0.62f, 1f)
        values.forEachIndexed { i, value ->
            val cx = plot.left + slot * (i + 0.5f)
            if (value == null) {
                drawLine(palette.noReading, Offset(cx - barWidth / 3f, mid), Offset(cx + barWidth / 3f, mid), OuraLabStroke.DataPrimary.toPx())
                return@forEachIndexed
            }
            val h = abs(value) / extent * (plot.height / 2f)
            val top = if (value >= 0f) mid - h else mid
            val color = if (value >= 0f) palette.recover else palette.push
            drawRoundRect(color, Offset(cx - barWidth / 2f, top), Size(barWidth, max(h, 1f)), CornerRadius(OuraLabRadius.Xs.toPx() / 2f))
            if (selected == i) {
                drawRoundRect(
                    palette.ink,
                    Offset(cx - barWidth / 2f, top),
                    Size(barWidth, max(h, 1f)),
                    CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
                    style = Stroke(OuraLabStroke.DataSecondary.toPx()),
                )
            }
        }
        drawLine(palette.ink3, Offset(plot.left, mid), Offset(plot.right, mid), OuraLabStroke.Hairline.toPx())
        if (detail) {
            val ticks = listOf(extent, 0f, -extent).map { StoryFormat.balanceTick(it) to mid - it / extent * (plot.height / 2f) }
            drawAxisTicks(measurer, type.micro.copy(color = palette.ink3), plot, ticks)
            drawDateAxis(measurer, dates, type.micro.copy(color = palette.ink3), plot, "Latest")
        }
    }
}

/** One line of key under a chart, inside its well. */
@Composable
fun ChartLegend(text: String, modifier: Modifier = Modifier) {
    BasicText(
        text,
        style = LocalOuraType.current.micro.copy(color = LocalOuraPalette.current.ink3),
        modifier = modifier
            .fillMaxWidth()
            .padding(start = OuraLabSpace.M, end = OuraLabSpace.M, bottom = OuraLabSpace.S)
            .testTag("chart-legend"),
    )
}

/**
 * The forest of associations: one row per habit on a scale from -1 to +1. One zero line runs behind
 * every interval, so a bar that crosses zero reads at once. Each row names its point estimate and
 * its n, with the with and without split when the snapshot carries it.
 */
@Composable
fun ForestPlot(rows: List<AssociationRow>, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val zeroLine = palette.stone.copy(alpha = ZeroLineAlpha)
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        Column(
            Modifier
                .fillMaxWidth()
                .drawBehind {
                    drawLine(zeroLine, Offset(size.width / 2f, 0f), Offset(size.width / 2f, size.height), OuraLabStroke.Hairline.toPx())
                },
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
        ) {
            rows.forEach { row ->
                val reading = StoryFormat.associationReading(row.effect, row.n, row.nWith, row.nWithout)
                val description = buildString {
                    append(row.label)
                    append(", association ${StoryFormat.signed(row.effect, 2)}, ${StoryFormat.nSplit(row.n, row.nWith, row.nWithout)}")
                    if (row.early) append(", early signal")
                }
                Column(Modifier.semantics(mergeDescendants = true) { contentDescription = description }) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                        BasicText(row.label, style = type.bodyStrong.copy(color = palette.ink), modifier = Modifier.weight(1f))
                        BasicText(reading, style = type.caption.copy(color = palette.ink3))
                    }
                    Canvas(
                        Modifier
                            .fillMaxWidth()
                            .height(OuraLabChart.ForestRow - OuraLabSpace.L - OuraLabSpace.Xs)
                            .clearAndSetSemantics { },
                    ) { drawForestRow(row, palette) }
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            BasicText("less", style = type.micro.copy(color = palette.ink3))
            BasicText("0", style = type.micro.copy(color = palette.ink3))
            BasicText("more", style = type.micro.copy(color = palette.ink3))
        }
    }
}

/** The zero line of the forest: the stone color at 65%. */
private const val ZeroLineAlpha = 0.65f

private fun DrawScope.drawForestRow(row: AssociationRow, palette: OuraLabPalette) {
    val gap = OuraLabSpace.S.toPx()
    val left = gap
    val width = size.width - 2 * gap
    val midY = size.height / 2f
    fun x(v: Float) = left + (v.coerceIn(-1f, 1f) + 1f) / 2f * width
    if (row.early) drawHatch(Offset(left, 0f), Size(width, size.height), palette.earlyHatch)
    drawLine(palette.ink2, Offset(x(row.low), midY), Offset(x(row.high), midY), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
    val center = Offset(x(row.effect), midY)
    val radius = OuraLabChart.ForestDotRadius.toPx()
    if (row.early) {
        drawCircle(palette.tile, radius, center)
        drawCircle(palette.moss, radius, center, style = Stroke(OuraLabStroke.DataPrimary.toPx()))
    } else {
        drawCircle(palette.moss, radius, center)
    }
}

/** Every encoding of the lag map, in the order the legend shows them. */
val LagLegendItems: List<String> = listOf(
    "Circle: together",
    "Oval: opposite",
    "Size: strength",
    "Hatched: early signal",
    "Dash: too few nights",
)

/** The words of the lag legend as one line, for a screen reader. */
val LagLegendWords: String = LagLegendItems.joinToString(" ${StoryFormat.MIDDOT} ")

/** A key under the lag map. Each entry has a small drawing of its mark. It wraps on a narrow window. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LagLegend(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    FlowRow(
        modifier
            .fillMaxWidth()
            .clearAndSetSemantics {
                contentDescription = LagLegendWords
                testTag = "lag-legend"
            },
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.M),
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs),
    ) {
        LagLegendItems.forEachIndexed { i, text ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                Canvas(Modifier.size(width = OuraLabSpace.L, height = OuraLabSpace.L)) {
                    val c = center
                    when (i) {
                        0 -> drawCircle(palette.moss, OuraLabStone.RecoverRadius.toPx(), c)
                        1 -> drawOval(
                            palette.clay,
                            Offset(c.x - OuraLabStone.PushRx.toPx(), c.y - OuraLabStone.PushRy.toPx()),
                            Size(OuraLabStone.PushRx.toPx() * 2, OuraLabStone.PushRy.toPx() * 2),
                        )
                        2 -> {
                            drawCircle(palette.ink2, OuraLabStone.HoldRadius.toPx() * 0.6f, Offset(c.x - OuraLabSpace.Xs.toPx(), c.y))
                            drawCircle(palette.ink2, OuraLabStone.RecoverRadius.toPx() * 1.1f, Offset(c.x + OuraLabSpace.Xs.toPx() / 2f, c.y))
                        }
                        3 -> drawHatch(Offset(c.x - OuraLabSpace.M.toPx() / 2f, c.y - OuraLabSpace.M.toPx() / 2f), Size(OuraLabSpace.M.toPx(), OuraLabSpace.M.toPx()), palette.earlyHatch)
                        else -> drawLine(
                            palette.noReading,
                            Offset(c.x - OuraLabSpace.S.toPx() * 0.75f, c.y),
                            Offset(c.x + OuraLabSpace.S.toPx() * 0.75f, c.y),
                            OuraLabStroke.DataPrimary.toPx(),
                            StrokeCap.Round,
                        )
                    }
                }
                BasicText(text, style = type.micro.copy(color = palette.ink2))
            }
        }
    }
}

/** The lag stone map: one row per pair, three columns for 0, 1 and 2 days later, then its legend. */
@Composable
fun LagStoneMap(rows: List<LagRow>, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
            Box(Modifier.weight(LABEL_WEIGHT))
            listOf("same day", "1 day", "2 days").forEach { head ->
                Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
                    BasicText(head, style = type.micro.copy(color = palette.ink3))
                }
            }
        }
        rows.forEach { row ->
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                BasicText(row.label, style = type.caption.copy(color = palette.ink), modifier = Modifier.weight(LABEL_WEIGHT))
                row.stones.forEach { stone ->
                    val words = lagWords(row.label, stone.lag, stone.rho, stone.n, stone.early)
                    Canvas(
                        Modifier
                            .weight(1f)
                            .height(OuraLabChart.LagRow)
                            .clip(RoundedCornerShape(OuraLabRadius.Cell))
                            .background(palette.well)
                            .semantics { contentDescription = words },
                    ) {
                        if (stone.early) drawHatch(Offset.Zero, size, palette.earlyHatch)
                        val rho = stone.rho
                        if (rho == null) {
                            drawLine(palette.noReading, Offset(size.width / 2f - OuraLabSpace.S.toPx(), center.y), Offset(size.width / 2f + OuraLabSpace.S.toPx(), center.y), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
                        } else {
                            drawLagStone(rho, stone.n < 5, palette)
                        }
                    }
                }
            }
        }
        LagLegend(Modifier.padding(top = OuraLabSpace.Xs))
    }
}

private const val LABEL_WEIGHT = 1.6f

private fun lagWords(label: String, lag: Int, rho: Float?, n: Int, early: Boolean): String {
    val timing = if (lag == 0) "same day" else "$lag ${if (lag == 1) "day" else "days"} later"
    val reading = when {
        rho == null -> "no reading"
        rho >= 0f -> "together ${StoryFormat.signed(rho, 2)}"
        else -> "opposite ${StoryFormat.signed(rho, 2)}"
    }
    return "$label, $timing, $reading, n $n" + if (early) ", early signal" else ""
}

/** Moss for a positive rho and clay for a negative one, the same pair Recovery and Balance use. */
internal fun lagStoneColor(rho: Float, palette: OuraLabPalette): Color = if (rho >= 0f) palette.moss else palette.clay

/** A round moss stone for a positive rho and a flat clay oval for a negative one, area by |rho|. */
private fun DrawScope.drawLagStone(rho: Float, hollow: Boolean, palette: OuraLabPalette) {
    val maxRadius = size.height * 0.36f
    val radius = maxRadius * sqrt(abs(rho).coerceIn(0.08f, 1f))
    val rx = if (rho >= 0f) radius else radius * 1.5f
    val ry = if (rho >= 0f) radius else radius / 1.5f
    val color = lagStoneColor(rho, palette)
    val topLeft = Offset(center.x - rx, center.y - ry)
    if (hollow) {
        drawOval(palette.well, topLeft, Size(rx * 2, ry * 2))
        drawOval(color, topLeft, Size(rx * 2, ry * 2), style = Stroke(OuraLabStroke.DataPrimary.toPx()))
    } else {
        drawOval(palette.tile, topLeft - Offset(OuraLabStroke.PointHalo.toPx(), OuraLabStroke.PointHalo.toPx()), Size(rx * 2 + 2 * OuraLabStroke.PointHalo.toPx(), ry * 2 + 2 * OuraLabStroke.PointHalo.toPx()))
        drawOval(color, topLeft, Size(rx * 2, ry * 2))
    }
}

/** One proportional bar of recover, hold and push nights, with a count on each segment. */
@Composable
fun ZoneBar(share: ZoneShare, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val total = share.total
    val description = "Nights by zone: ${share.recover} recover, ${share.hold} hold, ${share.push} push, of $total."
    val measurer = rememberTextMeasurer()
    val density = LocalDensity.current
    val countStyle = type.micro.copy(color = palette.ctaOnMoss)
    val barHeight = remember(countStyle, density) {
        zoneBarHeight(OuraLabChart.ZoneBar + OuraLabSpace.Xs, with(density) { measurer.label("00", countStyle).size.height.toDp() })
    }
    Column(modifier.fillMaxWidth().testTag("zone-bar").semantics(mergeDescendants = true) { contentDescription = description }, verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        if (total == 0) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(barHeight)
                    .clip(RoundedCornerShape(OuraLabRadius.Full))
                    .background(palette.sand),
            )
        } else {
            Row(Modifier.fillMaxWidth().height(barHeight), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs)) {
                Zone.entries.forEach { zone ->
                    val count = share.count(zone)
                    if (count > 0) {
                        Box(
                            Modifier
                                .weight(count.toFloat())
                                .fillMaxSize()
                                .clip(RoundedCornerShape(OuraLabRadius.Full))
                                .background(zoneColor(zone, palette)),
                            contentAlignment = Alignment.Center,
                        ) {
                            BasicText(count.toString(), style = countStyle, softWrap = false, maxLines = 1)
                        }
                    }
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.L), verticalAlignment = Alignment.CenterVertically) {
            Zone.entries.forEach { zone ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    StoneKey(zone)
                    BasicText(zone.word, style = type.caption.copy(color = palette.ink2))
                }
            }
        }
    }
}

fun zoneColor(zone: Zone, palette: OuraLabPalette): Color = when (zone) {
    Zone.Recover -> palette.recover
    Zone.Hold -> palette.hold
    Zone.Push -> palette.push
}

/** A stone in a legend. */
@Composable
fun StoneKey(zone: Zone, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    Canvas(modifier.size(OuraLabSpace.S2xl).clearAndSetSemantics { }) { drawStone(zone, center, palette, 1.1f) }
}

/** The legend of the calendar: three stones and the no reading mark. */
@Composable
fun NightsLegend(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.M), verticalAlignment = Alignment.CenterVertically) {
        Zone.entries.forEach { zone ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                StoneKey(zone)
                BasicText(zone.word, style = type.caption.copy(color = palette.ink2))
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Canvas(Modifier.size(OuraLabSpace.S2xl).clearAndSetSemantics { }) {
                drawLine(palette.noReading, Offset(center.x - OuraLabSpace.Xs.toPx(), center.y), Offset(center.x + OuraLabSpace.Xs.toPx(), center.y), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
            }
            BasicText("no reading", style = type.caption.copy(color = palette.ink2))
        }
    }
}

/** The seven day strip. Each column is a framed day: letter, date and stone. The chosen day has a well fill and a 1.5 dp ink border. */
@Composable
fun WeekStrip(
    days: List<Pair<LocalDate, Night?>>,
    selected: LocalDate?,
    onSelect: (LocalDate) -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.WeekGap)) {
        days.forEach { (date, night) ->
            Box(Modifier.weight(1f)) { StripDay(date, night, date == selected, { onSelect(date) }) }
        }
    }
}

/**
 * One day of the strip. A day that is not chosen is raised: a tile with a contact shadow and a
 * hairline. The chosen day is pressed in: a well with an inner top shadow and a 1.5 dp ink border.
 * Fill, border color and border width ease with the stone spring.
 */
@Composable
private fun StripDay(date: LocalDate, night: Night?, isSelected: Boolean, onClick: () -> Unit) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shape = RoundedCornerShape(OuraLabRadius.Well)
    val fill by animateColorAsState(if (isSelected) palette.well else palette.tile, stoneSpec(), label = "strip-fill")
    val edge by animateColorAsState(if (isSelected) palette.ink else palette.hairline, stoneSpec(), label = "strip-edge")
    val width by animateDpAsState(if (isSelected) OuraLabStroke.Selected else OuraLabStroke.Hairline, stoneSpec(), label = "strip-width")
    val words = "${StoryFormat.dayWord(date)} ${StoryFormat.monthDay(date)}, ${night?.zone?.word ?: "no reading"}"
    Column(
        Modifier
            .fillMaxWidth()
            .then(if (isSelected) Modifier else Modifier.cardShadow(OuraLabRadius.Well, ambient = false))
            .clip(shape)
            .background(fill)
            .then(if (isSelected) Modifier.wellInnerShadow() else Modifier)
            .border(width, edge, shape)
            .androidClickable(words, isSelected, onClick = onClick)
            .padding(vertical = OuraLabSpace.S),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        BasicText(StoryFormat.dayLetter(date), style = type.micro.copy(color = palette.ink3))
        BasicText(StoryFormat.twoDigits(date.dayOfMonth), style = type.caption.copy(color = palette.ink))
        StoneMark(night?.zone)
    }
}

/** The 28 night calendar: four rows of seven. A cell is a well with a stone, a date and no text for color. */
@Composable
fun NightCalendar(
    cells: List<Pair<LocalDate, Night?>>,
    selected: LocalDate?,
    onSelect: (LocalDate) -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.WeekGap)) {
        cells.chunked(7).forEach { week ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.WeekGap)) {
                week.forEach { (date, night) ->
                    val shape = RoundedCornerShape(OuraLabRadius.Cell)
                    val isSelected = date == selected
                    val words = "${StoryFormat.dayWord(date)} ${StoryFormat.monthDay(date)}, ${night?.zone?.word ?: "no reading"}"
                    Column(
                        Modifier
                            .weight(1f)
                            .height(OuraLabSpace.S4xl + OuraLabSpace.Xs)
                            .clip(shape)
                            .background(palette.well)
                            .then(if (isSelected) Modifier.border(OuraLabStroke.Selected, palette.ink, shape) else Modifier)
                            .androidClickable(words, isSelected, onClick = { onSelect(date) }),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center,
                    ) {
                        BasicText(date.dayOfMonth.toString(), style = type.micro.copy(color = palette.ink3))
                        Canvas(Modifier.size(OuraLabSpace.S2xl).clearAndSetSemantics { }) {
                            val zone = night?.zone
                            if (zone != null) {
                                drawStone(zone, center, palette, 1.3f)
                            } else {
                                drawLine(palette.noReading, Offset(center.x - OuraLabSpace.Xs.toPx(), center.y), Offset(center.x + OuraLabSpace.Xs.toPx(), center.y), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
                            }
                        }
                    }
                }
            }
        }
    }
}

/** The lane above and below the bars of the balance strip, where the chosen night writes its value. */
private val BalanceLabelLane = OuraLabChart.BalanceLabelLane

/**
 * A 7 bar balance strip for the night summary. The last day is the chosen one: its weekday is bold in
 * ink and its bar writes its value in whole minutes. A line under the bars gives the scale.
 */
@Composable
fun BalanceWeekStrip(week: List<Pair<LocalDate, Float?>>, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val extent = balanceExtent(week.map { it.second })
    val chosen = week.lastOrNull()?.first
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.WeekGap)) {
            week.forEach { (date, value) ->
                val isChosen = date == chosen
                val words = "${StoryFormat.monthDay(date)}, balance ${value?.let { StoryFormat.minutes(it) } ?: "no reading"}"
                Column(Modifier.weight(1f).semantics(mergeDescendants = true) { contentDescription = words }, horizontalAlignment = Alignment.CenterHorizontally) {
                    Canvas(Modifier.fillMaxWidth().height(OuraLabChart.MiniHeight + BalanceLabelLane * 2).clearAndSetSemantics { }) {
                        val lane = BalanceLabelLane.toPx()
                        val half = (size.height - lane * 2f) / 2f
                        val mid = lane + half
                        val w = size.width * 0.5f
                        if (value == null) {
                            drawLine(palette.noReading, Offset(center.x - w / 2f, mid), Offset(center.x + w / 2f, mid), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
                        } else {
                            val h = abs(value) / extent * half
                            val top = if (value >= 0f) mid - h else mid
                            drawRoundRect(
                                if (value >= 0f) palette.recover else palette.push,
                                Offset(center.x - w / 2f, top),
                                Size(w, max(h, 1f)),
                                CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
                            )
                            if (isChosen) {
                                val label = measurer.label(StoryFormat.balanceBarLabel(value), type.micro.copy(color = palette.ink, fontWeight = FontWeight.Bold))
                                val y = if (value >= 0f) top - label.size.height - OuraLabSpace.S2xs.toPx() else top + max(h, 1f) + OuraLabSpace.S2xs.toPx()
                                drawText(label, topLeft = Offset((center.x - label.size.width / 2f).coerceIn(0f, max(0f, size.width - label.size.width)), y))
                            }
                        }
                        drawLine(palette.ink3, Offset(0f, mid), Offset(size.width, mid), OuraLabStroke.Hairline.toPx())
                    }
                    BasicText(
                        StoryFormat.dayShort(date),
                        style = type.micro.copy(color = if (isChosen) palette.ink else palette.ink3, fontWeight = if (isChosen) FontWeight.Bold else FontWeight.Normal),
                    )
                }
            }
        }
        BasicText(StoryFormat.balanceScale(extent), style = type.micro.copy(color = palette.ink3), modifier = Modifier.testTag("balance-scale"))
    }
}

private fun Modifier.androidClickable(description: String, selected: Boolean, onClick: () -> Unit): Modifier =
    this
        .clickable(role = Role.Button, onClick = onClick)
        .semantics(mergeDescendants = true) {
            contentDescription = description
            this.selected = selected
        }
