package lab.oura.app.chart

import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.temporal.ChronoUnit
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import lab.oura.app.snapshot.ChartBlock
import lab.oura.design.OuraLabPlotAspect
import lab.oura.design.OuraLabSize
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** Hold band from docs/chart_spec.md. At or above the top is recover, at or below the bottom is push. */
const val ZONE_HOLD_LOW = -0.5f
const val ZONE_HOLD_HIGH = 0.75f

enum class DetailCanvas {
    PHONE,
    COVER,
    PORTRAIT,
    LANDSCAPE,
}

data class DetailMetrics(
    val margin: Float,
    val gutter: Float,
    val contentWidth: Float,
    val plotAspect: Float,
    val tickCount: Int,
    val controlInTopBar: Boolean,
)

fun detailMetrics(canvas: DetailCanvas): DetailMetrics = when (canvas) {
    DetailCanvas.PHONE -> DetailMetrics(20f, 16f, 353f, OuraLabPlotAspect.DetailCompact, 3, false)
    DetailCanvas.COVER -> DetailMetrics(20f, 16f, 435f, OuraLabPlotAspect.DetailCompact, 3, false)
    DetailCanvas.PORTRAIT -> DetailMetrics(24f, 16f, 656f, OuraLabPlotAspect.DetailMedium, 5, true)
    DetailCanvas.LANDSCAPE -> DetailMetrics(0f, 16f, 419f, OuraLabPlotAspect.DetailExpanded, 5, false)
}

fun detailCanvas(widthDp: Int): DetailCanvas = when {
    widthDp >= 840 -> DetailCanvas.LANDSCAPE
    widthDp >= 600 -> DetailCanvas.PORTRAIT
    widthDp >= 450 -> DetailCanvas.COVER
    else -> DetailCanvas.PHONE
}

/** Plot body height: width / aspect, plus the callout lane and the axis band. */
fun detailPlotHeight(bodyWidth: Float, aspect: Float): Float {
    val lane = OuraLabSpace.S3xl.value
    val axis = OuraLabSpace.Xl.value
    return bodyWidth / aspect + lane + axis
}

fun detailRangeCount(range: String, available: Int): Int = when (range) {
    "1 wk" -> min(7, available)
    "3 mo" -> min(90, available)
    else -> min(28, available)
}

/** `3 mo` is shown only when the block in hand has 60 or more days. */
fun rangeChoices(dayCount: Int): List<String> =
    if (dayCount >= 60) listOf("1 wk", "1 mo", "3 mo") else listOf("1 wk", "1 mo")

/** Columns fold into weekly means when a night would be thinner than space.xs. */
fun columnsNeedWeeklyFold(nights: Int, plotWidth: Float): Boolean {
    if (nights <= 0) return false
    return plotWidth / nights < OuraLabSpace.Xs.value
}

/** Stacked columns, not built here, fold below size.column-min. */
fun stackedNeedsWeeklyFold(nights: Int, plotWidth: Float): Boolean {
    if (nights <= 0) return false
    return plotWidth / nights < OuraLabSize.ColumnMin.value
}

fun zoneName(value: Float): String = when {
    value >= ZONE_HOLD_HIGH -> "recover"
    value <= ZONE_HOLD_LOW -> "push"
    else -> "hold"
}

data class ZoneCounts(val recover: Int, val hold: Int, val push: Int)

fun countZones(values: List<Float?>, modes: List<String?> = emptyList()): ZoneCounts {
    var recover = 0
    var hold = 0
    var push = 0
    if (modes.size == values.size && modes.isNotEmpty()) {
        modes.forEach { mode ->
            when (mode) {
                "recover" -> recover += 1
                "push" -> push += 1
                "hold" -> hold += 1
            }
        }
        return ZoneCounts(recover, hold, push)
    }
    values.forEach { value ->
        if (value == null) return@forEach
        when (zoneName(value)) {
            "recover" -> recover += 1
            "push" -> push += 1
            else -> hold += 1
        }
    }
    return ZoneCounts(recover, hold, push)
}

/** Server hold edges when both are present and ordered. Otherwise the fixed band. */
fun holdBand(low: Float?, high: Float?): Pair<Float, Float> {
    if (low != null && high != null && low < high) return low to high
    return ZONE_HOLD_LOW to ZONE_HOLD_HIGH
}

/** Non-hero base band. Absent, or unordered, draws nothing. */
fun baseBand(low: Float?, high: Float?): Pair<Float, Float>? {
    if (low == null || high == null || low >= high) return null
    return low to high
}

data class NightPlace(val low: Float, val high: Float, val last: Float)

/** Lowest, highest, and last present night. Hidden below 5 present nights. */
fun lastNightPlace(values: List<Float?>): NightPlace? {
    val present = values.filterNotNull()
    if (present.size < 5) return null
    return NightPlace(present.min(), present.max(), present.last())
}

/** Derived tiles use the window the keys were computed for, and stay hidden on a shorter range. */
fun showsDerivedWindow(shown: Int, window: Int): Boolean = window > 0 && shown == window

/** Index 0 is Monday. A count below 2 is hollow. Saturday and Sunday are hatched. */
fun weekdayStyle(index: Int, count: Int): String = when {
    count < 2 -> "hollow"
    index >= 5 -> "hatched"
    else -> "filled"
}

/**
 * Signed scale around zero. The top is the largest present value, never a fixed 100.
 */
fun plotDomain(values: List<Float?>, includeZero: Boolean, edges: List<Float> = emptyList()): Pair<Float, Float> {
    val present = values.filterNotNull() + edges
    var lo = present.minOrNull() ?: 0f
    var hi = present.maxOrNull() ?: 0f
    if (includeZero) {
        lo = min(lo, 0f)
        hi = max(hi, 0f)
    }
    return lo to hi
}

/** Weekly slope through one point. At the anchor index the result is the anchor value. */
fun scatterAnchorY(index: Float, anchorIndex: Float, anchorKg: Float, weeklySlope: Float): Float =
    anchorKg + (index - anchorIndex) * (weeklySlope / 7f)

data class DetailTick(val index: Int, val label: String, val x: Float)

/** Last tick is the word. A middle tick within space.s of a neighbour is dropped. */
fun detailTicks(count: Int, slots: Int, plotLeft: Float, plotRight: Float, lastWord: String): List<DetailTick> {
    if (count <= 0 || slots <= 0) return emptyList()
    val wanted = (0 until slots).map { slot ->
        if (slots == 1) count - 1 else (slot * (count - 1)) / (slots - 1)
    }.distinct()
    val span = max(plotRight - plotLeft, 1f)
    fun xOf(index: Int): Float = plotLeft + span * index / max(count - 1, 1)
    val gap = OuraLabSpace.S.value
    val kept = mutableListOf<Int>()
    wanted.forEach { index ->
        val previous = kept.lastOrNull()
        if (previous == null || xOf(index) - xOf(previous) >= gap || index == count - 1) {
            if (previous != null && index == count - 1 && xOf(index) - xOf(previous) < gap) {
                kept.removeAt(kept.lastIndex)
            }
            kept.add(index)
        }
    }
    return kept.map { index ->
        val label = if (index == count - 1) lastWord else "n${index + 1}"
        DetailTick(index, label, xOf(index))
    }
}

fun weeklyMeans(values: List<Float?>): List<Float?> {
    if (values.isEmpty()) return emptyList()
    return values.chunked(7).map { week ->
        val present = week.filterNotNull()
        if (present.isEmpty()) null else present.sum() / present.size
    }
}

/** A detail this part can open. */
fun detailReady(type: String): Boolean = type == "line" || type == "columns" ||
    type == "scatter" || type == "stacked" || type == "bars" || type == "heatmap"

data class LagSlotView(val word: String, val paired: Boolean, val rho: Float?, val n: Int)

fun strongestLagPair(cells: List<lab.oura.app.snapshot.LagCell>): Pair<String, String>? {
    val best = cells.filter { it.rho != null }.maxByOrNull { abs(it.rho ?: 0f) } ?: return null
    return best.predictor to best.outcome
}

fun lagWord(lag: Int): String = when (lag) {
    0 -> "same day"
    1 -> "next day"
    2 -> "2 days later"
    else -> "$lag days later"
}

/** The steps/hrv cell at lag 1, the reference the detail goldens force. */
fun lagReferenceIndex(cells: List<lab.oura.app.snapshot.LagCell>): Int {
    val at = cells.indexOfFirst { it.predictor == "steps" && it.outcome == "hrv" && it.lag == 1 }
    return if (at < 0) 0 else at
}

/** Callout for one lag cell. A missing rho has no reading. */
fun lagReadout(cell: lab.oura.app.snapshot.LagCell): String? {
    val rho = cell.rho ?: return null
    return lagCallout(lagWord(cell.lag), rho, cell.n)
}

/**
 * The well under a tap, in the same dp space as [LagWell.box].
 * Returns the index of that cell in [cells], or null when the tap misses a reading.
 */
fun lagHitIndex(
    cells: List<lab.oura.app.snapshot.LagCell>,
    wells: List<LagWell>,
    x: Float,
    y: Float,
): Int? {
    val well = wells.firstOrNull { hit ->
        x >= hit.box.left && x < hit.box.right && y >= hit.box.top && y < hit.box.bottom
    } ?: return null
    val tapped = well.cell ?: return null
    if (tapped.rho == null) return null
    val index = cells.indexOfFirst {
        it.predictor == tapped.predictor && it.outcome == tapped.outcome && it.lag == tapped.lag
    }
    return if (index < 0) null else index
}

fun lagSlots(
    cells: List<lab.oura.app.snapshot.LagCell>,
    predictor: String,
    outcome: String,
): List<LagSlotView> {
    return (0..2).map { lag ->
        val cell = cells.find { it.predictor == predictor && it.outcome == outcome && it.lag == lag }
        LagSlotView(lagWord(lag), cell != null, cell?.rho, cell?.n ?: 0)
    }
}

/** Phone and cover show 7 nights. Wider details show 28 while each column stays at least size.column-min. */
fun stackedDetailNights(canvas: DetailCanvas, nights: Int, plotWidth: Float): Int {
    if (nights <= 0) return 0
    val cap = if (canvas == DetailCanvas.PHONE || canvas == DetailCanvas.COVER) {
        min(7, nights)
    } else {
        min(28, nights)
    }
    if (plotWidth / cap >= OuraLabSize.ColumnMin.value) return cap
    return ((nights + 6) / 7).coerceAtLeast(1)
}

data class InkBox(
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float,
)

/** Distance between two boxes. Zero when they overlap. */
fun separation(first: InkBox, second: InkBox): Float {
    val gapX = when {
        first.right <= second.left -> second.left - first.right
        second.right <= first.left -> first.left - second.right
        else -> 0f
    }
    val gapY = when {
        first.bottom <= second.top -> second.top - first.bottom
        second.bottom <= first.top -> first.top - second.bottom
        else -> 0f
    }
    val overlapX = first.left < second.right && second.left < first.right
    val overlapY = first.top < second.bottom && second.top < first.bottom
    return when {
        overlapX && overlapY -> 0f
        overlapX -> gapY
        overlapY -> gapX
        else -> max(gapX, gapY)
    }
}

/**
 * Keep a zone word off the axis label. The anchor is used when it is already clear.
 * Otherwise the word moves up until the gap holds.
 */
fun placeZoneWord(
    anchorX: Float,
    anchorY: Float,
    textWidth: Float,
    textHeight: Float,
    plotTop: Float,
    plotBottom: Float,
    avoid: List<InkBox>,
    gap: Float,
): InkBox {
    fun boxAt(top: Float): InkBox {
        val clamped = top.coerceIn(plotTop, (plotBottom - textHeight).coerceAtLeast(plotTop))
        return InkBox(anchorX, clamped, anchorX + textWidth, clamped + textHeight)
    }
    var box = boxAt(anchorY)
    repeat(6) {
        val blocker = avoid.filter { separation(box, it) < gap }.minByOrNull { it.top } ?: return box
        box = boxAt(blocker.top - gap - textHeight)
    }
    return box
}

/**
 * Keep the last-value label. The preferred box is kept when it clears every mark.
 * Otherwise the label steps up, then left, until it does.
 */
data class SlopeMark(
    val lowX: Float,
    val highX: Float,
    val zeroX: Float,
    val y: Float,
)

/** Gap between a forest interval and its n label, and between a caption and its pebbles. */
fun detailLabelGap(): Float = OuraLabSpace.S.value

/** Height of the forest rows plus the axis line, without the tile padding. */
fun forestContentHeight(headings: Int, rows: Int, extra: Float = 0f): Float =
    headings * 18f + rows * 24f + extra + 20f

/** Tile height that hugs [forestContentHeight] plus the tile padding on both sides. */
fun forestTileHeight(headings: Int, rows: Int, extra: Float = 0f): Float =
    forestContentHeight(headings, rows, extra) + OuraLabSpace.TilePadding.value * 2f

/** Height a row gains when its label wraps: the lines it needs beyond the 24 dp row. */
fun forestRowExtra(lines: Int, lineHeight: Float): Float = (lines * lineHeight - 24f).coerceAtLeast(0f)

/** One entry per outcome that has a name to show: the key the rows carry, then the label. */
fun forestOutcomeOptions(groups: List<Pair<String, List<lab.oura.app.snapshot.ForestTest>>>): List<Pair<String, String>> =
    groups.map { (outcome, rows) -> outcome to forestOutcomeLabel(rows, outcome) }
        .filter { it.second.isNotBlank() }
        .distinctBy { it.second }

/** A choice of one outcome only exists when there are at least two to choose between. */
fun showsOutcomePill(options: List<Pair<String, String>>): Boolean = options.size >= 2

/** How much of a tile is unused once the content and padding are placed. */
fun tileSlack(tileHeight: Float, contentHeight: Float, padding: Float): Float =
    tileHeight - contentHeight - padding

/** Left edge of an n label that must clear the interval end. */
fun forestCountLeft(intervalRight: Float): Float = intervalRight + detailLabelGap()

data class TileOrigin(val left: Float, val top: Float, val right: Float, val bottom: Float)

data class BloomFrame(
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float,
    val radius: Float,
)

/** Clip of a detail opening from the tapped tile. Progress 0 is the tile. Progress 1 fills the screen. */
fun bloomClip(
    origin: TileOrigin,
    fullWidth: Float,
    fullHeight: Float,
    progress: Float,
    tileRadius: Float,
): BloomFrame {
    val t = progress.coerceIn(0f, 1f)
    fun lerp(start: Float, end: Float): Float = start + (end - start) * t
    return BloomFrame(
        left = lerp(origin.left, 0f),
        top = lerp(origin.top, 0f),
        right = lerp(origin.right, fullWidth),
        bottom = lerp(origin.bottom, fullHeight),
        radius = lerp(tileRadius, 0f),
    )
}

/** How far the incoming landscape pane sits above its rest position. */
fun paneRise(progress: Float): Float = OuraLabSpace.Xs.value * (1f - progress.coerceIn(0f, 1f))

/** Horizontal gap between a selected forest row ring and its labels. */
fun forestSelectionPad(): Float = OuraLabSpace.S.value

/** Chart body width inside the detail tile at a screen width. */
fun forestBodyWidth(widthDp: Int): Float {
    val metrics = detailMetrics(detailCanvas(widthDp))
    return (metrics.contentWidth - OuraLabSpace.TilePadding.value * 2f).coerceAtLeast(80f)
}

data class ForestSelectionChrome(
    val leftStroke: InkBox,
    val rightStroke: InkBox,
    val label: InkBox,
    val count: InkBox,
)

/**
 * The selected forest row. The ring is the stroke at the row edge.
 * The habit label and the n text sit inside it by [forestSelectionPad].
 */
fun forestSelectionChrome(
    rowWidth: Float,
    labelWidth: Float,
    countWidth: Float,
    rowTop: Float = 0f,
    rowHeight: Float = OuraLabSpace.Xl.value,
): ForestSelectionChrome {
    val pad = forestSelectionPad()
    val stroke = OuraLabStroke.DataSecondary.value
    val bottom = rowTop + rowHeight
    return ForestSelectionChrome(
        leftStroke = InkBox(0f, rowTop, stroke, bottom),
        rightStroke = InkBox(rowWidth - stroke, rowTop, rowWidth, bottom),
        label = InkBox(pad, rowTop, pad + labelWidth, bottom),
        count = InkBox(rowWidth - pad - countWidth, rowTop, rowWidth - pad, bottom),
    )
}

/** Top of a pebble row that must clear the caption above it. */
fun pebbleRowTop(labelBottom: Float): Float = labelBottom + detailLabelGap()

/** "+0.028 kg/wk" from a weekly slope. */
fun formatWeeklySlope(value: Float): String {
    val digits = String.format(java.util.Locale.US, "%.3f", kotlin.math.abs(value)).trimEnd('0').trimEnd('.')
    val signed = if (value > 0f) "+$digits" else if (value < 0f) "-$digits" else digits
    return "$signed kg/wk"
}

/** Place a weekly-slope interval on a zero line. The ends stay inside the width. */
fun layoutSlope(low: Float, high: Float, width: Float): SlopeMark {
    val span = max(max(abs(low), abs(high)), 0.05f) * 1.4f
    fun xOf(value: Float): Float = width / 2f + value / span * (width / 2f - 28f)
    return SlopeMark(
        lowX = xOf(low).coerceIn(28f, width - 28f),
        highX = xOf(high).coerceIn(28f, width - 28f),
        zeroX = width / 2f,
        y = 28f,
    )
}

fun nudgeClear(
    preferred: InkBox,
    bounds: InkBox,
    blocked: List<InkBox>,
    gap: Float,
): InkBox {
    val width = preferred.right - preferred.left
    val height = preferred.bottom - preferred.top
    fun fits(box: InkBox): Boolean {
        val inside = box.left >= bounds.left && box.top >= bounds.top &&
            box.right <= bounds.right && box.bottom <= bounds.bottom
        return inside && blocked.all { separation(box, it) >= gap }
    }
    if (fits(preferred)) return preferred
    var top = preferred.top
    val left = preferred.left.coerceIn(bounds.left, (bounds.right - width).coerceAtLeast(bounds.left))
    while (top >= bounds.top) {
        val box = InkBox(left, top, left + width, top + height)
        if (fits(box)) return box
        top -= gap
    }
    val shifted = (preferred.left - width - gap).coerceAtLeast(bounds.left)
    top = bounds.top
    while (top + height <= bounds.bottom) {
        val box = InkBox(shifted, top, shifted + width, top + height)
        if (fits(box)) return box
        top += gap
    }
    return preferred
}

/** Index the reference sheets use for a normal-state callout. */
fun referenceReadoutIndex(type: String, count: Int): Int {
    if (count <= 0) return 0
    val fromEnd = when (type) {
        "columns" -> 5
        "stacked" -> 3
        else -> 8
    }
    return (count - fromEnd).coerceIn(0, count - 1)
}

/** Last present scatter point, skipping the last four present points. */
fun scatterReadoutIndex(values: List<Float?>): Int {
    val present = values.mapIndexedNotNull { index, value -> if (value != null) index else null }
    if (present.isEmpty()) return 0
    val kept = if (present.size > 4) present.dropLast(4) else present
    return kept.last()
}

fun snapToIndex(x: Float, count: Int, left: Float, right: Float): Int {
    if (count <= 1) return 0
    val span = (right - left).coerceAtLeast(1f)
    val t = ((x - left) / span).coerceIn(0f, 1f)
    return (t * (count - 1)).roundToInt()
}

fun calloutLeft(center: Float, width: Float, left: Float, right: Float): Float {
    val raw = center - width / 2f
    return raw.coerceIn(left, (right - width).coerceAtLeast(left))
}

fun markCenter(index: Int, count: Int, left: Float, right: Float): Float {
    if (count <= 1) return (left + right) / 2f
    return left + (right - left) * index / (count - 1f)
}

private fun signedMark(value: Float): String {
    val text = formatMark(value)
    return if (value > 0f && !text.startsWith("+")) "+$text" else text
}

/** True when the detail line is the server series, the same test the chart uses. */
fun drawsEwma(index: List<Float?>, ewma: List<Float?>): Boolean =
    ewma.size == index.size && ewma.any { it != null }

/** Italic note under a detail. The line sentence matches the series that is drawn. */
fun detailNote(hero: Boolean, block: ChartBlock): String = when {
    hero -> "Zones are fixed bands of the index: at or above 0.75 recover, at or below -0.5 push."
    block.type == "columns" -> "Above zero: more recovery minutes than stress minutes that day."
    block.type == "scatter" -> slopeNote(
        anchored = block.anchorDay != null && block.anchorKg != null,
        level = block.ciLevel,
    )
    block.type == "stacked" && block.total.isEmpty() ->
        "Each column is one night split into four bands. The contract has no total, so none is shown."
    block.type == "stacked" -> "Each column is one night split into four bands."
    block.type == "bars" -> forestNote(block.ciLevel)
    block.type == "heatmap" -> "Together: both were higher on the same pairs of days. Stone size is strength. Not a cause."
    drawsEwma(block.index, block.ewma) -> "Dots are single nights. The line is a smoothed average."
    else -> "Dots are single nights. The line is the 7-night mean."
}

fun lineCallout(day: String, value: Float?, mean: Float?, smoothed: Boolean = false): String {
    if (value == null) return "$day · no reading"
    val word = if (smoothed) "smoothed" else "7-night mean"
    val meanText = mean?.let { " · $word ${signedMark(it)}" }.orEmpty()
    return "$day · ${signedMark(value)}$meanText"
}

/** Balance is a signed minute difference. Stress and recovery are minute counts. */
fun columnsMinuteCallout(day: String, balance: Float?, stress: Float?, recovery: Float?): String {
    if (balance == null && stress == null && recovery == null) return "$day · no reading"
    val net = balance?.let { " · ${signedMark(it)} min" }.orEmpty()
    val stressText = stress?.let { " · stress ${formatMark(it)} min" }.orEmpty()
    val recoveryText = recovery?.let { " · recovery ${formatMark(it)} min" }.orEmpty()
    return "$day$net$stressText$recoveryText"
}

fun columnsCallout(day: String, value: Float?): String {
    if (value == null) return "$day · no reading"
    return "$day · ${signedMark(value)} more recovery"
}

fun scatterCallout(day: String, kg: Float): String = "$day · ${formatMark(kg)} kg"

fun stackedCallout(day: String, bands: List<Pair<String, Float?>>): String {
    if (bands.all { it.second == null }) return "$day · no reading"
    val parts = bands.mapNotNull { (name, value) ->
        if (value == null) return@mapNotNull null
        val letter = name.lastOrNull()?.lowercaseChar() ?: return@mapNotNull null
        "$letter ${(value * 100f).roundToInt()}%"
    }
    return "$day · " + parts.joinToString(" · ")
}

fun forestCallout(
    g: Float,
    low: Float,
    high: Float,
    nWith: Int,
    nWithout: Int,
    level: Float? = null,
): String {
    val span = "${twoDecimals(low)} to ${twoDecimals(high)}"
    val interval = percentLevel(level)?.let { "$it $span" } ?: span
    return "${twoDecimals(g)} · $interval · n $nWith·$nWithout"
}

/** A level in (0, 1) prints as a percent. Anything else prints nothing. */
fun percentLevel(level: Float?): String? {
    if (level == null || level <= 0f || level >= 1f) return null
    return "${(level * 100f).roundToInt()}%"
}

fun forestNote(level: Float?): String {
    val interval = percentLevel(level)?.let { "the line is its $it interval" } ?: "the line is the interval"
    return "Associations, not causes. Each dot compares nights with and without a habit; $interval."
}

fun slopeNote(anchored: Boolean, level: Float?): String {
    val through = if (anchored) "the anchor" else "the mean of the points"
    val band = percentLevel(level)?.let { "The band is the $it interval of weekly slopes." }
        ?: "The band spans the likely weekly slopes."
    return "The line runs through $through. $band"
}

fun forestExposureLabel(row: lab.oura.app.snapshot.ForestTest): String =
    featureLabel(row.exposureLabel.ifBlank { row.exposure })

fun forestOutcomeLabel(rows: List<lab.oura.app.snapshot.ForestTest>, outcome: String): String =
    featureLabel(rows.firstOrNull()?.outcomeLabel?.ifBlank { outcome } ?: outcome)

/** Ramp order is bottom to top. Names that are absent keep their array position after it. */
fun orderSeries(series: List<lab.oura.app.snapshot.StackedSeries>, ramp: List<String>): List<lab.oura.app.snapshot.StackedSeries> {
    if (ramp.isEmpty()) return series
    val byName = series.associateBy { it.name }
    val ordered = ramp.mapNotNull { byName[it] }
    val rest = series.filter { it.name !in ramp }
    return ordered + rest
}

fun seriesDisplayName(series: lab.oura.app.snapshot.StackedSeries): String =
    series.label.ifBlank { series.name }

/** The hero title is the verdict. Other details use the block title, then the tile name. */
fun detailHeading(hero: Boolean, verdict: String, blockTitle: String, fallback: String): String =
    if (hero) verdict else blockTitle.ifBlank { fallback }

/** A caption that only repeats n is not drawn on the hero. Other captions stay. */
fun showsBlockCaption(hero: Boolean, caption: String, n: Int): Boolean {
    if (caption.isBlank()) return false
    if (!hero) return true
    return !captionRepeatsCount(caption, n)
}

fun captionRepeatsCount(caption: String, n: Int): Boolean {
    val numbers = Regex("""\d+""").findAll(caption).map { it.value }.toList()
    return numbers.isNotEmpty() && numbers.all { it == n.toString() }
}

data class BandShare(val label: String, val percent: Int)

data class RangeShareSegment(
    val label: String,
    val percent: Int,
    val left: Float,
    val width: Float,
    val text: String,
    val textLeft: Float,
)

/** One horizontal bar. Segment widths follow the percents and sum to the bar width. */
fun layoutRangeShare(
    shares: List<BandShare>,
    width: Float,
    textWidths: List<Float>,
): List<RangeShareSegment> {
    if (shares.isEmpty() || width <= 0f) return emptyList()
    var used = 0f
    val spans = shares.mapIndexed { index, share ->
        val span = if (index == shares.lastIndex) width - used else width * share.percent / 100f
        used += span
        span
    }
    val gap = 4f
    var cursor = 0f
    val marks = mutableListOf<RangeShareSegment>()
    shares.forEachIndexed { index, share ->
        val span = spans[index]
        val text = "${share.label} ${share.percent}%"
        val textWidth = textWidths.getOrElse(index) { 0f }
        var textLeft = cursor + (span - textWidth) / 2f
        val previous = marks.lastOrNull()
        if (previous != null) {
            val previousWidth = textWidths.getOrElse(marks.lastIndex) { 0f }
            val floor = previous.textLeft + previousWidth + gap
            if (textLeft < floor) textLeft = floor
        }
        val maxLeft = (width - textWidth).coerceAtLeast(0f)
        textLeft = textLeft.coerceIn(0f, maxLeft)
        marks.add(RangeShareSegment(share.label, share.percent, cursor, span, text, textLeft))
        cursor += span
    }
    return marks
}

/** Share of each band against total. Omitted when total is missing or fewer than 5 nights are present. */
fun rangeShares(
    series: List<lab.oura.app.snapshot.StackedSeries>,
    total: List<Float?>,
    ramp: List<String>,
): List<BandShare>? {
    val nights = total.indices.filter { total[it] != null }
    if (nights.size < 5) return null
    val denom = nights.sumOf { (total[it] ?: 0f).toDouble() }
    if (denom <= 0.0) return null
    return orderSeries(series, ramp).map { item ->
        val numer = nights.sumOf { (item.values.getOrNull(it) ?: 0f).toDouble() }
        BandShare(seriesDisplayName(item), ((numer / denom) * 100.0).roundToInt())
    }
}

/** Last present cumulative value, in signed minutes. */
fun cumulativeFigure(values: List<Float?>): String? {
    val last = values.lastOrNull { it != null } ?: return null
    return "${signedMark(last)} min"
}

fun cumulativeCrossesZero(values: List<Float?>): Boolean {
    val present = values.filterNotNull()
    return present.any { it < 0f } && present.any { it > 0f }
}

/** Whole hours since the stamp, and never less than 1. */
fun updatedHoursAgo(generatedAt: String, now: Instant): Int {
    val parsed = runCatching { OffsetDateTime.parse(generatedAt).toInstant() }.getOrNull() ?: return 1
    val seconds = Duration.between(parsed, now).seconds
    val whole = seconds / 3600
    return if (whole < 1) 1 else whole.toInt()
}

fun freshnessLabel(stale: Boolean, generatedAt: String?, now: Instant): String? {
    if (!stale) return null
    if (generatedAt.isNullOrBlank()) return "not updated today"
    return "updated ${updatedHoursAgo(generatedAt, now)} h ago"
}

fun windowNightCount(start: String?, end: String?): Int? {
    if (start.isNullOrBlank() || end.isNullOrBlank()) return null
    val first = runCatching { LocalDate.parse(start) }.getOrNull() ?: return null
    val last = runCatching { LocalDate.parse(end) }.getOrNull() ?: return null
    val days = ChronoUnit.DAYS.between(first, last) + 1
    return if (days < 1) null else days.toInt()
}

private fun twoDecimals(value: Float): String {
    val cents = (value * 100f).roundToInt()
    val sign = if (cents > 0) "+" else if (cents < 0) "-" else ""
    val absCents = kotlin.math.abs(cents)
    val frac = (absCents % 100).toString().padStart(2, '0')
    return "$sign${absCents / 100}.$frac"
}

fun lagCallout(word: String, rho: Float, n: Int): String {
    val sign = if (rho >= 0f) "together" else "opposite"
    return "$word · $sign ${signedMark(rho)} · n $n"
}
