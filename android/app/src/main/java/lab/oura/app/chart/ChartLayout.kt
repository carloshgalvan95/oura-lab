package lab.oura.app.chart

import java.time.DayOfWeek
import java.time.LocalDate
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Nights a finding needs before it leaves the early signal. */
const val CALIBRATION_NIGHTS = 14

const val MEAN_WINDOW = 7

data class PlotPoint(
    val index: Int,
    val x: Float,
    val y: Float,
    val value: Float,
)

data class CubicSpan(
    val c1x: Float,
    val c1y: Float,
    val c2x: Float,
    val c2y: Float,
    val x: Float,
    val y: Float,
)

data class MarkRect(
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float,
) {
    fun intersects(other: MarkRect): Boolean {
        return left < other.right && right > other.left && top < other.bottom && bottom > other.top
    }
}

data class TextMark(
    val text: String,
    val x: Float,
    val y: Float,
    val priority: Int,
    val kept: Boolean,
    val start: Boolean = false,
    val box: MarkRect = MarkRect(x, y, x, y),
)

data class LineLayout(
    val empty: Boolean,
    val sparkline: Boolean,
    val early: Boolean,
    val hollow: Boolean,
    val raw: List<PlotPoint>,
    val meanRuns: List<List<PlotPoint>>,
    val curves: List<List<CubicSpan>>,
    val ticks: List<TextMark>,
    val gridY: List<Float>,
    val endLabel: TextMark?,
    val today: PlotPoint?,
    val weekends: List<Int>,
)

data class ColumnMark(
    val index: Int,
    val x: Float,
    val top: Float,
    val width: Float,
    val height: Float,
    val value: Float,
    val above: Boolean,
    val weekend: Boolean,
)

data class ColumnsLayout(
    val empty: Boolean,
    val early: Boolean,
    val hollow: Boolean,
    val columns: List<ColumnMark>,
    val zeroY: Float,
    val gridY: List<Float>,
    val lastLabel: TextMark?,
    val ticks: List<TextMark>,
    val weekends: List<Int>,
    val columnRight: Float = 0f,
    val oneByOne: Boolean = false,
    val numberBox: MarkRect? = null,
    val captionBox: MarkRect? = null,
    val headline: String? = null,
    val caption: String? = null,
    val fittedText: Boolean = false,
)

enum class ColumnsFootprint {
    ONE_BY_ONE,
    WIDE,
    DETAIL,
}

data class LabelBox(
    val id: String,
    val x: Float,
    val width: Float,
    val priority: Int,
)

fun ticksFor(widthDp: Float): Int = when {
    widthDp < 200f -> 2
    widthDp < 340f -> 3
    widthDp < 520f -> 5
    else -> 7
}

fun rollingMean(values: List<Float?>): List<Float?> = values.indices.map { index ->
    if (values[index] == null) {
        null
    } else {
        val start = (index - (MEAN_WINDOW - 1)).coerceAtLeast(0)
        val window = values.subList(start, index + 1).filterNotNull()
        if (window.isEmpty()) null else window.sum() / window.size
    }
}

fun weekendIndices(days: List<String>): List<Int> = days.mapIndexedNotNull { index, day ->
    val date = runCatching { LocalDate.parse(day) }.getOrNull()
    if (date != null && (date.dayOfWeek == DayOfWeek.SATURDAY || date.dayOfWeek == DayOfWeek.SUNDAY)) {
        index
    } else {
        null
    }
}

fun keepLabels(labels: List<LabelBox>): Set<String> {
    val kept = mutableListOf<LabelBox>()
    labels.sortedWith(compareByDescending<LabelBox> { it.priority }.thenBy { it.x }).forEach { label ->
        val hit = kept.any { other ->
            val left = label.x - label.width / 2f
            val right = label.x + label.width / 2f
            val otherLeft = other.x - other.width / 2f
            val otherRight = other.x + other.width / 2f
            left < otherRight && right > otherLeft
        }
        if (!hit) kept.add(label)
    }
    return kept.map { it.id }.toSet()
}

fun layoutLine(
    values: List<Float?>,
    days: List<String>,
    n: Int,
    earlyFlag: Boolean,
    width: Float,
    height: Float,
    sparkline: Boolean,
): LineLayout {
    val present = values.mapIndexedNotNull { index, value -> value?.let { index to it } }
    val early = earlyFlag || (n in 1 until CALIBRATION_NIGHTS)
    val hollow = n in 1 until 5
    if (n == 0 || present.isEmpty() || width <= 0f || height <= 0f) {
        return LineLayout(
            empty = true,
            sparkline = sparkline,
            early = early,
            hollow = hollow,
            raw = emptyList(),
            meanRuns = emptyList(),
            curves = emptyList(),
            ticks = emptyList(),
            gridY = emptyList(),
            endLabel = null,
            today = null,
            weekends = weekendIndices(days),
        )
    }
    val padTop = if (sparkline) 6f else 14f
    val padBottom = if (sparkline) 6f else 24f
    val padLeft = if (sparkline) 2f else 8f
    val padRight = if (sparkline) 8f else 52f
    val lo0 = present.minOf { it.second }
    val hi0 = present.maxOf { it.second }
    val span = if (hi0 == lo0) 1f else (hi0 - lo0) * 0.1f
    val lo = lo0 - span
    val hi = hi0 + span
    val last = present.last().first
    fun xOf(index: Int): Float = scale(index.toFloat(), 0f, last.toFloat(), padLeft, width - padRight)
    fun yOf(value: Float): Float = scale(value, lo, hi, height - padBottom, padTop)
    val raw = present.map { (index, value) -> PlotPoint(index, xOf(index), yOf(value), value) }
    val mean = rollingMean(values)
    val meanPoints = mean.mapIndexedNotNull { index, value ->
        value?.let { PlotPoint(index, xOf(index), yOf(it), it) }
    }
    val runs = splitRuns(meanPoints)
    val curves = runs.map { cubics(it) }
    val plotTop = padTop
    val plotBottom = height - padBottom
    val grid = if (sparkline) {
        emptyList()
    } else {
        listOf(0.25f, 0.5f, 0.75f).map { plotTop + (plotBottom - plotTop) * it }
    }
    val today = meanPoints.lastOrNull() ?: raw.last()
    val tickCount = ticksFor(width).coerceAtMost(present.size.coerceAtLeast(2))
    val tickAt = tickIndices(present.size, tickCount)
    val labelWidth = 28f
    val tickBoxes = tickAt.map { offset ->
        val point = present[offset]
        val text = if (point.first == last) "Today" else shortDay(days.getOrNull(point.first))
        LabelBox("tick-$offset", xOf(point.first), labelWidth, if (point.first == last) 3 else 1)
    }
    val end = LabelBox("end", today.x + 16f, 36f, 2)
    val kept = keepLabels(if (sparkline) emptyList() else tickBoxes + end)
    val ticks = if (sparkline) {
        emptyList()
    } else {
        tickBoxes.map { box ->
            val offset = box.id.removePrefix("tick-").toInt()
            val point = present[offset]
            TextMark(
                text = if (point.first == last) "Today" else shortDay(days.getOrNull(point.first)),
                x = box.x,
                y = height - 4f,
                priority = box.priority,
                kept = box.id in kept,
                start = offset == 0,
            )
        }
    }
    val endLabel = if (sparkline || "end" !in kept) {
        null
    } else {
        TextMark(formatMark(raw.last().value), today.x + 12f, today.y, 2, true)
    }
    return LineLayout(
        empty = false,
        sparkline = sparkline,
        early = early,
        hollow = hollow,
        raw = raw,
        meanRuns = runs,
        curves = curves,
        ticks = ticks,
        gridY = grid,
        endLabel = endLabel,
        today = today,
        weekends = weekendIndices(days),
    )
}

fun lastPresent(values: List<Float?>, count: Int): List<Pair<Int, Float>> {
    return values.mapIndexedNotNull { index, value -> value?.let { index to it } }.takeLast(count)
}

fun layoutColumns(
    values: List<Float?>,
    days: List<String>,
    n: Int,
    earlyFlag: Boolean,
    width: Float,
    height: Float,
    footprint: ColumnsFootprint = ColumnsFootprint.WIDE,
): ColumnsLayout {
    val limit = when (footprint) {
        ColumnsFootprint.ONE_BY_ONE -> 7
        ColumnsFootprint.WIDE -> 14
        ColumnsFootprint.DETAIL -> 90
    }
    val present = lastPresent(values, limit)
    val early = earlyFlag || (n in 1 until CALIBRATION_NIGHTS)
    val hollow = n in 1 until 5
    val weekends = weekendIndices(days)
    if (n == 0 || present.isEmpty() || width <= 0f || height <= 0f) {
        return ColumnsLayout(true, early, hollow, emptyList(), 0f, emptyList(), null, emptyList(), weekends)
    }
    if (footprint == ColumnsFootprint.ONE_BY_ONE) {
        return layoutOneByOne(present, early, hollow, weekends, width, height)
    }
    val labelText = formatMark(present.last().second)
    val labelW = labelText.length * 8f + 4f
    val labelH = 18f
    val axisH = 16f
    val bandGap = 4f
    val padTop = 4f
    val padLeft = 2f
    val padRight = 2f
    val axisTop = height - 2f - axisH
    val labelTop = axisTop - bandGap - labelH
    val plotBottom = labelTop - bandGap
    val columnRight = width - padRight
    val peak = present.maxOf { abs(it.second) }.coerceAtLeast(0.01f) * 1.1f
    val slot = (columnRight - padLeft) / present.size
    val bar = max(3f, slot * 0.56f)
    fun yOf(value: Float): Float = scale(value, -peak, peak, plotBottom, padTop)
    val zero = yOf(0f)
    val columns = present.mapIndexed { slotIndex, (index, value) ->
        val x = padLeft + slot * slotIndex + (slot - bar) / 2f
        val y = yOf(value)
        val top = min(zero, y).coerceAtLeast(padTop)
        val rawBottom = top + max(abs(y - zero), 1f)
        val bottom = rawBottom.coerceAtMost(plotBottom)
        ColumnMark(
            index = index,
            x = x,
            top = top,
            width = bar,
            height = (bottom - top).coerceAtLeast(0f),
            value = value,
            above = value >= -0.05f,
            weekend = index in weekends,
        )
    }
    val grid = listOf(yOf(peak / 2f), yOf(-peak / 2f)).filter { it in padTop..plotBottom }
    val slotLeft = (columnRight - labelW).coerceAtLeast(padLeft)
    val labelBox = MarkRect(slotLeft, labelTop, slotLeft + labelW, labelTop + labelH)
    val lastLabel = TextMark(
        text = labelText,
        x = labelBox.left,
        y = labelBox.bottom,
        priority = 2,
        kept = true,
        start = true,
        box = labelBox,
    )
    val firstText = shortDay(days.getOrNull(present.first().first))
    val firstMark = axisMark(firstText, padLeft, height, axisH, start = true, priority = 1)
    val todayMark = axisMark("Today", columnRight, height, axisH, start = false, priority = 3)
    val firstKept = if (firstMark.box.intersects(todayMark.box)) {
        firstMark.copy(kept = false)
    } else {
        firstMark
    }
    return ColumnsLayout(
        false,
        early,
        hollow,
        columns,
        zero,
        grid,
        lastLabel,
        listOf(firstKept, todayMark),
        weekends,
        columnRight,
    )
}

private fun layoutOneByOne(
    present: List<Pair<Int, Float>>,
    early: Boolean,
    hollow: Boolean,
    weekends: List<Int>,
    width: Float,
    height: Float,
): ColumnsLayout {
    val last = present.last()
    val headline = formatMark(last.second)
    val caption = "Last night"
    val padLeft = 2f
    val padRight = 2f
    val padTop = 2f
    val plotBottom = height - 2f
    val room = (plotBottom - padTop).coerceAtLeast(0f)
    val numberH: Float
    val captionH: Float
    val gap: Float
    val fittedText: Boolean
    if (room < 52f) {
        val plot = min(10f, room * 0.24f)
        val captionShare = min(13f, room * 0.28f)
        val gapShare = min(3f, (room - plot - captionShare).coerceAtLeast(0f))
        captionH = captionShare
        gap = gapShare
        numberH = (room - plot - captionH - gap).coerceAtLeast(0f)
        fittedText = true
    } else {
        val minPlot = (height * 0.42f).coerceAtMost(room).coerceAtLeast(0f)
        val available = (room - minPlot).coerceAtLeast(0f)
        numberH = min(32f, available * 0.55f)
        captionH = min(16f, available * 0.3f)
        gap = min(6f, (available - numberH - captionH).coerceAtLeast(0f))
        fittedText = false
    }
    val captionTop = padTop + numberH
    val plotTop = captionTop + captionH + gap
    val columnRight = width - padRight
    val peak = present.maxOf { abs(it.second) }.coerceAtLeast(0.01f) * 1.1f
    val slot = (columnRight - padLeft) / present.size
    val bar = min(slot * 0.72f, slot - 1f).coerceAtLeast(3f)
    fun yOf(value: Float): Float = scale(value, -peak, peak, plotBottom, plotTop)
    val zero = yOf(0f)
    val columns = present.mapIndexed { slotIndex, (index, value) ->
        val x = padLeft + slot * slotIndex + (slot - bar) / 2f
        val y = yOf(value)
        val top = min(zero, y).coerceAtLeast(plotTop).coerceAtMost(plotBottom)
        val bottom = (top + max(abs(y - zero), 1f)).coerceAtMost(plotBottom)
        ColumnMark(
            index = index,
            x = x,
            top = top,
            width = bar,
            height = (bottom - top).coerceAtLeast(0f),
            value = value,
            above = value >= -0.05f,
            weekend = index in weekends,
        )
    }
    val numberW = headline.length * 10f + 4f
    val captionW = caption.length * 7f + 4f
    val numberBox = MarkRect(padLeft, padTop, padLeft + numberW, padTop + numberH)
    val captionBox = MarkRect(padLeft, captionTop, padLeft + captionW, captionTop + captionH)
    return ColumnsLayout(
        empty = false,
        early = early,
        hollow = hollow,
        columns = columns,
        zeroY = zero,
        gridY = emptyList(),
        lastLabel = null,
        ticks = emptyList(),
        weekends = weekends,
        columnRight = columnRight,
        oneByOne = true,
        numberBox = numberBox,
        captionBox = captionBox,
        headline = headline,
        caption = caption,
        fittedText = fittedText,
    )
}

private fun axisMark(
    text: String,
    anchorX: Float,
    height: Float,
    axisH: Float,
    start: Boolean,
    priority: Int,
): TextMark {
    val width = text.length * 8f + 4f
    val bottom = height - 2f
    val top = bottom - axisH
    val left = if (start) anchorX else anchorX - width
    val box = MarkRect(left, top, left + width, bottom)
    return TextMark(text, anchorX, bottom, priority, true, start, box)
}

fun tickIndices(count: Int, ticks: Int): List<Int> {
    if (count <= 1) return listOf(0)
    val used = max(2, min(ticks, count))
    return (0 until used).map { (it * (count - 1) / (used - 1f)).roundToInt() }.distinct().sorted()
}

fun formatMark(value: Float): String {
    val cents = (value * 100f).roundToInt()
    val sign = if (cents < 0) "-" else ""
    val absCents = abs(cents)
    val whole = absCents / 100
    val frac = absCents % 100
    if (frac == 0) return "$sign$whole"
    val digits = frac.toString().padStart(2, '0').trimEnd('0')
    return "$sign$whole.$digits"
}

fun shortDay(iso: String?): String {
    if (iso.isNullOrBlank()) return ""
    val date = runCatching { LocalDate.parse(iso) }.getOrNull() ?: return ""
    val month = listOf("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return "${date.dayOfMonth} ${month[date.monthValue - 1]}"
}

private fun scale(value: Float, from0: Float, from1: Float, to0: Float, to1: Float): Float {
    if (from1 == from0) return (to0 + to1) / 2f
    return to0 + (value - from0) / (from1 - from0) * (to1 - to0)
}

private fun splitRuns(points: List<PlotPoint>): List<List<PlotPoint>> {
    if (points.isEmpty()) return emptyList()
    val runs = mutableListOf<MutableList<PlotPoint>>()
    points.forEach { point ->
        val current = runs.lastOrNull()
        if (current == null || point.index != current.last().index + 1) {
            runs.add(mutableListOf(point))
        } else {
            current.add(point)
        }
    }
    return runs
}

private fun cubics(points: List<PlotPoint>): List<CubicSpan> {
    if (points.size < 2) return emptyList()
    val count = points.size
    return (0 until count - 1).map { index ->
        val p0 = points[max(index - 1, 0)]
        val p1 = points[index]
        val p2 = points[index + 1]
        val p3 = points[min(index + 2, count - 1)]
        CubicSpan(
            c1x = p1.x + (p2.x - p0.x) / 6f,
            c1y = p1.y + (p2.y - p0.y) / 6f,
            c2x = p2.x - (p3.x - p1.x) / 6f,
            c2y = p2.y - (p3.y - p1.y) / 6f,
            x = p2.x,
            y = p2.y,
        )
    }
}
