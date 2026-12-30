package lab.oura.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import lab.oura.app.story.SleepNight
import lab.oura.app.story.SleepStage
import lab.oura.app.story.StageMinutes
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.durationWords
import lab.oura.app.story.sleepAxisHours
import lab.oura.app.story.stageRuns
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The key under a hypnogram well. Stage is carried by height and by color, so color is never alone. */
const val HypnogramLegend = "Height and color: awake, REM, light, deep ${StoryFormat.MIDDOT} 5 minute steps"

/** The key under the duration trend. */
const val SleepLegend = "Dots: nights ${StoryFormat.MIDDOT} Line: time asleep"

/** Stage colors come from the existing palette roles, so no new token is needed. */
fun stageColor(stage: SleepStage, palette: OuraLabPalette): Color = when (stage) {
    SleepStage.Deep -> palette.indigo
    SleepStage.Light -> palette.stone
    SleepStage.Rem -> palette.moss
    SleepStage.Awake -> palette.ochre
}

/** The order of stages in a bar, and the order of the legend. */
private val BarOrder = listOf(SleepStage.Deep, SleepStage.Light, SleepStage.Rem, SleepStage.Awake)

/** The rows of a hypnogram from the top: awake, REM, light, deep. */
private val HypnogramRows = listOf(SleepStage.Awake, SleepStage.Rem, SleepStage.Light, SleepStage.Deep)

/** What a screen reader hears for a stage split. */
fun stageWords(stages: StageMinutes?): String =
    if (stages == null) {
        "Stages, no reading"
    } else {
        "Stages: " + BarOrder.joinToString(", ") { "${it.word} ${durationWords(stages.of(it))}" } + "."
    }

/** One proportional bar of deep, light, REM and awake minutes. With no stage figures it is an empty sand bar. */
@Composable
fun StageBar(stages: StageMinutes?, modifier: Modifier = Modifier, height: Dp = OuraLabChart.ZoneBar) {
    val palette = LocalOuraPalette.current
    val total = stages?.total ?: 0f
    Box(
        modifier
            .fillMaxWidth()
            .height(height)
            .semantics { contentDescription = stageWords(stages) }
            .testTag("stage-bar"),
    ) {
        if (stages == null || total <= 0f) {
            Box(Modifier.fillMaxSize().clip(RoundedCornerShape(OuraLabRadius.Full)).background(palette.sand))
        } else {
            Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs)) {
                BarOrder.forEach { stage ->
                    val minutes = stages.of(stage)
                    if (minutes > 0f) {
                        Box(
                            Modifier
                                .weight(minutes)
                                .fillMaxSize()
                                .clip(RoundedCornerShape(OuraLabRadius.Full))
                                .background(stageColor(stage, palette)),
                        )
                    }
                }
            }
        }
    }
}

/** The four stages with their time in hours and minutes, in the colors of the bar. */
@Composable
fun StageLegend(stages: StageMinutes?, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(modifier.fillMaxWidth().testTag("stage-legend"), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        BarOrder.forEach { stage ->
            Column(Modifier.weight(1f).clearAndSetSemantics { }, verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                    Box(Modifier.size(OuraLabSpace.S).clip(RoundedCornerShape(OuraLabRadius.Full)).background(stageColor(stage, palette)))
                    BasicText(stage.word, style = type.caption.copy(color = palette.ink2), maxLines = 1)
                }
                BasicText(
                    stages?.let { durationWords(it.of(stage)) } ?: "no reading",
                    style = type.bodyStrong.copy(color = palette.ink),
                    maxLines = 1,
                )
            }
        }
    }
}

/** The text of a hypnogram step for the glass callout: the clock and the stage. */
fun stepCallout(night: SleepNight, step: Int, stepMin: Int): String? {
    val stage = night.stageAt(step) ?: return null
    val clock = night.clockAt(step, stepMin)?.let(StoryFormat::clock)
    return if (clock == null) stage.word else "$clock ${StoryFormat.MIDDOT} ${stage.word}"
}

private fun hypnogramDescription(night: SleepNight): String {
    val total = night.totalMin?.let { durationWords(it) } ?: "no reading"
    val start = night.bedStart?.toLocalTime()?.let(StoryFormat::clock)
    val end = night.bedEnd?.toLocalTime()?.let(StoryFormat::clock)
    val span = if (start != null && end != null) " Bed $start to $end." else ""
    return "Hypnogram. Time asleep $total.$span"
}

/**
 * One night in 5 minute steps. Each run of a stage is a bar on that stage's row: awake on top, then
 * REM, light and deep. The row words sit in the right margin and the clock sits under the plot. A tap
 * or drag reads one step, and [selected] marks it. With no hypnogram nothing is drawn.
 */
@Composable
fun Hypnogram(
    night: SleepNight,
    stepMin: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val phases = night.phases.orEmpty()
    val runs = remember(phases) { stageRuns(phases) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null || phases.isEmpty()) Modifier else Modifier.scrub(phases.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = hypnogramDescription(night) }
            .testTag("hypnogram"),
    ) {
        if (phases.isEmpty()) return@Canvas
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val rowHeight = plot.height / HypnogramRows.size
        val barHeight = rowHeight * 0.58f
        val step = plot.width / phases.size
        fun rowCenter(stage: SleepStage): Float = plot.top + rowHeight * (HypnogramRows.indexOf(stage) + 0.5f)
        HypnogramRows.forEach { stage ->
            val y = rowCenter(stage)
            drawLine(palette.hairline, Offset(plot.left, y), Offset(plot.right, y), OuraLabStroke.Hairline.toPx())
        }
        drawAxisTicks(measurer, micro, plot, HypnogramRows.map { it.word to rowCenter(it) })
        runs.zipWithNext().forEach { (from, to) ->
            val x = plot.left + step * to.start
            drawLine(palette.stone.copy(alpha = 0.5f), Offset(x, rowCenter(from.stage)), Offset(x, rowCenter(to.stage)), OuraLabStroke.Hairline.toPx())
        }
        runs.forEach { run ->
            val left = plot.left + step * run.start
            drawRoundRect(
                stageColor(run.stage, palette),
                Offset(left, rowCenter(run.stage) - barHeight / 2f),
                Size(maxOf(step * run.length, 1f), barHeight),
                CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
            )
        }
        selected?.takeIf { it in phases.indices }?.let { index ->
            val x = plot.left + step * (index + 0.5f)
            drawLine(palette.ink3, Offset(x, plot.top), Offset(x, plot.bottom), OuraLabStroke.Hairline.toPx())
            drawCircle(palette.ink, OuraLabChart.TodayRadius.toPx(), Offset(x, rowCenter(phases[index])), style = Stroke(OuraLabStroke.DataSecondary.toPx()))
        }
        val first = night.clockAt(0, stepMin)
        val last = night.clockAt(phases.size, stepMin)
        val y = plot.bottom + OuraLabSpace.S.toPx()
        if (first != null && last != null) {
            val middle = night.clockAt(phases.size / 2, stepMin)
            drawAxisLabel(measurer, StoryFormat.clock(first), micro, plot.left, y, 0f, plot)
            if (middle != null && phases.size >= 12) drawAxisLabel(measurer, StoryFormat.clock(middle), micro, plot.left + plot.width / 2f, y, 0.5f, plot)
            drawAxisLabel(measurer, StoryFormat.clock(last), micro, plot.right, y, 1f, plot)
        }
    }
}

/** The value in hours that the duration axis labels carry. */
private fun hourLabel(hours: Int): String = "${hours}h"

private fun durationDescription(nights: List<SleepNight>, n: Int): String {
    val last = nights.lastOrNull { it.hasReading }
    return if (last?.totalMin == null) {
        "Sleep duration chart, no readings"
    } else {
        "Sleep duration chart. Last night ${durationWords(last.totalMin)}. n $n."
    }
}

/**
 * Time asleep over the nights in [window]: dots for the nights, a line through them that stops at a
 * missing night, and a moss wash under it. Whole-hour ticks sit in the right margin. A tap or drag
 * reads one night.
 */
@Composable
fun SleepDurationChart(
    nights: List<SleepNight>,
    n: Int,
    early: Boolean,
    window: Int,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val shown = remember(nights, window) { nights.takeLast(window) }
    val values = remember(shown) { shown.map { it.totalMin } }
    val ticks = remember(values) { sleepAxisHours(values) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S2xl, micro, measurer)
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(shown.size, OuraLabSpace.M, onScrub, AxisLabelMargin)
    Spacer(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = durationDescription(shown, n) }
            .drawWithCache {
                val plot = plotIn(size, OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
                val low = ticks.first() * 60f
                val high = ticks.last() * 60f
                val count = shown.size
                fun yOf(minutes: Float): Float = plot.y(minutes, low, high)
                val segments = ArrayList<List<Offset>>()
                var current = ArrayList<Offset>()
                values.forEachIndexed { i, value ->
                    if (value == null) {
                        if (current.isNotEmpty()) segments += current
                        current = ArrayList()
                    } else {
                        current += Offset(plot.x(i, count), yOf(value))
                    }
                }
                if (current.isNotEmpty()) segments += current
                val line = Path()
                val wash = Path()
                segments.filter { it.size >= 2 }.forEach { points ->
                    points.forEachIndexed { k, at -> if (k == 0) line.moveTo(at.x, at.y) else line.lineTo(at.x, at.y) }
                    wash.moveTo(points.first().x, plot.bottom)
                    points.forEach { wash.lineTo(it.x, it.y) }
                    wash.lineTo(points.last().x, plot.bottom)
                    wash.close()
                }
                val washTop = segments.flatten().minOfOrNull { it.y } ?: plot.top
                val washBrush = Brush.verticalGradient(listOf(palette.mossWash, Color.Transparent), startY = washTop, endY = plot.bottom)
                onDrawBehind {
                    ticks.forEach { hour ->
                        val y = yOf(hour * 60f)
                        drawLine(palette.hairline, Offset(plot.left, y), Offset(plot.right, y), OuraLabStroke.Hairline.toPx())
                    }
                    drawAxisTicks(measurer, micro, plot, ticks.map { hourLabel(it) to yOf(it * 60f) })
                    if (early) drawHatch(Offset(plot.left, plot.top), Size(plot.width, plot.height), palette.earlyHatch)
                    drawPath(wash, washBrush)
                    values.forEachIndexed { i, value ->
                        if (value != null) drawCircle(palette.rawPoint, OuraLabChart.RawPointRadius.toPx(), Offset(plot.x(i, count), yOf(value)))
                    }
                    drawPath(line, palette.moss, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                    val lastIndex = values.indexOfLast { it != null }
                    if (lastIndex >= 0) {
                        val center = Offset(plot.x(lastIndex, count), yOf(values[lastIndex] ?: 0f))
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
