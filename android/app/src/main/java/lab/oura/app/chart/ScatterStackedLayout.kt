package lab.oura.app.chart

import kotlin.math.max
import kotlin.math.min

/** Radius of a raw nightly point. Matches the 2 dp space step. */
const val SCATTER_POINT_RADIUS = 2f

data class ScatterPoint(
    val index: Int,
    val x: Float,
    val y: Float,
    val value: Float,
)

data class PlotSegment(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float,
)

data class ScatterLayout(
    val empty: Boolean,
    val early: Boolean,
    val hollow: Boolean,
    val plot: MarkRect,
    val points: List<ScatterPoint>,
    val trend: PlotSegment?,
    val bandLow: PlotSegment?,
    val bandHigh: PlotSegment?,
    val lastLabel: TextMark?,
    val annotation: TextMark?,
    val ticks: List<TextMark>,
    val gridY: List<Float>,
    val todayIndex: Int?,
    val weekends: List<Int>,
)

data class StackLayer(
    val series: Int,
    val name: String,
    val day: Int,
    val x: Float,
    val top: Float,
    val width: Float,
    val height: Float,
    val value: Float,
    val weekend: Boolean,
    val outer: Boolean,
    val outlined: Boolean,
)

data class StackedLayout(
    val empty: Boolean,
    val early: Boolean,
    val hollow: Boolean,
    val plot: MarkRect,
    val layers: List<StackLayer>,
    val labels: List<TextMark>,
    val lastNight: TextMark?,
    val ticks: List<TextMark>,
    val weekends: List<Int>,
)

private const val ROW_GAP = 2f
private const val AXIS_BAND = 16f

fun layoutScatter(
    values: List<Float?>,
    days: List<String>,
    n: Int,
    earlyFlag: Boolean,
    weeklySlope: Float?,
    slopeLow: Float?,
    slopeHigh: Float?,
    width: Float,
    height: Float,
    oneByOne: Boolean,
    labelLine: Float = 16f,
    lastLabelWidth: Float = 48f,
    annotationWidth: Float = 80f,
    todayIso: String? = null,
    slopeLabel: String? = null,
    showValue: Boolean = true,
    anchorIndex: Int? = null,
    anchorKg: Float? = null,
): ScatterLayout {
    val present = values.mapIndexedNotNull { index, value -> value?.let { index to it } }
    val early = earlyFlag || (n in 1 until CALIBRATION_NIGHTS)
    val hollow = n in 1 until 5
    val weekends = weekendIndices(days)
    if (n == 0 || present.isEmpty() || width <= 0f || height <= 0f) {
        return ScatterLayout(
            true, early, hollow, MarkRect(0f, 0f, 0f, 0f), emptyList(),
            null, null, null, null, null, emptyList(), emptyList(), null, weekends,
        )
    }
    val showLabel = fitsPlot(height, label = true, ticks = false, labelLine) >= ONE_BY_ONE_MIN_PLOT
    val showTicks = showLabel && fitsPlot(height, label = true, ticks = true, labelLine) >= ONE_BY_ONE_MIN_PLOT ||
        !showLabel && fitsPlot(height, label = false, ticks = true, labelLine) >= ONE_BY_ONE_MIN_PLOT
    val labelH = if (showLabel) labelLine else 0f
    val axisH = if (showTicks) AXIS_BAND else 0f
    val plotTop = if (showLabel) labelH + ROW_GAP else 0f
    val plotBottom = (height - if (showTicks) axisH + ROW_GAP else 0f).coerceAtLeast(plotTop)
    val plotLeft = 2f
    val plotRight = (width - 2f).coerceAtLeast(plotLeft)
    val plot = MarkRect(plotLeft, plotTop, plotRight, plotBottom)
    val count = max(days.size, values.size).coerceAtLeast(present.maxOf { it.first } + 1)
    fun xOf(index: Int): Float {
        if (count <= 1) return (plotLeft + plotRight) / 2f
        return plotLeft + (plotRight - plotLeft) * index / (count - 1f)
    }
    val meanX = present.map { it.first.toFloat() }.average().toFloat()
    val meanY = present.map { it.second }.average().toFloat()
    val anchorAt = anchorIndex
    val anchorValue = anchorKg
    val originX: Float
    val originY: Float
    if (anchorAt != null && anchorValue != null && anchorAt in 0 until count) {
        originX = anchorAt.toFloat()
        originY = anchorValue
    } else {
        originX = meanX
        originY = meanY
    }
    fun yAt(index: Float, weekly: Float): Float = originY + (index - originX) * (weekly / 7f)
    val domain0 = 0f
    val domain1 = (count - 1).toFloat()
    var lo = present.minOf { it.second }
    var hi = present.maxOf { it.second }
    listOfNotNull(weeklySlope, slopeLow, slopeHigh).forEach { weekly ->
        lo = min(lo, min(yAt(domain0, weekly), yAt(domain1, weekly)))
        hi = max(hi, max(yAt(domain0, weekly), yAt(domain1, weekly)))
    }
    val span = (hi - lo).coerceAtLeast(0.02f)
    val pad = span * 0.1f
    lo -= pad
    hi += pad
    val innerTop = plotTop + SCATTER_POINT_RADIUS
    val innerBottom = (plotBottom - SCATTER_POINT_RADIUS).coerceAtLeast(innerTop)
    fun yOf(value: Float): Float = scale(value, lo, hi, innerBottom, innerTop)
    val points = present.map { (index, value) ->
        ScatterPoint(index, xOf(index), yOf(value), value)
    }
    fun segment(weekly: Float): PlotSegment {
        return PlotSegment(xOf(0), yOf(yAt(domain0, weekly)), xOf(count - 1), yOf(yAt(domain1, weekly)))
    }
    val trend = weeklySlope?.let { segment(it) }
    val bandLow = slopeLow?.let { segment(it) }
    val bandHigh = slopeHigh?.let { segment(it) }
    val last = present.last()
    val lastText = formatMark(last.second)
    val lastLabel = if (showLabel && showValue) {
        val box = MarkRect(plotLeft, 0f, plotLeft + lastLabelWidth, labelH)
        TextMark(lastText, box.left, box.bottom, 2, true, true, box)
    } else {
        null
    }
    val annotation = if (!oneByOne && weeklySlope != null && showLabel) {
        val left = (plotRight - annotationWidth).coerceAtLeast(plotLeft)
        val box = MarkRect(left, 0f, left + annotationWidth, labelH)
        val clear = lastLabel == null || !box.intersects(lastLabel.box)
        if (clear && box.right <= width) {
            TextMark(slopeLabel ?: formatMark(weeklySlope), box.left, box.bottom, 1, true, false, box)
        } else {
            null
        }
    } else {
        null
    }
    val grid = listOf(0.25f, 0.5f, 0.75f).map { fraction ->
        plotTop + (plotBottom - plotTop) * fraction
    }.filter { it in plotTop..plotBottom }.take(3)
    val today = todayIso != null && days.getOrNull(last.first) == todayIso
    val tickMarks = if (showTicks) {
        val chosen = tickIndices(count, ticksFor(width))
        chosen.map { index ->
            val text = if (today && index == last.first) "Today" else shortDay(days.getOrNull(index))
            val anchor = xOf(index)
            axisMark(text, anchor, height, width, AXIS_BAND, start = index == 0, priority = if (index == count - 1) 3 else 1)
        }
    } else {
        emptyList()
    }
    val kept = keepLabels(tickMarks.map { mark ->
        val center = (mark.box.left + mark.box.right) / 2f
        LabelBox(mark.text + mark.x, center, mark.box.right - mark.box.left, mark.priority)
    })
    val ticks = tickMarks.map { mark ->
        mark.copy(kept = kept.contains(mark.text + mark.x))
    }
    return ScatterLayout(
        false, early, hollow, plot, points, trend, bandLow, bandHigh,
        lastLabel, annotation, ticks, grid, if (today) last.first else null, weekends,
    )
}

fun layoutStacked(
    series: List<Pair<String, List<Float?>>>,
    days: List<String>,
    n: Int,
    earlyFlag: Boolean,
    width: Float,
    height: Float,
    oneByOne: Boolean,
    labelLine: Float = 16f,
    labelWidth: Float = 48f,
    layerGap: Float = 1.5f,
    footprint: ColumnsFootprint = if (oneByOne) {
        ColumnsFootprint.ONE_BY_ONE
    } else {
        ColumnsFootprint.WIDE
    },
): StackedLayout {
    val early = earlyFlag || (n in 1 until CALIBRATION_NIGHTS)
    val hollow = n in 1 until 5
    val weekends = weekendIndices(days)
    val dayCount = max(days.size, series.maxOfOrNull { it.second.size } ?: 0)
    if (n == 0 || dayCount == 0 || series.isEmpty() || width <= 0f || height <= 0f) {
        return StackedLayout(
            true, early, hollow, MarkRect(0f, 0f, 0f, 0f),
            emptyList(), emptyList(), null, emptyList(), weekends,
        )
    }
    data class Part(val series: Int, val name: String, val value: Float)
    val columns = (0 until dayCount).map { day ->
        series.mapIndexedNotNull { index, (name, values) ->
            values.getOrNull(day)?.let { Part(index, name, it) }
        }
    }
    if (columns.all { it.isEmpty() }) {
        return StackedLayout(
            true, early, hollow, MarkRect(0f, 0f, 0f, 0f),
            emptyList(), emptyList(), null, emptyList(), weekends,
        )
    }
    val showTicks = fitsPlot(height, label = false, ticks = true, labelLine) >= ONE_BY_ONE_MIN_PLOT
    val axisH = if (showTicks) AXIS_BAND else 0f
    val plotBottom = (height - if (showTicks) axisH + ROW_GAP else 0f).coerceAtLeast(0f)
    val labelsWanted = !oneByOne
    val margin = if (labelsWanted) (labelWidth + 8f).coerceAtMost(width * 0.34f) else 0f
    val plotLeft = 2f
    val plotRight = (width - 2f - margin).coerceAtLeast(plotLeft + 8f)
    val plot = MarkRect(plotLeft, 0f, plotRight, plotBottom)
    val totals = columns.map { parts -> parts.sumOf { it.value.toDouble() }.toFloat() }
    val presentDays = columns.indices.filter { columns[it].isNotEmpty() }
    val shown = presentDays.takeLast(stackedNightCount(footprint, presentDays.size, plotRight - plotLeft))
    val peak = (shown.maxOfOrNull { totals[it] } ?: 0f).coerceAtLeast(0.01f) * 1.05f
    fun yOf(value: Float): Float = scale(value, 0f, peak, plotBottom, 0f)
    val slot = if (shown.isEmpty()) 0f else (plotRight - plotLeft) / shown.size
    val bar = if (slot <= 1f) slot else min(slot * 0.72f, slot - 1f)
    val layers = shown.flatMapIndexed { slotIndex, day ->
        val parts = columns[day]
        var acc = 0f
        parts.mapIndexed { partIndex, part ->
            val below = partIndex > 0
            val above = partIndex < parts.lastIndex
            val rawTop = yOf(acc + part.value)
            val rawBottom = yOf(acc)
            val top = rawTop + if (above) layerGap / 2f else 0f
            val bottom = rawBottom - if (below) layerGap / 2f else 0f
            val clampedTop = top.coerceIn(0f, plotBottom)
            val clampedBottom = bottom.coerceAtLeast(clampedTop).coerceAtMost(plotBottom)
            acc += part.value
            val x = plotLeft + slot * slotIndex + (slot - bar) / 2f
            StackLayer(
                series = part.series,
                name = part.name,
                day = day,
                x = x,
                top = clampedTop,
                width = bar,
                height = (clampedBottom - clampedTop).coerceAtLeast(0f),
                value = part.value,
                weekend = day in weekends,
                outer = partIndex == parts.lastIndex,
                outlined = part.series == series.lastIndex,
            )
        }
    }
    val lastDay = shown.last()
    val lastNight = if (showTicks) {
        val anchor = plotLeft + slot * shown.lastIndex + slot / 2f
        axisMark("last night", anchor, height, width, AXIS_BAND, start = false, priority = 3, underColumn = true)
    } else {
        null
    }
    val firstTick = if (showTicks && shown.size > 1) {
        val anchor = plotLeft + slot / 2f
        axisMark(shortDay(days.getOrNull(shown.first())), anchor, height, width, AXIS_BAND, start = true, priority = 1)
    } else {
        null
    }
    val tickCandidates = listOfNotNull(firstTick, lastNight)
    val keptTicks = keepLabels(
        tickCandidates.map { mark ->
            val center = (mark.box.left + mark.box.right) / 2f
            LabelBox(mark.text, center, mark.box.right - mark.box.left, mark.priority)
        },
    )
    val ticks = tickCandidates.map { mark -> mark.copy(kept = mark.text in keptTicks) }
    val night = ticks.firstOrNull { it.text == "last night" && it.kept }
    val labelMarks = if (labelsWanted) {
        layers.filter { it.day == lastDay && it.height > 0f }.mapNotNull { layer ->
            val limit = (plotBottom - labelLine).coerceAtLeast(0f)
            val top = layer.top.coerceIn(0f, limit)
            if (top + labelLine > plotBottom) return@mapNotNull null
            val left = (plotRight + 6f).coerceAtMost((width - labelWidth).coerceAtLeast(0f))
            val box = MarkRect(left, top, (left + labelWidth).coerceAtMost(width), top + labelLine)
            val hitsLayer = layers.any { layerRect(it).intersects(box) }
            val hitsNight = night != null && night.box.intersects(box)
            if (hitsLayer || hitsNight || box.right > width) null
            else TextMark(layer.name, box.left, box.bottom, series.size - layer.series, true, true, box)
        }
    } else {
        emptyList()
    }
    val keptIds = keepVertical(labelMarks)
    val labels = labelMarks.map { mark -> mark.copy(kept = mark.text in keptIds) }.filter { it.kept }
    return StackedLayout(
        false, early, hollow, plot, layers, labels.filter { it.kept }, night, ticks, weekends,
    )
}

internal fun pointRect(point: ScatterPoint): MarkRect {
    val radius = SCATTER_POINT_RADIUS
    return MarkRect(point.x - radius, point.y - radius, point.x + radius, point.y + radius)
}

internal fun layerRect(layer: StackLayer): MarkRect {
    return MarkRect(layer.x, layer.top, layer.x + layer.width, layer.top + layer.height)
}

private fun fitsPlot(height: Float, label: Boolean, ticks: Boolean, labelLine: Float): Float {
    var used = 0f
    if (label) used += labelLine + ROW_GAP
    if (ticks) used += AXIS_BAND + ROW_GAP
    return height - used
}

private fun keepVertical(labels: List<TextMark>): Set<String> {
    val kept = mutableListOf<TextMark>()
    labels.sortedByDescending { it.priority }.forEach { label ->
        if (kept.none { it.box.intersects(label.box) }) kept.add(label)
    }
    return kept.map { it.text }.toSet()
}

private const val STACKED_NIGHTS = 7
private const val STACKED_MIN_BAR = 10f

private fun stackedBar(count: Int, plotWidth: Float): Float {
    if (count <= 0 || plotWidth <= 0f) return 0f
    val slot = plotWidth / count
    return if (slot <= 1f) slot else min(slot * 0.72f, slot - 1f)
}

/**
 * A 1x1 and a 2x1 show the last 7 present nights. A detail pane keeps more
 * only while each column stays at least 10 dp wide, and otherwise also stops at 7.
 */
internal fun stackedNightCount(footprint: ColumnsFootprint, present: Int, plotWidth: Float): Int {
    if (present <= 0) return 0
    if (footprint != ColumnsFootprint.DETAIL) return min(STACKED_NIGHTS, present)
    var count = present
    while (count > STACKED_NIGHTS && stackedBar(count, plotWidth) < STACKED_MIN_BAR) {
        count -= 1
    }
    return count
}

private fun axisMark(
    text: String,
    anchorX: Float,
    height: Float,
    canvasWidth: Float,
    axisH: Float,
    start: Boolean,
    priority: Int,
    underColumn: Boolean = false,
): TextMark {
    val textW = text.length * 8f + 4f
    val bottom = height
    val top = (bottom - axisH).coerceAtLeast(0f)
    val rawLeft = if (underColumn) anchorX - textW / 2f else if (start) 0f else canvasWidth - textW
    val left = rawLeft.coerceIn(0f, (canvasWidth - textW).coerceAtLeast(0f))
    val right = (left + textW).coerceAtMost(canvasWidth)
    val box = MarkRect(left, top, right, bottom)
    return TextMark(text, anchorX, bottom, priority, true, start, box)
}
