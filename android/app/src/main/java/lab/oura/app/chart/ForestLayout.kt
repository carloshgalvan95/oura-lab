package lab.oura.app.chart

import kotlin.math.abs
import lab.oura.app.snapshot.ForestTest
import kotlin.math.max
import kotlin.math.min

/** Dot radius for a forest row. Half of space.s, which is 8 dp. */
const val FOREST_DOT_RADIUS = 4f

data class ForestRowMark(
    val exposure: String,
    val nText: String,
    val g: Float,
    val low: Float,
    val high: Float,
    val hollow: Boolean,
    val y: Float,
    val label: MarkRect,
    val count: MarkRect,
    val xLow: Float,
    val xHigh: Float,
    val xDot: Float,
)

data class ForestLayout(
    val empty: Boolean,
    val early: Boolean,
    val plotLeft: Float,
    val plotRight: Float,
    val zeroX: Float,
    val rows: List<ForestRowMark>,
    val less: TextMark?,
    val more: TextMark?,
)

/** Both sides at n 5 or more first, then larger absolute g, then exposure name. */
fun orderForest(tests: List<ForestTest>): List<ForestTest> = tests.sortedWith(
    compareByDescending<ForestTest> { it.nWith >= 5 && it.nWithout >= 5 }
        .thenByDescending { abs(it.g) }
        .thenBy { it.exposure },
)

fun groupForest(tests: List<ForestTest>): List<Pair<String, List<ForestTest>>> =
    orderForest(tests).groupBy { it.outcome }.toList()

fun layoutForest(
    rows: List<ForestInput>,
    n: Int,
    earlyFlag: Boolean,
    width: Float,
    height: Float,
    labelLine: Float = 16f,
): ForestLayout {
    val early = earlyFlag || (n in 1 until CALIBRATION_NIGHTS)
    if (n == 0 || rows.isEmpty() || width <= 0f || height <= 0f) {
        return ForestLayout(true, early, 0f, 0f, 0f, emptyList(), null, null)
    }
    val ranked = rows.withIndex().sortedWith(
        compareByDescending<IndexedValue<ForestInput>> { abs(it.value.g) }.thenBy { it.index },
    ).map { it.value }
    val axisH = 16f
    val rowH = max(labelLine + 6f, FOREST_DOT_RADIUS * 2f + 8f)
    val room = (height - axisH - 4f).coerceAtLeast(rowH)
    val cap = max(1, (room / rowH).toInt())
    val kept = ranked.take(cap)
    var lo = 0f
    var hi = 0f
    kept.forEach { row ->
        lo = min(lo, min(row.low, row.g))
        hi = max(hi, max(row.high, row.g))
    }
    val span = (hi - lo).coerceAtLeast(0.2f)
    lo -= span * 0.08f
    hi += span * 0.08f
    val labelW = min(if (width < 150f) max(width * 0.42f, 44f) else width * 0.32f, 96f)
    val countW = if (width < 150f) 0f else min(72f, max(56f, width * 0.24f))
    val plotLeft = labelW + 4f
    val plotRight = (width - countW - 4f).coerceAtLeast(plotLeft + 24f)
    fun xOf(value: Float): Float = scale(value, lo, hi, plotLeft, plotRight)
    val marks = kept.mapIndexed { index, row ->
        val y = 4f + rowH * index + rowH / 2f
        val label = MarkRect(0f, y - labelLine / 2f, labelW, y + labelLine / 2f)
        val count = if (countW <= 0f) {
            MarkRect(0f, 0f, 0f, 0f)
        } else {
            MarkRect(width - countW, y - labelLine / 2f, width, y + labelLine / 2f)
        }
        ForestRowMark(
            exposure = row.exposure,
            nText = "n ${row.nWith}·${row.nWithout}",
            g = row.g,
            low = row.low,
            high = row.high,
            hollow = row.n < 5,
            y = y,
            label = label,
            count = count,
            xLow = xOf(row.low),
            xHigh = xOf(row.high),
            xDot = xOf(row.g),
        )
    }
    val less = TextMark("less", plotLeft, height, 1, true, true, MarkRect(plotLeft, height - axisH, plotLeft + 36f, height))
    val moreBox = MarkRect(plotRight - 40f, height - axisH, plotRight, height)
    val more = TextMark("more", plotRight, height, 1, true, false, moreBox)
    val showEnds = height - (marks.last().y + FOREST_DOT_RADIUS) >= axisH && !less.box.intersects(more.box)
    return ForestLayout(
        false,
        early,
        plotLeft,
        plotRight,
        xOf(0f),
        marks,
        if (showEnds) less else null,
        if (showEnds) more else null,
    )
}

data class ForestInput(
    val exposure: String,
    val g: Float,
    val low: Float,
    val high: Float,
    val n: Int,
    val nWith: Int,
    val nWithout: Int,
)
