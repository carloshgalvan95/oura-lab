package lab.oura.app.chart

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

const val LAG_MIN_N = 5

data class LagInput(
    val predictor: String,
    val outcome: String,
    val lag: Int,
    val n: Int,
    val rho: Float?,
    val early: Boolean,
)

data class LagStone(
    val cx: Float,
    val cy: Float,
    val rx: Float,
    val ry: Float,
    val positive: Boolean,
    val hollow: Boolean,
    val rho: Float,
)

data class LagWell(
    val box: MarkRect,
    val cell: LagInput?,
    val stone: LagStone?,
    val nText: String?,
)

data class LagLabel(
    val text: String,
    val box: MarkRect,
    val strong: Boolean,
    val ink3: Boolean = false,
    val control: Boolean = false,
)

enum class LagVariant {
    ONE_BY_ONE,
    TWO_BY_ONE,
    TWO_BY_TWO,
    FULL_STRIP,
    MATRIX,
}

data class LagMapLayout(
    val empty: Boolean,
    val variant: LagVariant,
    val wells: List<LagWell>,
    val labels: List<LagLabel>,
    val key: Boolean,
    val swatch: MarkRect?,
    val selectedLag: Int,
)

private val PREDICTORS = linkedMapOf(
    "steps" to "Steps",
    "active_min" to "Active time",
    "sed_min" to "Sedentary",
    "stress_high_min" to "Stress",
    "recovery_high_min" to "Recovery",
    "stress_bal" to "Balance",
    "nap_h" to "Naps",
    "bed_min" to "Bedtime",
    "fatigue_index" to "Fatigue",
)

private val OUTCOMES = linkedMapOf(
    "hrv" to "HRV",
    "rhr_min" to "Rest HR",
    "temp" to "Temp",
    "readiness" to "Readiness",
    "lat_min" to "Latency",
    "night_h" to "Sleep",
    "stress_high_min" to "Stress",
)

private val LAG_WORDS = mapOf(0 to "same day", 1 to "next day", 2 to "2 days later")

internal val LAG_CONTROL_WORDS = listOf("same day", "next day", "2 days later")

/** Bottom of the drawn chart, including the key when it sits under the grid. */
internal fun lagBodyHeight(model: LagMapLayout): Float {
    val marks = maxOf(
        model.wells.maxOfOrNull { it.box.bottom } ?: 0f,
        model.labels.maxOfOrNull { it.box.bottom } ?: 0f,
    )
    val under = model.key && model.variant != LagVariant.TWO_BY_ONE
    return marks + if (under) 40f else 8f
}

fun lagLabel(id: String, outcomes: Boolean): String {
    val table = if (outcomes) OUTCOMES else PREDICTORS
    return table[id] ?: id.replace("_", " ").replaceFirstChar { it.uppercase() }
}

/** A snapshot label wins. The local table is the fallback. */
fun lagDisplay(id: String, outcomes: Boolean, names: Map<String, String> = emptyMap()): String {
    val custom = names[id]
    if (!custom.isNullOrBlank()) return custom
    return lagLabel(id, outcomes)
}

fun fitLagLabel(text: String, avail: Float, fontSize: Float): String {
    val cap = max(1, (avail / (0.56f * fontSize)).toInt())
    if (text.length <= cap) return text
    return text.take(max(1, cap - 1)).trimEnd() + "\u2026"
}

fun lagRankKey(cell: LagInput): List<Comparable<*>> {
    val rho = cell.rho
    return listOf(
        rho == null,
        cell.n < LAG_MIN_N,
        if (rho != null) -kotlin.math.round(abs(rho) * 100f) / 100f else 0f,
        -cell.n,
        cell.lag,
        cell.predictor,
        cell.outcome,
    )
}

fun lagPairs(cells: List<LagInput>, k: Int): List<Pair<String, String>> {
    val seen = linkedSetOf<Pair<String, String>>()
    cells.sortedWith(lagComparator()).forEach { cell ->
        if (seen.size < k) seen.add(cell.predictor to cell.outcome)
    }
    return seen.toList()
}

fun stoneRadii(rho: Float, n: Int, inner: Float, pebble: Float, floorDiameter: Float): Pair<Float, Float> {
    val rMax = inner / (2f * sqrt(2f))
    var radius = max(pebble / 2f, rMax * sqrt(min(abs(rho), 1f)))
    if (n < LAG_MIN_N) radius = max(radius, floorDiameter / 2f)
    return if (rho >= 0f) radius to radius else radius * sqrt(2f) to radius / sqrt(2f)
}

fun layoutLagMap(
    cells: List<LagInput>,
    width: Float,
    height: Float,
    variant: LagVariant,
    fontSize: Float = 11f,
    labelLine: Float = 16f,
    well: Float = 24f,
    gap: Float = 4f,
    pebble: Float = 4f,
    inset: Float = 2f,
    floorDiameter: Float = 8f,
    names: Map<String, String> = emptyMap(),
): LagMapLayout {
    val withRho = cells.filter { it.rho != null }
    if (cells.isEmpty() || withRho.isEmpty() || width <= 0f || height <= 0f) {
        return LagMapLayout(true, variant, emptyList(), emptyList(), false, null, 0)
    }
    val top = cells.sortedWith(lagComparator()).first()
    val selected = top.lag
    return when (variant) {
        LagVariant.ONE_BY_ONE -> layoutStripOne(cells, width, height, fontSize, labelLine, well, gap, pebble, inset, floorDiameter, names)
        LagVariant.MATRIX -> layoutMatrix(cells, width, height, selected, fontSize, labelLine, pebble, inset, floorDiameter, names)
        else -> {
            val rows = when (variant) {
                LagVariant.TWO_BY_ONE -> 2
                LagVariant.TWO_BY_TWO -> 7
                else -> 12
            }
            val side = if (variant == LagVariant.TWO_BY_ONE) 96f else 0f
            layoutStrip(cells, width, height, rows, well, gap, side, fontSize, labelLine, pebble, inset, floorDiameter, variant, names)
        }
    }
}

fun lagVariant(footprint: ColumnsFootprint, width: Float, height: Float): LagVariant = when {
    footprint == ColumnsFootprint.ONE_BY_ONE -> LagVariant.ONE_BY_ONE
    footprint == ColumnsFootprint.DETAIL && width >= 480f -> LagVariant.MATRIX
    footprint == ColumnsFootprint.DETAIL -> LagVariant.FULL_STRIP
    height >= 480f -> LagVariant.MATRIX
    height >= 200f && width >= 250f -> LagVariant.TWO_BY_TWO
    width >= 360f && height >= 140f -> LagVariant.FULL_STRIP
    else -> LagVariant.TWO_BY_ONE
}

private fun layoutStripOne(
    cells: List<LagInput>,
    width: Float,
    height: Float,
    fontSize: Float,
    labelLine: Float,
    well: Float,
    gap: Float,
    pebble: Float,
    inset: Float,
    floorDiameter: Float,
    names: Map<String, String>,
): LagMapLayout {
    val pairs = lagPairs(cells, 3)
    val best = linkedMapOf<Pair<String, String>, LagInput>()
    cells.sortedWith(lagComparator()).forEach { cell -> best.putIfAbsent(cell.predictor to cell.outcome, cell) }
    val wells = pairs.mapIndexed { index, pair ->
        val box = MarkRect(index * (well + gap), 0f, index * (well + gap) + well, well)
        wellOf(box, best[pair], pebble, inset, floorDiameter, showN = false)
    }
    val labels = mutableListOf<LagLabel>()
    if (pairs.isNotEmpty()) {
        val cell = best.getValue(pairs.first())
        val pair = fitLagLabel("${lagDisplay(cell.predictor, false, names)} · ${lagDisplay(cell.outcome, true, names)}", width, fontSize)
        labels.add(LagLabel(pair, MarkRect(0f, well + 2f, width, well + 2f + labelLine), true))
        val words = LAG_WORDS[cell.lag] ?: "${cell.lag} days later"
        val wordsBox = MarkRect(0f, well + 2f + labelLine, width * 0.62f, well + 2f + labelLine * 2f)
        if (wordsBox.bottom <= height) labels.add(LagLabel(words, wordsBox, false, true))
    }
    val swatchTop = (labels.maxOfOrNull { it.box.bottom } ?: well) + 4f
    val swatch = if (swatchTop + 8f <= height) MarkRect(0f, swatchTop, 12f, swatchTop + 8f) else null
    return LagMapLayout(false, LagVariant.ONE_BY_ONE, wells, labels, false, swatch, pairs.firstOrNull()?.let { best[it]?.lag } ?: 0)
}

private fun layoutStrip(
    cells: List<LagInput>,
    width: Float,
    height: Float,
    rows: Int,
    well: Float,
    gap: Float,
    side: Float,
    fontSize: Float,
    labelLine: Float,
    pebble: Float,
    inset: Float,
    floorDiameter: Float,
    variant: LagVariant,
    names: Map<String, String>,
): LagMapLayout {
    val pairs = lagPairs(cells, rows)
    val by = cells.associateBy { Triple(it.predictor, it.outcome, it.lag) }
    val lags = listOf(0, 1, 2)
    val gridW = lags.size * well + (lags.size - 1) * gap
    val head = labelLine
    val right = side
    val wordW = if (side > 0f) 16f else 72f
    val gx = if (side > 0f) {
        width - right - gridW - 16f
    } else {
        width - gridW - 8f - wordW
    }.coerceAtLeast(40f)
    val wells = mutableListOf<LagWell>()
    val labels = mutableListOf<LagLabel>()
    lags.forEachIndexed { index, lag ->
        val x = gx + index * (well + gap)
        labels.add(LagLabel("$lag", MarkRect(x, 0f, x + well, head), false, true))
    }
    labels.add(LagLabel(if (side > 0f) "d" else "days later", MarkRect(gx + gridW + 4f, 0f, width, head), false, true))
    pairs.forEachIndexed { index, (predictor, outcome) ->
        val y = head + 4f + index * (well + gap)
        val strong = index == 0
        val predictorName = lagDisplay(predictor, false, names)
        val outcomeName = lagDisplay(outcome, true, names)
        val full = "$predictorName · $outcomeName"
        val labelW = gx - 8f
        val mid = y + well / 2f
        if (fitLagLabel(full, labelW, fontSize) == full || well < 24f) {
            labels.add(LagLabel(fitLagLabel(full, labelW, fontSize), MarkRect(0f, mid - labelLine / 2f, labelW, mid + labelLine / 2f), strong))
        } else {
            val line = min(labelLine, well / 2f + gap / 2f)
            labels.add(LagLabel(fitLagLabel(predictorName, labelW, fontSize), MarkRect(0f, y, labelW, y + line), strong))
            labels.add(LagLabel(fitLagLabel(outcomeName, labelW, fontSize), MarkRect(0f, y + line, labelW, y + line * 2f), false, true))
        }
        lags.forEachIndexed { column, lag ->
            val cell = by[Triple(predictor, outcome, lag)]
            val x = gx + column * (well + gap)
            if (cell != null) {
                wells.add(wellOf(MarkRect(x, y, x + well, y + well), cell, pebble, inset, floorDiameter, false))
            }
        }
    }
    return LagMapLayout(false, variant, wells, labels, true, null, lagRankKey(cells.sortedWith(lagComparator()).first()).let { cells.sortedWith(lagComparator()).first().lag })
}

private fun layoutMatrix(
    cells: List<LagInput>,
    width: Float,
    height: Float,
    lag: Int,
    fontSize: Float,
    labelLine: Float,
    pebble: Float,
    inset: Float,
    floorDiameter: Float,
    names: Map<String, String>,
): LagMapLayout {
    val at = cells.filter { it.lag == lag }
    val preds = PREDICTORS.keys.filter { key -> at.any { it.predictor == key } }.ifEmpty {
        at.map { it.predictor }.distinct()
    }
    val outs = OUTCOMES.keys.filter { key -> at.any { it.outcome == key } }.ifEmpty {
        at.map { it.outcome }.distinct()
    }
    val by = at.associateBy { it.predictor to it.outcome }
    val well = 32f
    val pillH = labelLine + 8f
    val controlH = pillH + 8f
    val labelW = 112f
    val pitch = max(48f, min(80f, (width - labelW) / max(1, outs.size)))
    val wells = mutableListOf<LagWell>()
    val labels = mutableListOf<LagLabel>()
    val segW = 112f
    LAG_CONTROL_WORDS.forEachIndexed { index, word ->
        val wordLag = index
        val x = index * segW
        labels.add(LagLabel(word, MarkRect(x, 0f, x + segW, pillH), wordLag == lag, control = true))
    }
    outs.forEachIndexed { index, outcome ->
        val cx = labelW + index * pitch
        labels.add(LagLabel(fitLagLabel(lagDisplay(outcome, true, names), pitch - 4f, fontSize), MarkRect(cx, controlH, cx + pitch, controlH + labelLine), false, true))
    }
    preds.forEachIndexed { row, predictor ->
        val y = controlH + labelLine + 8f + row * (well + 4f)
        labels.add(LagLabel(fitLagLabel(lagDisplay(predictor, false, names), labelW - 8f, fontSize), MarkRect(0f, y, labelW - 8f, y + labelLine), false))
        outs.forEachIndexed { column, outcome ->
            val cell = by[predictor to outcome]
            if (cell != null) {
                val x = labelW + column * pitch + (pitch - well) / 2f
                wells.add(wellOf(MarkRect(x, y, x + well, y + well), cell, pebble, inset, floorDiameter, showN = cell.rho == null))
            }
        }
    }
    return LagMapLayout(false, LagVariant.MATRIX, wells, labels, true, null, lag)
}

private fun wellOf(
    box: MarkRect,
    cell: LagInput?,
    pebble: Float,
    inset: Float,
    floorDiameter: Float,
    showN: Boolean,
): LagWell {
    if (cell?.rho == null) {
        return LagWell(box, cell, null, if (showN && cell != null) "n ${cell.n}" else null)
    }
    val inner = box.right - box.left - 2f * inset
    val (rx, ry) = stoneRadii(cell.rho, cell.n, inner, pebble, floorDiameter)
    val stone = LagStone(
        (box.left + box.right) / 2f,
        (box.top + box.bottom) / 2f,
        rx,
        ry,
        cell.rho >= 0f,
        cell.n < LAG_MIN_N,
        cell.rho,
    )
    return LagWell(box, cell, stone, null)
}

internal fun lagComparatorPublic(): Comparator<LagInput> = lagComparator()

private fun lagComparator(): Comparator<LagInput> = Comparator { left, right ->
    val a = lagRankKey(left)
    val b = lagRankKey(right)
    for (index in a.indices) {
        @Suppress("UNCHECKED_CAST")
        val order = (a[index] as Comparable<Any>).compareTo(b[index] as Any)
        if (order != 0) return@Comparator order
    }
    0
}
