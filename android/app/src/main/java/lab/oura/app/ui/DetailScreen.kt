package lab.oura.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import dev.chrisbanes.haze.HazeInput
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.blur.HazeBlurStyle
import dev.chrisbanes.haze.blur.hazeBlur
import dev.chrisbanes.haze.hazeSource
import dev.chrisbanes.haze.rememberHazeState
import java.time.LocalDate
import kotlin.math.max
import kotlin.math.roundToInt
import lab.oura.app.story.AssociationRow
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.balanceSplit
import lab.oura.app.story.valueRange
import lab.oura.app.story.weekMeans
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** How many nights a detail range shows. */
enum class DetailRange(val label: String, val nights: Int) {
    Week("1 wk", 7),
    Month("1 mo", 28),
    Quarter("3 mo", 90),
}

/** Nights a feed holds before the 3 mo range has nothing more to show than 1 mo. */
const val CachedNights = 28

/** A range is open unless it asks for more than the cached history holds and that history is only [CachedNights] or fewer. */
fun rangeOpen(range: DetailRange, available: Int): Boolean = range.nights <= CachedNights || available > CachedNights

const val DETAIL_DISCLAIMER = "These charts describe patterns in your own data. They are not medical advice."

/** The hero of a detail: a kicker, the numeral, and the words beside it. */
data class DetailHero(val kicker: String, val numeral: String, val words: String)

/** The night or value under the finger, as plain text for the glass callout. No animation, no lag. */
fun calloutFor(date: LocalDate, value: String?): String =
    "${StoryFormat.monthDay(date)} ${StoryFormat.MIDDOT} ${value ?: "no reading"}"

@Composable
fun BackButton(onBack: () -> Unit, label: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    Box(
        modifier
            .size(OuraLabSpace.TouchTarget)
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .clickable(role = Role.Button, onClick = onBack)
            .semantics { contentDescription = label }
            .testTag("detail-back"),
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(OuraLabSpace.S2xl)) {
            val stroke = Stroke(width = OuraLabStroke.DataPrimary.toPx(), cap = StrokeCap.Round)
            val midY = size.height / 2f
            val left = size.width * 0.22f
            val right = size.width * 0.82f
            val arm = size.width * 0.26f
            drawLine(palette.ink, Offset(left, midY), Offset(right, midY), stroke.width, StrokeCap.Round)
            drawLine(palette.ink, Offset(left, midY), Offset(left + arm, midY - arm), stroke.width, StrokeCap.Round)
            drawLine(palette.ink, Offset(left, midY), Offset(left + arm, midY + arm), stroke.width, StrokeCap.Round)
        }
    }
}

/**
 * The range pills in one sunken track. A range that asks for more history than the brief holds is
 * dimmed and cannot be picked.
 */
@Composable
fun RangePills(
    selected: DetailRange,
    onSelect: (DetailRange) -> Unit,
    modifier: Modifier = Modifier,
    available: Int = Int.MAX_VALUE,
    @Suppress("UNUSED_PARAMETER") unit: String = "nights",
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val track = RoundedCornerShape(OuraLabRadius.Full)
    Row(
        modifier
            .height(OuraLabChart.RangeTrack)
            .clip(track)
            .background(palette.well)
            .padding(OuraLabSpace.Xs),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        DetailRange.entries.forEach { range ->
            val on = range == selected
            val open = rangeOpen(range, available)
            val shape = RoundedCornerShape(OuraLabRadius.Full)
            Box(
                Modifier
                    .height(OuraLabChart.RangeTrack - OuraLabSpace.S)
                    .clip(shape)
                    .background(if (on) palette.moss else palette.well)
                    .selectable(selected = on, enabled = open, role = Role.Tab) { onSelect(range) }
                    .testTag("range-${range.name.lowercase()}"),
                contentAlignment = Alignment.Center,
            ) {
                BasicText(
                    range.label,
                    style = type.bodyStrong.copy(color = if (on) palette.ctaOnMoss else if (open) palette.ink else palette.ink3),
                    modifier = Modifier.padding(horizontal = OuraLabSpace.L),
                )
            }
        }
    }
}

/** The sentence title, hero and range of a hub detail. Compact mode puts the range beside the numeral. */
@Composable
internal fun HubDetailLead(
    title: String,
    hero: DetailHero,
    showNumeral: Boolean,
    range: DetailRange,
    onRange: (DetailRange) -> Unit,
    available: Int,
    unit: String = "nights",
    compact: Boolean = false,
    pills: (@Composable () -> Unit)? = null,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        BasicText(title, style = type.titleCard.copy(color = palette.ink), modifier = Modifier.testTag("detail-title"))
        if (compact) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                HeroBlock(hero, showNumeral)
                RangePills(range, onRange, available = available, unit = unit)
            }
            pills?.invoke()
        } else {
            HeroBlock(hero, showNumeral)
            pills?.invoke()
            RangePills(range, onRange, available = available, unit = unit)
        }
    }
}

/** A glass chip that blurs what the chart drew behind it. */
@Composable
fun GlassCallout(text: String, hazeState: HazeState, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(OuraLabRadius.Well)
    Box(
        modifier
            .clip(shape)
            .hazeBlur(
                HazeInput.Sources(hazeState),
                HazeBlurStyle {
                    blurRadius(OuraLabSpace.S2xl)
                    backgroundColor(palette.glassDense)
                },
            )
            .border(OuraLabStroke.Hairline, palette.glassBorder, shape)
            .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs)
            .testTag("callout"),
    ) {
        BasicText(text, style = LocalOuraType.current.caption.copy(color = palette.ink), maxLines = 1)
    }
}

/**
 * A chart well with a callout lane above the plot. The callout is placed from the scrubbed index in
 * the same frame, so it never trails the finger.
 */
@Composable
internal fun ScrubWell(
    count: Int,
    selected: Int?,
    callout: String?,
    modifier: Modifier = Modifier,
    rightMargin: Dp = OuraLabSpace.M,
    legend: String? = null,
    chartHeight: Dp = OuraLabChart.DetailHeight,
    chart: @Composable (Modifier) -> Unit,
) {
    val haze = rememberHazeState()
    Well(modifier.fillMaxWidth()) {
        Column {
            Box(Modifier.fillMaxWidth()) {
                chart(Modifier.height(chartHeight).hazeSource(haze))
                if (selected != null && callout != null) {
                    GlassCallout(
                        callout,
                        haze,
                        Modifier.calloutAt(selected, count, OuraLabSpace.M, rightMargin),
                    )
                }
            }
            legend?.let { ChartLegend(it) }
        }
    }
}

/** Centers a callout over night [index] of [count], and keeps it inside the well. */
private fun Modifier.calloutAt(index: Int, count: Int, padX: Dp, padRight: Dp = padX): Modifier = layout { measurable, constraints ->
    val placeable = measurable.measure(constraints.copy(minWidth = 0, minHeight = 0))
    val pad = padX.toPx()
    val plot = constraints.maxWidth - pad - padRight.toPx()
    val center = pad + if (count <= 1) plot / 2f else plot * index / (count - 1)
    val x = (center - placeable.width / 2f).roundToInt().coerceIn(0, max(0, constraints.maxWidth - placeable.width))
    layout(placeable.width, placeable.height) { placeable.place(x, 0) }
}

/** The strongest association, as the detail's hero. */
fun strongest(rows: List<AssociationRow>): AssociationRow? = rows.maxByOrNull { kotlin.math.abs(it.effect) }

/**
 * One detail. [onBack] is null when the detail sits in a pane and has nothing to go back to. A
 * detail never repeats the card's headline: the kicker and the numeral carry the context.
 */
@Composable
fun DetailScreen(
    kind: DetailKind,
    feed: StoryFeed,
    onBack: (() -> Unit)?,
    modifier: Modifier = Modifier,
    focusDate: LocalDate? = null,
    marginOverride: Dp? = null,
    vital: VitalMetric = VitalMetric.Hrv,
    onVital: ((VitalMetric) -> Unit)? = null,
    compact: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    var range by rememberSaveable(kind) { mutableStateOf(DetailRange.Month) }
    var shownVital by remember(kind, vital) { mutableStateOf(vital) }
    var selected by remember(kind, range, shownVital) { mutableStateOf<Int?>(null) }
    val ledger = remember { EntranceLedger() }
    val haptic = LocalHapticFeedback.current
    LaunchedEffect(selected) { if (selected != null) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove) }
    BoxWithConstraints(modifier.fillMaxSize().testTag("detail-${kind.name.lowercase()}")) {
        val margin = marginOverride ?: OuraLabSizeClass.marginFor(maxWidth.value)
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = PaddingValues(
                start = margin,
                end = margin,
                top = statusBarTop(),
                bottom = ScreenBottomFloor + navigationBarBottom(),
            ),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.L),
        ) {
            item(key = "top") {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                    if (onBack != null) BackButton(onBack, "Back")
                    Kicker(kind.title)
                }
            }
            item(key = "body") {
                Column(Modifier.feedEnter(0, ledger, "body"), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.L)) {
                    when (kind) {
                        DetailKind.Recovery -> RecoveryDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Weight -> WeightDetail(feed, range, selected, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Balance -> BalanceDetail(feed, range, selected, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Sleep -> SleepDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.NightVitals -> VitalsDetail(
                            feed, shownVital, range, selected, focusDate, onBack != null,
                            { shownVital = it; onVital?.invoke(it) }, { range = it }, { selected = it }, compact,
                        )
                        DetailKind.Activity -> ActivityDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Stress -> StressDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.HeartRate -> HeartDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Workouts -> WorkoutsDetail(feed, range, selected, focusDate, onBack != null, { range = it }, { selected = it }, compact)
                        DetailKind.Associations -> AssociationsDetail(feed)
                    }
                    if (!compact) BasicText(DETAIL_DISCLAIMER, style = type.annotation.copy(color = palette.ink2))
                }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

/** The kicker and the numeral. In a pane the card beside it already shows the numeral, so [numeral] is off. */
@Composable
internal fun HeroBlock(hero: DetailHero, numeral: Boolean = true) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
        Kicker(hero.kicker, Modifier.testTag("hero-kicker"))
        if (numeral) Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
            BasicText(hero.numeral, style = type.metricXl.copy(color = palette.ink), modifier = Modifier.testTag("hero-numeral"))
            BasicText(hero.words, style = type.body.copy(color = palette.ink2), modifier = Modifier.padding(bottom = OuraLabSpace.Xs))
        }
    }
}

/** A detail's chart card. A [title] is drawn only when the lead does not already carry that sentence. */
@Composable
internal fun ChartCard(title: String? = null, content: @Composable () -> Unit) {
    StoryCard {
        if (title != null) {
            BasicText(title, style = LocalOuraType.current.titleCard.copy(color = LocalOuraPalette.current.ink))
        }
        content()
    }
}

@Composable
private fun RecoveryDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean,
) {
    val story = feed.recovery ?: return NoReading()
    val shown = story.nights.takeLast(range.nights)
    val present = shown.count { it.index != null }
    val picked = selected?.let { shown.getOrNull(it) }
    val focus = focusDate?.takeIf { it != story.latest?.date }?.let { day -> shown.firstOrNull { it.date == day } }
    val night = picked ?: focus ?: story.latest
    val index = night?.index
    val label = if (night != null && (picked != null || focus != null)) StoryFormat.fullDay(night.date) else "Latest night"
    val kicker = StoryCopy.detailKicker(label, shown.size, present)
    val hero = if (index != null && night.zone != null) {
        DetailHero(kicker, StoryFormat.signed(index, 2), "${StoryFormat.MIDDOT} ${night.zone.word} zone")
    } else {
        DetailHero(kicker, "No reading", "")
    }
    val share = story.zoneShare(range.nights)
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(StoryCopy.recoveryDetailTitle(share, night?.zone), hero, showNumeral, range, onRange, story.nights.size, compact = compact)
    ChartCard {
        ScrubWell(
            shown.size, selected, picked?.let(::nightCallout), rightMargin = ZoneLabelMargin, legend = RecoveryLegend,
            chartHeight = chartHeight,
        ) { chartModifier ->
            RecoveryChart(story, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane, markedDate = (focus ?: story.latest)?.date)
        }
    }
    if (!compact) {
        StoryCard {
            Kicker("What changed this week")
            val means = weekMeans(story.nights.map { it.index })
            if (means == null) {
                BasicText("Needs 6 nights with a reading.", style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2))
            } else {
                BasicText(
                    "Last 7 nights ${StoryFormat.signed(means.recent, 2)} ${StoryFormat.MIDDOT} the 7 before ${StoryFormat.signed(means.before, 2)} ${StoryFormat.MIDDOT} change ${StoryFormat.signed(means.change, 2)} ${StoryFormat.MIDDOT} n ${means.nRecent}",
                    style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2),
                )
            }
        }
        StoryCard {
            Kicker("Nights by zone ${StoryFormat.MIDDOT} n ${share.total}")
            ZoneBar(share)
        }
    }
}

@Composable
private fun WeightDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean,
) {
    val story = feed.weight ?: return NoReading()
    val dates = story.dates.takeLast(range.nights)
    val values = story.kg.takeLast(range.nights)
    val value = selected?.let { values.getOrNull(it) } ?: story.last
    val date = selected?.let { dates.getOrNull(it) }
    val hero = DetailHero(
        kicker = StoryCopy.detailKicker(date?.let(StoryFormat::monthDay) ?: "Last reading", values.size, values.count { it != null }),
        numeral = value?.let(StoryFormat::kg) ?: "No reading",
        words = story.weeklySlope?.let { "${StoryFormat.MIDDOT} ${StoryFormat.weeklyKg(it)}" } ?: "",
    )
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(StoryCopy.weightTitle(story), hero, showNumeral, range, onRange, story.dates.size, compact = compact)
    ChartCard {
        ScrubWell(
            values.size, selected, date?.let { calloutFor(it, values.getOrNull(selected)?.let(StoryFormat::kg)) },
            rightMargin = AxisLabelMargin, legend = WeightLegend, chartHeight = chartHeight,
        ) { chartModifier ->
            WeightChart(story, range.nights, chartModifier, true, selected, onScrub, OuraLabChart.CalloutLane)
        }
    }
    if (!compact) {
        val span = valueRange(values)
        val parts = listOfNotNull(
            story.weeklySlope?.let { "Weekly trend ${StoryFormat.weeklyKg(it)}" } ?: "Weekly trend needs more nights",
            span?.let { "Range ${StoryFormat.kg(it.low)} to ${StoryFormat.kg(it.high)}" },
            span?.let { "n ${it.n}" },
            story.source,
        )
        StoryCard {
            Kicker("Trend summary")
            BasicText(parts.joinToString(" ${StoryFormat.MIDDOT} ") + ".", style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2))
        }
    }
}

@Composable
private fun BalanceDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean,
) {
    val story = feed.balance ?: return NoReading()
    val dates = story.dates.takeLast(range.nights)
    val values = story.values.takeLast(range.nights)
    val value = selected?.let { values.getOrNull(it) } ?: story.last
    val date = selected?.let { dates.getOrNull(it) }
    val hero = DetailHero(
        kicker = StoryCopy.detailKicker(date?.let(StoryFormat::monthDay) ?: "Last night", values.size, values.count { it != null }),
        numeral = value?.let(StoryFormat::minutes) ?: "No reading",
        words = "",
    )
    val split = balanceSplit(values)
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(StoryCopy.balanceDetailTitle(split), hero, showNumeral, range, onRange, story.dates.size, compact = compact)
    ChartCard {
        ScrubWell(
            values.size, selected, date?.let { calloutFor(it, values.getOrNull(selected)?.let(StoryFormat::minutes)) },
            rightMargin = AxisLabelMargin, legend = BalanceLegend, chartHeight = chartHeight,
        ) { chartModifier ->
            BalanceChart(story, range.nights, chartModifier, true, selected, onScrub, OuraLabChart.CalloutLane)
        }
    }
    if (!compact) {
        val even = if (split.even > 0) " ${StoryFormat.MIDDOT} ${split.even} even" else ""
        StoryCard {
            Kicker("Nights split ${StoryFormat.MIDDOT} n ${split.total}")
            BasicText(
                "${split.positive} nights with recovery ahead of stress ${StoryFormat.MIDDOT} ${split.negative} with stress ahead$even ${StoryFormat.MIDDOT} mean ${split.mean?.let(StoryFormat::minutes) ?: "no reading"}.",
                style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2),
            )
        }
    }
}

@Composable
private fun AssociationsDetail(feed: StoryFeed) {
    val story = feed.associations ?: return NoReading()
    val top = strongest(story.rows)
    val n = story.rows.maxOfOrNull { it.n } ?: 0
    val shownRows = story.rows.filter { it.n > 0 }
    val missing = story.rows.size - shownRows.size
    HeroBlock(
        DetailHero(
            kicker = "Strongest association ${StoryFormat.MIDDOT} n $n",
            numeral = top?.let { StoryFormat.signed(it.effect, 2) } ?: "No reading",
            words = top?.let { "${StoryFormat.MIDDOT} ${it.label}" } ?: "",
        ),
    )
    StoryCard {
        BasicText(StoryCopy.associationsTitle(story), style = LocalOuraType.current.titleCard.copy(color = LocalOuraPalette.current.ink))
        Well(Modifier.fillMaxWidth()) { ForestPlot(shownRows, Modifier.padding(OuraLabSpace.M)) }
        BasicText(StoryFormat.interval(story.intervalLevel), style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink3))
        if (missing > 0) {
            val word = if (missing == 1) "pair needs" else "pairs need"
            BasicText("$missing $word more nights.", style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink3))
        }
        AssociationNote()
    }
    feed.lags?.let { lags ->
        val lagRows = lags.rows.filter { row -> row.stones.any { it.n > 0 } }
        if (lagRows.isNotEmpty()) {
            StoryCard {
                BasicText(StoryCopy.lagsTitle(lags), style = LocalOuraType.current.titleCard.copy(color = LocalOuraPalette.current.ink))
                Well(Modifier.fillMaxWidth()) { LagStoneMap(lagRows, Modifier.padding(OuraLabSpace.M)) }
                AssociationNote()
            }
        }
    }
}

@Composable
internal fun NoReading() {
    BasicText("No reading yet", style = LocalOuraType.current.titleCard.copy(color = LocalOuraPalette.current.ink))
}
