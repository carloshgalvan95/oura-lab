package lab.oura.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import kotlin.math.max
import kotlin.math.min
import lab.oura.app.story.ActivityDay
import lab.oura.app.story.ActivityFormat
import lab.oura.app.story.ActivityStory
import lab.oura.app.story.DayCurve
import lab.oura.app.story.Intensity
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.WeekdayMean
import lab.oura.app.story.classWord
import lab.oura.app.story.durationWords
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The color of an intensity band. The roles already exist in the palette, so no token is added. */
fun intensityColor(band: Intensity, palette: OuraLabPalette): Color = when (band) {
    Intensity.Low -> palette.stone
    Intensity.Medium -> palette.moss
    Intensity.High -> palette.ochre
}

/** The color of stress minutes and recovery minutes. They match the Balance chart: clay for stress, green for recovery. */
fun stressColor(palette: OuraLabPalette): Color = palette.clay

fun recoveryColor(palette: OuraLabPalette): Color = palette.moss

private fun restWords(story: ActivityStory): String = if (story.hasRest) " ${StoryFormat.MIDDOT} Shaded: rest mode" else ""

fun stepsLegend(story: ActivityStory): String =
    "Bars: steps per day ${StoryFormat.MIDDOT} Pale: day in progress" + restWords(story)

fun intensityLegend(story: ActivityStory): String =
    "Low ${StoryFormat.MIDDOT} Medium ${StoryFormat.MIDDOT} High" + restWords(story)

fun stressLegend(story: ActivityStory): String {
    val partial = if (story.days.lastOrNull()?.partial == true) " ${StoryFormat.MIDDOT} Today (in progress)" else ""
    return "Up: recovery minutes ${StoryFormat.MIDDOT} Down: stress minutes$partial" + restWords(story)
}

const val WeekdayLegend = "Mean by weekday ${StoryFormat.MIDDOT} n under each day"

const val DayCurveLegend = "Height and color: activity class in 5 minute steps ${StoryFormat.MIDDOT} not worn is blank"

private fun DrawScope.drawRestShade(
    plot: Plot,
    shown: List<ActivityDay>,
    story: ActivityStory,
    color: Color,
    slots: Boolean,
) {
    val count = shown.size
    if (count == 0 || !story.hasRest) return
    val slot = if (slots || count == 1) plot.width / count else plot.width / (count - 1)
    shown.forEachIndexed { i, day ->
        if (!story.inRest(day.date)) return@forEachIndexed
        val center = if (slots) plot.left + slot * (i + 0.5f) else plot.x(i, count)
        val left = max(center - slot / 2f, plot.left)
        val right = min(center + slot / 2f, plot.right)
        if (right > left) drawRect(color, Offset(left, plot.top), Size(right - left, plot.height))
    }
}

private fun DrawScope.drawSelectedBar(plot: Plot, index: Int, count: Int, top: Float, color: Color) {
    val slot = plot.width / count.coerceAtLeast(1)
    val barWidth = max(slot * 0.62f, 1f)
    val cx = plot.left + slot * (index + 0.5f)
    drawRoundRect(
        color,
        Offset(cx - barWidth / 2f, top),
        Size(barWidth, max(plot.bottom - top, 1f)),
        CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
        style = Stroke(OuraLabStroke.DataSecondary.toPx()),
    )
}

private fun stepsDescription(shown: List<ActivityDay>, n: Int): String {
    val last = shown.lastOrNull { it.steps != null && !it.partial } ?: return "Steps chart, no readings"
    val steps = last.steps ?: return "Steps chart, no readings"
    return "Steps chart. ${StoryFormat.dayAndDate(last.date)} ${ActivityFormat.stepsWithUnit(steps)}. n $n."
}

/**
 * Steps as one column per calendar day. The day in progress is drawn pale, a day with no reading is a
 * short dash on the baseline, and rest mode days are shaded behind the columns. A tap or drag reads one day.
 */
@Composable
fun StepsChart(
    story: ActivityStory,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(story, window) { story.days.takeLast(window) }
    val values = remember(shown) { shown.map { it.steps?.toFloat() } }
    val top = remember(values) { ActivityFormat.stepAxisTop(values.filterNotNull().maxOrNull() ?: 0f) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = stepsDescription(shown, story.n) }
            .testTag("steps-chart"),
    ) {
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val ticks = listOf(0f, top / 2f, top)
        ticks.forEach { tick ->
            drawLine(palette.hairline, Offset(plot.left, plot.y(tick, 0f, top)), Offset(plot.right, plot.y(tick, 0f, top)), OuraLabStroke.Hairline.toPx())
        }
        drawRestShade(plot, shown, story, palette.indigo.copy(alpha = RestShadeAlpha), slots = true)
        drawAxisTicks(measurer, micro, plot, ticks.map { ActivityFormat.stepTick(it) to plot.y(it, 0f, top) })
        val slot = plot.width / shown.size.coerceAtLeast(1)
        val barWidth = max(slot * 0.62f, 1f)
        shown.forEachIndexed { i, day ->
            val cx = plot.left + slot * (i + 0.5f)
            val steps = day.steps?.toFloat()
            if (steps == null) {
                drawLine(palette.noReading, Offset(cx - barWidth / 3f, plot.bottom), Offset(cx + barWidth / 3f, plot.bottom), OuraLabStroke.DataPrimary.toPx())
                return@forEachIndexed
            }
            val y = plot.y(steps, 0f, top)
            val color = if (day.partial) palette.moss.copy(alpha = PartialAlpha) else palette.moss
            drawRoundRect(color, Offset(cx - barWidth / 2f, y), Size(barWidth, max(plot.bottom - y, 1f)), CornerRadius(OuraLabRadius.Xs.toPx() / 2f))
        }
        selected?.takeIf { it in shown.indices }?.let { index ->
            val steps = values[index]
            drawSelectedBar(plot, index, shown.size, steps?.let { plot.y(it, 0f, top) } ?: plot.bottom, palette.ink)
        }
        drawDateAxis(measurer, shown.map { it.date }, micro, plot, "Latest")
    }
}

private const val RestShadeAlpha = 0.12f
private const val PartialAlpha = 0.38f

private fun intensityDescription(shown: List<ActivityDay>, n: Int): String {
    val last = shown.lastOrNull { it.activeMin != null && !it.partial } ?: return "Activity minutes chart, no readings"
    val minutes = last.activeMin ?: return "Activity minutes chart, no readings"
    return "Activity minutes chart. ${StoryFormat.dayAndDate(last.date)} ${durationWords(minutes)} active. n $n."
}

/** The three intensity bands as one stacked column per day: low at the base, then medium, then high. */
@Composable
fun IntensityChart(
    story: ActivityStory,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(story, window) { story.days.takeLast(window) }
    val totals = remember(shown) { shown.map { day -> Intensity.entries.mapNotNull(day::minutes).sum().takeIf { day.hasIntensity } } }
    val top = remember(totals) { ActivityFormat.minuteAxisTop(totals.filterNotNull().maxOrNull() ?: 0f) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = intensityDescription(shown, story.n) }
            .testTag("intensity-chart"),
    ) {
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val ticks = listOf(0f, top / 2f, top)
        ticks.forEach { tick ->
            drawLine(palette.hairline, Offset(plot.left, plot.y(tick, 0f, top)), Offset(plot.right, plot.y(tick, 0f, top)), OuraLabStroke.Hairline.toPx())
        }
        drawRestShade(plot, shown, story, palette.indigo.copy(alpha = RestShadeAlpha), slots = true)
        drawAxisTicks(measurer, micro, plot, ticks.map { ActivityFormat.minuteTick(it) to plot.y(it, 0f, top) })
        val slot = plot.width / shown.size.coerceAtLeast(1)
        val barWidth = max(slot * 0.62f, 1f)
        shown.forEachIndexed { i, day ->
            val cx = plot.left + slot * (i + 0.5f)
            if (!day.hasIntensity) {
                drawLine(palette.noReading, Offset(cx - barWidth / 3f, plot.bottom), Offset(cx + barWidth / 3f, plot.bottom), OuraLabStroke.DataPrimary.toPx())
                return@forEachIndexed
            }
            var floor = 0f
            Intensity.entries.forEach { band ->
                val minutes = day.minutes(band) ?: return@forEach
                if (minutes <= 0f) return@forEach
                val from = plot.y(floor, 0f, top)
                val to = plot.y(floor + minutes, 0f, top)
                val color = intensityColor(band, palette).let { if (day.partial) it.copy(alpha = PartialAlpha) else it }
                drawRect(color, Offset(cx - barWidth / 2f, to), Size(barWidth, max(from - to, 1f)))
                floor += minutes
            }
        }
        selected?.takeIf { it in shown.indices }?.let { index ->
            val total = totals[index]
            drawSelectedBar(plot, index, shown.size, total?.let { plot.y(it, 0f, top) } ?: plot.bottom, palette.ink)
        }
        drawDateAxis(measurer, shown.map { it.date }, micro, plot, "Latest")
    }
}

private fun stressDescription(shown: List<ActivityDay>, n: Int): String {
    val last = shown.lastOrNull { it.stressMin != null } ?: return "Stress chart, no readings"
    val stress = last.stressMin ?: return "Stress chart, no readings"
    val recovery = last.recoveryMin?.let { ", recovery ${durationWords(it)}" }.orEmpty()
    return "Stress chart. ${StoryFormat.dayAndDate(last.date)} stress ${durationWords(stress)}$recovery. n $n."
}

/**
 * Stress minutes and recovery minutes of each day as diverging bars from a center line at 0.
 * Recovery rises in moss and stress falls in clay. A missing day is a stone dash. Rest mode days
 * are shaded. A day still in progress is drawn at 35 percent opacity. There is no intraday series.
 */
@Composable
fun StressChart(
    story: ActivityStory,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(story, window) { story.days.takeLast(window) }
    val stress = remember(shown) { shown.map { it.stressMin } }
    val recovery = remember(shown) { shown.map { it.recoveryMin } }
    val top = remember(stress, recovery) { ActivityFormat.minuteAxisTop((stress + recovery).filterNotNull().maxOrNull() ?: 0f) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = stressDescription(shown, story.stressN) }
            .testTag("stress-chart"),
    ) {
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val count = shown.size
        val ticks = listOf(top, 0f, -top)
        ticks.forEach { tick ->
            drawLine(palette.hairline, Offset(plot.left, plot.y(tick, -top, top)), Offset(plot.right, plot.y(tick, -top, top)), OuraLabStroke.Hairline.toPx())
        }
        drawRestShade(plot, shown, story, palette.indigo.copy(alpha = RestShadeAlpha), slots = true)
        drawAxisTicks(measurer, micro, plot, ticks.map { ActivityFormat.minuteTick(kotlin.math.abs(it)) to plot.y(it, -top, top) })
        val zero = plot.y(0f, -top, top)
        drawLine(palette.stone, Offset(plot.left, zero), Offset(plot.right, zero), OuraLabStroke.DataSecondary.toPx())
        val slot = plot.width / count.coerceAtLeast(1)
        val barWidth = max(slot * 0.28f, 1f)
        shown.forEachIndexed { i, day ->
            val cx = plot.left + slot * (i + 0.5f)
            val fade = if (day.partial) 0.35f else 1f
            val rec = day.recoveryMin
            val st = day.stressMin
            if (rec == null && st == null) {
                drawLine(palette.noReading, Offset(cx - barWidth, zero), Offset(cx + barWidth, zero), OuraLabStroke.DataPrimary.toPx())
            } else {
                rec?.let { value ->
                    val y = plot.y(value, -top, top)
                    drawRoundRect(
                        recoveryColor(palette).copy(alpha = fade),
                        Offset(cx - barWidth - 1f, y),
                        Size(barWidth, max(zero - y, 1f)),
                        CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
                    )
                }
                st?.let { value ->
                    val y = plot.y(-value, -top, top)
                    drawRoundRect(
                        stressColor(palette).copy(alpha = fade),
                        Offset(cx + 1f, zero),
                        Size(barWidth, max(y - zero, 1f)),
                        CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
                    )
                }
            }
        }
        selected?.takeIf { it in shown.indices }?.let { index ->
            drawSelection(plot, index, count, stress[index]?.let { plot.y(-it, -top, top) }, palette)
        }
        drawDateAxis(measurer, shown.map { it.date }, micro, plot, "Latest")
    }
}

/**
 * The mean of each weekday, Monday first, as seven columns with the mean above and the n under each
 * weekday. A weekday with no day has no column and reads `none`.
 */
@Composable
fun WeekdayBars(
    means: List<WeekdayMean>,
    color: Color,
    format: (Float) -> String,
    description: String,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val micro = type.micro.copy(color = palette.ink3)
    val ink = type.micro.copy(color = palette.ink2)
    val top = remember(means) { means.mapNotNull { it.mean }.maxOrNull() ?: 0f }
    Canvas(
        modifier
            .fillMaxWidth()
            .semantics { contentDescription = description }
            .testTag("weekday-bars"),
    ) {
        val lane = measurer.label("Mon", micro).size.height.toFloat()
        val gap = OuraLabSpace.S.toPx()
        val frame = Plot(OuraLabSpace.M.toPx(), 0f, size.width - OuraLabSpace.M.toPx() * 2f, size.height)
        val plotTop = lane + gap
        val plotBottom = size.height - lane * 2f - gap * 2f
        val slot = frame.width / means.size.coerceAtLeast(1)
        val barWidth = max(slot * 0.5f, 1f)
        drawLine(palette.hairline, Offset(frame.left, plotBottom), Offset(frame.right, plotBottom), OuraLabStroke.Hairline.toPx())
        means.forEachIndexed { i, entry ->
            val cx = frame.left + slot * (i + 0.5f)
            val mean = entry.mean
            if (mean == null || top <= 0f) {
                drawAxisLabel(measurer, "none", ink, cx, plotBottom - lane - gap / 2f, 0.5f, frame)
            } else {
                val height = (mean / top) * (plotBottom - plotTop)
                val y = plotBottom - height
                drawRoundRect(color, Offset(cx - barWidth / 2f, y), Size(barWidth, max(height, 1f)), CornerRadius(OuraLabRadius.Xs.toPx() / 2f))
                drawAxisLabel(measurer, format(mean), ink, cx, max(y - lane - gap / 4f, 0f), 0.5f, frame)
            }
            drawAxisLabel(measurer, entry.weekday.getDisplayName(java.time.format.TextStyle.SHORT, java.util.Locale.US), micro, cx, plotBottom + gap, 0.5f, frame)
            drawAxisLabel(measurer, "n ${entry.n}", micro, cx, plotBottom + gap + lane, 0.5f, frame)
        }
    }
}

/** The color of one 5 minute activity class. Not worn has none. */
fun classColor(value: Int, palette: OuraLabPalette): Color? = when (value) {
    1 -> palette.sand
    2 -> palette.stone.copy(alpha = 0.45f)
    3 -> intensityColor(Intensity.Low, palette)
    4 -> intensityColor(Intensity.Medium, palette)
    5 -> intensityColor(Intensity.High, palette)
    else -> null
}

/** The text of a step of the day curve for the glass callout: the clock and the class. */
fun curveCallout(curve: DayCurve, step: Int): String? {
    val value = curve.classes.getOrNull(step) ?: return null
    return "${StoryFormat.clock(curve.clockAt(step))} ${StoryFormat.MIDDOT} ${classWord(value)}"
}

/** One day in 5 minute steps. The height and the color of a column follow the activity class. */
@Composable
fun DayCurveChart(
    curve: DayCurve,
    description: String,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val count = curve.classes.size
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(count, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = description }
            .testTag("day-curve"),
    ) {
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        drawLine(palette.hairline, Offset(plot.left, plot.bottom), Offset(plot.right, plot.bottom), OuraLabStroke.Hairline.toPx())
        val slot = plot.width / count.coerceAtLeast(1)
        curve.classes.forEachIndexed { i, value ->
            val color = classColor(value, palette) ?: return@forEachIndexed
            val height = value / 5f * plot.height
            drawRect(color, Offset(plot.left + slot * i, plot.bottom - height), Size(max(slot, 1f), height))
        }
        selected?.takeIf { it in 0 until count }?.let { index ->
            val x = plot.left + slot * (index + 0.5f)
            drawLine(palette.ink3, Offset(x, plot.top), Offset(x, plot.bottom), OuraLabStroke.Hairline.toPx())
        }
        val y = plot.bottom + OuraLabSpace.S.toPx()
        listOf(0f, 0.5f, 1f).forEach { fraction ->
            val step = ((count - 1) * fraction).toInt()
            drawAxisLabel(measurer, StoryFormat.clock(curve.clockAt(step)), micro, plot.left + plot.width * fraction, y, fraction, plot)
        }
    }
}

/** One proportional bar of low, medium and high minutes. With no intensity figures it is an empty sand bar. */
@Composable
fun IntensityBar(day: ActivityDay?, modifier: Modifier = Modifier, height: Dp = OuraLabChart.ZoneBar) {
    val palette = LocalOuraPalette.current
    val parts = Intensity.entries.map { it to (day?.minutes(it) ?: 0f) }
    val total = parts.sumOf { it.second.toDouble() }.toFloat()
    val words = if (day == null || total <= 0f) {
        "Intensity, no reading"
    } else {
        "Intensity: " + parts.joinToString(", ") { "${it.first.word} ${durationWords(it.second)}" } + "."
    }
    Box(
        modifier
            .fillMaxWidth()
            .height(height)
            .semantics { contentDescription = words }
            .testTag("intensity-bar"),
    ) {
        if (total <= 0f) {
            Box(Modifier.fillMaxSize().clip(RoundedCornerShape(OuraLabRadius.Full)).background(palette.sand))
        } else {
            Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs)) {
                parts.forEach { (band, minutes) ->
                    if (minutes > 0f) {
                        Box(
                            Modifier
                                .weight(minutes)
                                .fillMaxSize()
                                .clip(RoundedCornerShape(OuraLabRadius.Full))
                                .background(intensityColor(band, palette)),
                        )
                    }
                }
            }
        }
    }
}

/** Stress minutes over recovery minutes as two bars on one scale. A missing figure leaves its bar empty. */
@Composable
fun StressPairBars(stress: Float?, recovery: Float?, modifier: Modifier = Modifier, height: Dp = OuraLabChart.ZoneBar) {
    val palette = LocalOuraPalette.current
    val scale = max(max(stress ?: 0f, recovery ?: 0f), 1f)
    val words = "Stress ${stress?.let(::durationWords) ?: "no reading"}, recovery ${recovery?.let(::durationWords) ?: "no reading"}."
    Canvas(
        modifier
            .fillMaxWidth()
            .height(height)
            .clearAndSetSemantics { contentDescription = words }
            .testTag("stress-pair"),
    ) {
        val bar = (size.height - OuraLabSpace.S2xs.toPx()) / 2f
        val radius = CornerRadius(bar / 2f)
        listOf(stress to stressColor(palette), recovery to recoveryColor(palette)).forEachIndexed { row, (value, color) ->
            val y = row * (bar + OuraLabSpace.S2xs.toPx())
            drawRoundRect(palette.sand, Offset(0f, y), Size(size.width, bar), radius)
            if (value != null && value > 0f) {
                drawRoundRect(color, Offset(0f, y), Size(max(size.width * value / scale, bar), bar), radius)
            }
        }
    }
}
