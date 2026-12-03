package lab.oura.app.chart

import java.time.DayOfWeek
import java.time.LocalDate
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import lab.oura.design.OuraLabSpace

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
    val numberStep: Int = 0,
    val plotTop: Float = 0f,
)

/** Line height and advance of the numeral tokens a 1x1 columns tile may use, largest first. */
data class OneByOneType(
    val numberLines: List<Float> = listOf(34f, 26f, 16f),
    val numberWidths: List<Float> = listOf(72f, 54f, 28f),
    val captionLine: Float = 20f,
    val captionWidth: Float = 58f,
)

/** Minimum column band so a small value in the 7-night window stays visible. Matches space token S2xl. */
const val ONE_BY_ONE_MIN_PLOT = 24f

private const val ROW_GAP = 2f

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

/** True when every kept date sits below the series by [gap]. Dropped dates do not collide. */
fun lineDatesClear(layout: LineLayout, labelHeight: Float, gap: Float): Boolean {
    val kept = layout.ticks.filter { it.kept && it.text.isNotEmpty() }
    if (kept.isEmpty()) return true
    val marks = layout.raw + layout.meanRuns.flatten()
    if (marks.isEmpty()) return true
    val seriesBottom = marks.maxOf { it.y }
    return kept.all { tick -> tick.y - labelHeight >= seriesBottom + gap }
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
    val minPlot = OuraLabSpace.S.value
    val wantTop = if (sparkline) 6f else 14f
    val wantBottom = if (sparkline) 6f else 24f
    val showDates = !sparkline && height >= wantTop + wantBottom + minPlot
    val padTop = if (showDates || sparkline) wantTop else OuraLabSpace.Xs.value
    val padBottom = if (showDates || sparkline) wantBottom else OuraLabSpace.Xs.value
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
    val kept = keepLabels(if (showDates) tickBoxes + end else emptyList())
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
    type: OneByOneType = OneByOneType(),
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
        return layoutOneByOne(present, early, hollow, weekends, width, height, type)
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
    type: OneByOneType,
): ColumnsLayout {
    val last = present.last()
    val headline = formatMark(last.second)
    val padLeft = 2f
    val padRight = 2f
    val innerW = (width - padLeft - padRight).coerceAtLeast(0f)
    val room = height.coerceAtLeast(0f)
    val lines = type.numberLines
    val widths = type.numberWidths
    var step = -1
    var showCaption = false
    if (lines.isNotEmpty() && widths.firstOrNull() != null &&
        lines[0] + ROW_GAP + type.captionLine + ROW_GAP + ONE_BY_ONE_MIN_PLOT <= room &&
        widths[0] <= innerW && type.captionWidth <= innerW
    ) {
        step = 0
        showCaption = true
    }
    if (step < 0) {
        for (index in lines.indices) {
            val advance = widths.getOrElse(index) { innerW + 1f }
            if (lines[index] + ROW_GAP + ONE_BY_ONE_MIN_PLOT <= room && advance <= innerW) {
                step = index
                break
            }
        }
    }
    if (step < 0) {
        val fits = lines.indices.lastOrNull { index ->
            val advance = widths.getOrElse(index) { innerW + 1f }
            lines[index] + ROW_GAP <= room && advance <= innerW
        }
        step = fits ?: (lines.size - 1).coerceAtLeast(0)
    }
    val tokenLine = lines.getOrElse(step) { 0f }
    val numberH = min(tokenLine, room)
    val captionH = if (showCaption) type.captionLine else 0f
    val textBottom = numberH + if (showCaption) ROW_GAP + captionH else 0f
    val plotTop = min(textBottom + if (textBottom < room) ROW_GAP else 0f, room)
    val plotBottom = room
    val columnRight = width - padRight
    val peak = present.maxOf { abs(it.second) }.coerceAtLeast(0.01f) * 1.1f
    val slot = if (present.isEmpty()) 0f else (columnRight - padLeft) / present.size
    val bar = if (slot <= 1f) slot else min(slot * 0.72f, slot - 1f)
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
    val numberW = min(widths.getOrElse(step) { 0f }, innerW)
    val numberBox = MarkRect(padLeft, 0f, padLeft + numberW, numberH)
    val captionBox = if (showCaption) {
        val captionW = min(type.captionWidth, innerW)
        val top = numberH + ROW_GAP
        MarkRect(padLeft, top, padLeft + captionW, top + captionH)
    } else {
        null
    }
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
        caption = if (showCaption) "Last night" else null,
        numberStep = step,
        plotTop = plotTop,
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

internal fun scale(value: Float, from0: Float, from1: Float, to0: Float, to1: Float): Float {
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
