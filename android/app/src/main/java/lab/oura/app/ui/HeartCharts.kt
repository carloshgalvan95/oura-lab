package lab.oura.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import lab.oura.app.story.HeartDay
import lab.oura.app.story.HeartStory
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabStroke

/** Daily awake range as a min to max stem with the mean marked. */
@Composable
fun HeartRangeChart(
    days: List<HeartDay>,
    modifier: Modifier = Modifier,
    selected: Int? = null,
) {
    val palette = LocalOuraPalette.current
    val present = days.mapNotNull { day -> day.minBpm?.let { low -> day.maxBpm?.let { high -> low to high } } }
    val floor = (present.minOfOrNull { it.first } ?: 40) - 4
    val ceil = (present.maxOfOrNull { it.second } ?: 120) + 4
    val span = (ceil - floor).coerceAtLeast(1)
    Canvas(
        modifier
            .fillMaxWidth()
            .semantics { contentDescription = "Daily awake heart rate range." },
    ) {
        if (days.isEmpty()) return@Canvas
        val slot = size.width / days.size
        days.forEachIndexed { index, day ->
            val low = day.minBpm ?: return@forEachIndexed
            val high = day.maxBpm ?: return@forEachIndexed
            val x = slot * index + slot / 2f
            val yHigh = size.height * (1f - (high - floor).toFloat() / span)
            val yLow = size.height * (1f - (low - floor).toFloat() / span)
            val color = if (selected == index) palette.ink else palette.clay
            drawLine(color, Offset(x, yHigh), Offset(x, yLow), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
            day.avgAwakeBpm?.let { avg ->
                val y = size.height * (1f - (avg - floor).toFloat() / span)
                drawCircle(palette.moss, OuraLabStroke.DataPrimary.toPx(), Offset(x, y))
            }
        }
    }
}

/** Week workout minutes as columns, with a mark on days that have a workout. */
@Composable
fun WorkoutWeekChart(
    story: HeartStory,
    end: java.time.LocalDate,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val days = remember(story, end) {
        (6 downTo 0).map { offset ->
            val date = end.minusDays(offset.toLong())
            date to story.workoutsOn(date).sumOf { it.durationMin.toDouble() }.toFloat()
        }
    }
    val top = (days.maxOfOrNull { it.second } ?: 0f).coerceAtLeast(30f)
    Canvas(
        modifier
            .fillMaxWidth()
            .semantics { contentDescription = "Workout minutes over the last 7 days." },
    ) {
        val slot = size.width / 7f
        days.forEachIndexed { index, (_, minutes) ->
            val height = size.height * (minutes / top)
            val left = slot * index + slot * 0.2f
            drawRect(
                if (minutes > 0f) palette.moss else palette.hairline,
                Offset(left, size.height - height),
                Size(slot * 0.6f, height.coerceAtLeast(if (minutes > 0f) 2f else 1f)),
            )
        }
    }
}

/** The 5 minute day curve. Gaps stay gaps. Workout segments can be highlighted by [highlight]. */
@Composable
fun HeartDayCurve(
    samples: List<Int?>,
    modifier: Modifier = Modifier,
    highlight: IntRange? = null,
) {
    val palette = LocalOuraPalette.current
    Canvas(
        modifier
            .fillMaxWidth()
            .height(OuraLabChart.RecoveryHeight)
            .semantics { contentDescription = "Heart rate through the day in 5 minute steps." },
    ) {
        val present = samples.filterNotNull()
        if (present.isEmpty()) return@Canvas
        val floor = (present.minOrNull() ?: 40) - 4
        val ceil = (present.maxOrNull() ?: 120) + 4
        val span = (ceil - floor).coerceAtLeast(1)
        highlight?.let { range ->
            val left = size.width * range.first / samples.size.coerceAtLeast(1)
            val right = size.width * (range.last + 1) / samples.size.coerceAtLeast(1)
            drawRect(palette.moss.copy(alpha = 0.16f), Offset(left, 0f), Size((right - left).coerceAtLeast(1f), size.height))
        }
        val path = Path()
        var drawing = false
        samples.forEachIndexed { index, value ->
            if (value == null) {
                drawing = false
                return@forEachIndexed
            }
            val x = if (samples.size <= 1) size.width / 2f else size.width * index / (samples.size - 1)
            val y = size.height * (1f - (value - floor).toFloat() / span)
            if (!drawing) {
                path.moveTo(x, y)
                drawing = true
            } else {
                path.lineTo(x, y)
            }
        }
        drawPath(path, palette.clay, style = Stroke(OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

/** Minutes by activity as horizontal bars. */
@Composable
fun WorkoutTypeBars(
    rows: List<Pair<String, Float>>,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val top = (rows.maxOfOrNull { it.second } ?: 0f).coerceAtLeast(1f)
    Canvas(
        modifier
            .fillMaxWidth()
            .height(OuraLabChart.MiniHeight)
            .semantics { contentDescription = "Workout minutes by type." },
    ) {
        if (rows.isEmpty()) return@Canvas
        val slot = size.height / rows.size
        rows.forEachIndexed { index, (_, minutes) ->
            val width = size.width * (minutes / top)
            drawRect(palette.moss, Offset(0f, slot * index + slot * 0.2f), Size(width, slot * 0.6f))
        }
    }
}

internal fun segmentHighlight(
    samples: List<Int?>,
    start: java.time.OffsetDateTime?,
    end: java.time.OffsetDateTime?,
    day: java.time.LocalDate,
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
