package lab.oura.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import kotlin.math.max
import lab.oura.app.story.ActivityFormat
import lab.oura.app.story.HeartDay
import lab.oura.app.story.HeartFormat
import lab.oura.app.story.HeartStory
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.axisTicks
import lab.oura.app.story.heartDomain
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

const val HeartRangeLegend = "Stems: min to max ${StoryFormat.MIDDOT} Dots: mean awake"

const val WorkoutsWeekLegend = "Bars: workout minutes ${StoryFormat.MIDDOT} Dash: no workout"

/** The key under the day curve. A missing part is left out of the line. */
fun heartCurveLegend(hasWorkouts: Boolean, hasSessions: Boolean): String? {
    val parts = buildList {
        if (hasWorkouts) add("Shaded: workouts")
        if (hasSessions) add("Hatched: sessions")
    }
    return parts.takeIf { it.isNotEmpty() }?.joinToString(" ${StoryFormat.MIDDOT} ")
}

/** Daily awake range as a min to max stem with the mean marked. Detail mode adds bpm and date axes. */
@Composable
fun HeartRangeChart(
    days: List<HeartDay>,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    detail: Boolean = false,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val present = days.flatMap { day -> listOfNotNull(day.minBpm, day.maxBpm, day.avgAwakeBpm) }
    val domain = remember(present) { heartDomain(present) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = if (detail) axisBottom(OuraLabSpace.S2xl, micro, measurer) else OuraLabSpace.S0
    val rightMargin = if (detail) AxisLabelMargin else OuraLabSpace.S0
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(days.size, OuraLabSpace.M, onScrub, rightMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = "Daily awake heart rate range." }
            .testTag("heart-range-chart"),
    ) {
        if (days.isEmpty()) return@Canvas
        if (!detail) {
            val floor = ((present.minOrNull() ?: 40) - 4).toFloat()
            val ceil = ((present.maxOrNull() ?: 120) + 4).toFloat()
            drawMiniRange(days, selected, floor to ceil, palette)
            return@Canvas
        }
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val (floor, ceil) = domain
        val ticks = axisTicks(floor, ceil, 3)
        ticks.forEach { tick ->
            drawLine(
                palette.hairline,
                Offset(plot.left, plot.y(tick, floor, ceil)),
                Offset(plot.right, plot.y(tick, floor, ceil)),
                OuraLabStroke.Hairline.toPx(),
            )
        }
        drawAxisTicks(measurer, micro, plot, ticks.map { HeartFormat.bpmTick(it) to plot.y(it, floor, ceil) })
        days.forEachIndexed { index, day ->
            val x = plot.x(index, days.size)
            val low = day.minBpm
            val high = day.maxBpm
            if (low == null || high == null) {
                drawLine(
                    palette.noReading,
                    Offset(x - OuraLabSpace.Xs.toPx(), plot.bottom),
                    Offset(x + OuraLabSpace.Xs.toPx(), plot.bottom),
                    OuraLabStroke.DataPrimary.toPx(),
                    StrokeCap.Round,
                )
                return@forEachIndexed
            }
            val color = if (selected == index) palette.ink else palette.clay
            drawLine(
                color,
                Offset(x, plot.y(high.toFloat(), floor, ceil)),
                Offset(x, plot.y(low.toFloat(), floor, ceil)),
                OuraLabStroke.DataPrimary.toPx(),
                StrokeCap.Round,
            )
            day.avgAwakeBpm?.let { avg ->
                drawCircle(palette.moss, OuraLabStroke.DataPrimary.toPx(), Offset(x, plot.y(avg.toFloat(), floor, ceil)))
            }
        }
        selected?.takeIf { it in days.indices }?.let { index ->
            val avg = days[index].avgAwakeBpm
            drawSelection(plot, index, days.size, avg?.let { plot.y(it.toFloat(), floor, ceil) }, palette)
        }
        drawDateAxis(measurer, days.map { it.date }, micro, plot, "Latest")
    }
}

private fun DrawScope.drawMiniRange(
    days: List<HeartDay>,
    selected: Int?,
    domain: Pair<Float, Float>,
    palette: lab.oura.design.OuraLabPalette,
) {
    val (floor, ceil) = domain
    val span = (ceil - floor).coerceAtLeast(1f)
    val slot = size.width / days.size
    days.forEachIndexed { index, day ->
        val low = day.minBpm ?: return@forEachIndexed
        val high = day.maxBpm ?: return@forEachIndexed
        val x = slot * index + slot / 2f
        val yHigh = size.height * (1f - (high - floor) / span)
        val yLow = size.height * (1f - (low - floor) / span)
        val color = if (selected == index) palette.ink else palette.clay
        drawLine(color, Offset(x, yHigh), Offset(x, yLow), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
        day.avgAwakeBpm?.let { avg ->
            val y = size.height * (1f - (avg - floor) / span)
            drawCircle(palette.moss, OuraLabStroke.DataPrimary.toPx(), Offset(x, y))
        }
    }
}

/** Week workout minutes as columns, with a mark on days that have a workout. Detail mode adds axes. */
@Composable
fun WorkoutWeekChart(
    story: HeartStory,
    end: LocalDate,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    detail: Boolean = false,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val days = remember(story, end) {
        (6 downTo 0).map { offset ->
            val date = end.minusDays(offset.toLong())
            date to story.workoutsOn(date).sumOf { it.durationMin.toDouble() }.toFloat()
        }
    }
    val rawTop = days.maxOfOrNull { it.second } ?: 0f
    val top = remember(days, detail) {
        if (detail) ActivityFormat.minuteAxisTop(rawTop) else rawTop.coerceAtLeast(30f)
    }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = if (detail) axisBottom(OuraLabSpace.S2xl, micro, measurer) else OuraLabSpace.S0
    val rightMargin = if (detail) AxisLabelMargin else OuraLabSpace.S0
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(days.size, OuraLabSpace.M, onScrub, rightMargin)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = "Workout minutes over the last 7 days." }
            .testTag("workouts-week-chart"),
    ) {
        if (!detail) {
            val slot = size.width / 7f
            days.forEachIndexed { index, (_, minutes) ->
                val height = size.height * (minutes / top.coerceAtLeast(1f))
                val left = slot * index + slot * 0.2f
                drawRect(
                    if (minutes > 0f) palette.moss else palette.hairline,
                    Offset(left, size.height - height),
                    Size(slot * 0.6f, height.coerceAtLeast(if (minutes > 0f) 2f else 1f)),
                )
            }
            return@Canvas
        }
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val ticks = listOf(0f, top / 2f, top)
        ticks.forEach { tick ->
            drawLine(
                palette.hairline,
                Offset(plot.left, plot.y(tick, 0f, top)),
                Offset(plot.right, plot.y(tick, 0f, top)),
                OuraLabStroke.Hairline.toPx(),
            )
        }
        drawAxisTicks(measurer, micro, plot, ticks.map { ActivityFormat.minuteTick(it) to plot.y(it, 0f, top) })
        val slot = plot.width / days.size.coerceAtLeast(1)
        val barWidth = max(slot * 0.62f, 1f)
        days.forEachIndexed { index, (_, minutes) ->
            val cx = plot.left + slot * (index + 0.5f)
            if (minutes <= 0f) {
                drawLine(
                    palette.noReading,
                    Offset(cx - barWidth / 3f, plot.bottom),
                    Offset(cx + barWidth / 3f, plot.bottom),
                    OuraLabStroke.DataPrimary.toPx(),
                )
                return@forEachIndexed
            }
            val y = plot.y(minutes, 0f, top)
            drawRoundRect(
                palette.moss,
                Offset(cx - barWidth / 2f, y),
                Size(barWidth, max(plot.bottom - y, 1f)),
                CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
            )
        }
        selected?.takeIf { it in days.indices }?.let { index ->
            val minutes = days[index].second
            drawSelectedWeekBar(plot, index, days.size, if (minutes > 0f) plot.y(minutes, 0f, top) else plot.bottom, palette.ink)
        }
        drawDateAxis(measurer, days.map { it.first }, micro, plot, "Latest")
    }
}

private fun DrawScope.drawSelectedWeekBar(plot: Plot, index: Int, count: Int, top: Float, color: androidx.compose.ui.graphics.Color) {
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

/**
 * The 5 minute day curve on a full local day. Unrecorded intervals stay as gaps. Workout segments
 * are shaded and session segments are hatched. The hour axis runs from 00 to 24 so a missing start
 * reads as missing data.
 */
@Composable
fun HeartDayCurve(
    samples: List<Int?>,
    modifier: Modifier = Modifier,
    stepS: Int = 300,
    workoutRanges: List<IntRange> = emptyList(),
    sessionRanges: List<IntRange> = emptyList(),
    highlight: IntRange? = null,
    selected: Int? = null,
    onScrub: ((Int) -> Unit)? = null,
    topLane: Dp = OuraLabSpace.S0,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val present = samples.filterNotNull()
    val domain = remember(present) { heartDomain(present) }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = axisBottom(OuraLabSpace.S3xl, micro, measurer)
    val count = samples.size
    val scrubModifier = if (onScrub == null) Modifier else Modifier.scrub(count, OuraLabSpace.M, onScrub, AxisLabelMargin)
    val stepMin = (stepS / 60).coerceAtLeast(1)
    Canvas(
        modifier
            .fillMaxWidth()
            .then(scrubModifier)
            .semantics { contentDescription = "Heart rate through the day in 5 minute steps." }
            .testTag("heart-day-curve"),
    ) {
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S + topLane, bottom, AxisLabelMargin)
        val (floor, ceil) = domain
        val ticks = axisTicks(floor, ceil, 3)
        ticks.forEach { tick ->
            drawLine(
                palette.hairline,
                Offset(plot.left, plot.y(tick, floor, ceil)),
                Offset(plot.right, plot.y(tick, floor, ceil)),
                OuraLabStroke.Hairline.toPx(),
            )
        }
        drawAxisTicks(measurer, micro, plot, ticks.map { HeartFormat.bpmTick(it) to plot.y(it, floor, ceil) })
        fun xAt(index: Int): Float {
            val minutes = (index * stepMin).coerceIn(0, 24 * 60)
            return plot.left + plot.width * minutes / (24f * 60f)
        }
        fun shade(range: IntRange, hatch: Boolean) {
            val left = xAt(range.first)
            val right = xAt(range.last + 1).coerceAtMost(plot.right)
            val width = (right - left).coerceAtLeast(1f)
            if (hatch) {
                drawHatch(Offset(left, plot.top), Size(width, plot.height), palette.indigo.copy(alpha = 0.45f))
            } else {
                drawRect(palette.moss.copy(alpha = 0.16f), Offset(left, plot.top), Size(width, plot.height))
            }
        }
        workoutRanges.forEach { shade(it, hatch = false) }
        sessionRanges.forEach { shade(it, hatch = true) }
        highlight?.let { range ->
            val left = xAt(range.first)
            val right = xAt(range.last + 1).coerceAtMost(plot.right)
            drawRect(
                palette.ink.copy(alpha = 0.08f),
                Offset(left, plot.top),
                Size((right - left).coerceAtLeast(1f), plot.height),
            )
        }
        val path = Path()
        var drawing = false
        samples.forEachIndexed { index, value ->
            if (value == null) {
                drawing = false
                return@forEachIndexed
            }
            val at = Offset(xAt(index), plot.y(value.toFloat(), floor, ceil))
            if (!drawing) {
                path.moveTo(at.x, at.y)
                drawing = true
            } else {
                path.lineTo(at.x, at.y)
            }
        }
        drawPath(path, palette.clay, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        selected?.takeIf { it in samples.indices }?.let { index ->
            val x = xAt(index)
            drawLine(palette.ink3, Offset(x, plot.top), Offset(x, plot.bottom), OuraLabStroke.Hairline.toPx())
            samples[index]?.let { value ->
                drawCircle(
                    palette.ink,
                    OuraLabChart.TodayRadius.toPx(),
                    Offset(x, plot.y(value.toFloat(), floor, ceil)),
                    style = Stroke(OuraLabStroke.DataSecondary.toPx()),
                )
            }
        }
        val y = plot.bottom + OuraLabSpace.M.toPx()
        listOf(0f to "00", 0.25f to "06", 0.5f to "12", 0.75f to "18", 1f to "24").forEach { (fraction, label) ->
            drawAxisLabel(measurer, label, micro, plot.left + plot.width * fraction, y, fraction, plot)
        }
    }
}

/** Minutes by activity as horizontal bars. Detail mode adds a minute axis. */
@Composable
fun WorkoutTypeBars(
    rows: List<Pair<String, Float>>,
    modifier: Modifier = Modifier,
    detail: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val measurer = rememberTextMeasurer()
    val rawTop = rows.maxOfOrNull { it.second } ?: 0f
    val top = remember(rows, detail) {
        if (detail) ActivityFormat.minuteAxisTop(rawTop) else rawTop.coerceAtLeast(1f)
    }
    val micro = type.micro.copy(color = palette.ink3)
    val bottom = if (detail) axisBottom(OuraLabSpace.S2xl, micro, measurer) else OuraLabSpace.S0
    Canvas(
        modifier
            .fillMaxWidth()
            .then(if (detail) Modifier else Modifier.height(OuraLabChart.MiniHeight))
            .semantics { contentDescription = "Workout minutes by type." }
            .testTag("workouts-type-bars"),
    ) {
        if (rows.isEmpty()) return@Canvas
        if (!detail) {
            val slot = size.height / rows.size
            rows.forEachIndexed { index, (_, minutes) ->
                val width = size.width * (minutes / top.coerceAtLeast(1f))
                drawRect(palette.moss, Offset(0f, slot * index + slot * 0.2f), Size(width, slot * 0.6f))
            }
            return@Canvas
        }
        val plot = plotOf(OuraLabSpace.M, OuraLabSpace.S, bottom, AxisLabelMargin)
        val ticks = listOf(0f, top / 2f, top)
        ticks.forEach { tick ->
            val x = plot.left + plot.width * tick / top.coerceAtLeast(1f)
            drawLine(palette.hairline, Offset(x, plot.top), Offset(x, plot.bottom), OuraLabStroke.Hairline.toPx())
        }
        val slot = plot.height / rows.size
        rows.forEachIndexed { index, (_, minutes) ->
            val width = plot.width * (minutes / top.coerceAtLeast(1f))
            val y = plot.top + slot * index + slot * 0.2f
            drawRoundRect(
                palette.moss,
                Offset(plot.left, y),
                Size(max(width, 1f), slot * 0.6f),
                CornerRadius(OuraLabRadius.Xs.toPx() / 2f),
            )
        }
        val y = plot.bottom + OuraLabSpace.S.toPx()
        ticks.forEach { tick ->
            val fraction = tick / top.coerceAtLeast(1f)
            drawAxisLabel(measurer, ActivityFormat.minuteTick(tick), micro, plot.left + plot.width * fraction, y, fraction, plot)
        }
    }
}

internal fun segmentHighlight(
    samples: List<Int?>,
    start: java.time.OffsetDateTime?,
    end: java.time.OffsetDateTime?,
    day: LocalDate,
    stepS: Int,
): IntRange? {
    if (samples.isEmpty() || stepS <= 0 || start == null || end == null) return null
    val zone = java.time.ZoneId.of("America/Mexico_City")
    val localStart = start.atZoneSameInstant(zone)
    val localEnd = end.atZoneSameInstant(zone)
    if (localEnd.toLocalDate().isBefore(day) || localStart.toLocalDate().isAfter(day)) return null
    val startMin = if (localStart.toLocalDate().isBefore(day)) 0 else localStart.hour * 60 + localStart.minute
    val endMin = if (localEnd.toLocalDate().isAfter(day)) 24 * 60 - 1 else localEnd.hour * 60 + localEnd.minute
    val stepMin = (stepS / 60).coerceAtLeast(1)
    val first = (startMin / stepMin).coerceIn(0, samples.lastIndex)
    val last = (endMin / stepMin).coerceIn(first, samples.lastIndex)
    return first..last
}

/** The clock and bpm of one step of the day curve, for the glass callout. */
fun heartCurveCallout(samples: List<Int?>, step: Int, stepS: Int): String? {
    val value = samples.getOrNull(step) ?: return null
    val stepMin = (stepS / 60).coerceAtLeast(1)
    val minutes = (step * stepMin).coerceIn(0, 24 * 60 - 1)
    val clock = "%02d:%02d".format(java.util.Locale.US, minutes / 60, minutes % 60)
    return "$clock ${StoryFormat.MIDDOT} ${HeartFormat.bpm(value)}"
}
