package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.pulltorefresh.PullToRefreshState
import androidx.compose.material3.pulltorefresh.rememberPullToRefreshState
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import java.time.ZoneId
import lab.oura.app.story.Freshness
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.ActivityStory
import lab.oura.app.story.HeartStory
import lab.oura.app.story.RecoveryStory
import lab.oura.app.story.SleepStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.VitalsStory
import lab.oura.app.story.balanceWeek
import lab.oura.app.story.calendarCells
import lab.oura.app.story.durationWords
import lab.oura.app.story.sevenNightMean
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** What the detail screens can show. */
enum class DetailKind(val title: String) {
    Recovery("Recovery"),
    Associations("Associations"),
    Weight("Weight"),
    Balance("Balance"),
    Sleep("Sleep"),
    NightVitals("Night vitals"),
    Activity("Activity"),
    Stress("Stress"),
    HeartRate("Heart rate"),
    Workouts("Workouts"),
}

/** The nights a recovery series needs before the index is drawn. */
const val CalibrationNights = 7

@Composable
internal fun statusBarTop(): Dp = WindowInsets.statusBars.asPaddingValues().calculateTopPadding() + OuraLabSpace.S

@Composable
fun ScreenTitle(text: String, modifier: Modifier = Modifier) {
    BasicText(
        text,
        style = LocalOuraType.current.titleScreen.copy(color = LocalOuraPalette.current.ink),
        modifier = modifier.semantics { heading() },
    )
}

/** Size of the pull to refresh spinner. It sits in the title row, level with "Today". */
private val RefreshSpinner = OuraLabChart.RefreshSpinner

/**
 * The pull to refresh spinner. It does not travel with the finger: it stays in the title row, at the
 * trailing edge, and fills in as the pull grows. So it never covers a day of the 7 day strip.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun BoxScope.RefreshIndicator(state: PullToRefreshState, refreshing: Boolean, margin: Dp) {
    val palette = LocalOuraPalette.current
    val progress = state.distanceFraction.coerceIn(0f, 1f)
    if (!refreshing && progress == 0f) return
    val place = Modifier
        .align(Alignment.TopEnd)
        .padding(top = WindowInsets.statusBars.asPaddingValues().calculateTopPadding() + OuraLabSpace.S, end = margin)
        .size(RefreshSpinner)
        .testTag("refresh-indicator")
    if (refreshing) {
        CircularProgressIndicator(modifier = place, color = palette.ink, strokeWidth = OuraLabStroke.DataPrimary, trackColor = palette.hairline)
    } else {
        CircularProgressIndicator(
            progress = { progress },
            modifier = place,
            color = palette.ink,
            strokeWidth = OuraLabStroke.DataPrimary,
            trackColor = palette.hairline,
        )
    }
}

/** The floor below the last item of a screen that has no bottom bar: a detail, or a pane of the expanded window. */
internal val ScreenBottomFloor = OuraLabSpace.S3xl

/**
 * The space a feed keeps below its last card. A phone feed clears the 96 dp bar clearance and the
 * system navigation inset the bar sits above. A pane has no bar, so it keeps a fixed floor above the
 * gesture bar instead.
 */
internal fun feedBottomPadding(inPane: Boolean, navInset: Dp): Dp =
    (if (inPane) ScreenBottomFloor else OuraLabSpace.NavClearance) + navInset

private fun feedPadding(margin: Dp, top: Dp, bottom: Dp) =
    PaddingValues(start = margin, end = margin, top = top, bottom = bottom)

/** The margin a feed uses: fluid by width, or none when a pane already sits inside a margin. */
@Composable
private fun resolveMargin(width: Dp, override: Dp?): Dp = override ?: OuraLabSizeClass.marginFor(width.value)

private fun LazyListScope.entering(ledger: EntranceLedger, index: Int, key: String, content: @Composable () -> Unit) {
    item(key = key) { Column(Modifier.feedEnter(index, ledger, key)) { content() } }
}

/**
 * The Today feed: the stale banner, the seven day strip, the recovery story, the two mini cards, then
 * the associations and lags stories. It scrolls without a card limit and leaves the bar clearance below.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TodayScreen(
    feed: StoryFeed,
    freshness: Freshness,
    zone: ZoneId,
    selectedDate: LocalDate?,
    onSelectDate: (LocalDate) -> Unit,
    onOpen: (DetailKind) -> Unit,
    refreshing: Boolean,
    onRefresh: () -> Unit,
    modifier: Modifier = Modifier,
    posture: Posture = Posture.Unfolded,
    marginOverride: Dp? = null,
    activeDetail: DetailKind? = null,
    onVital: (VitalMetric) -> Unit = {},
    activeVital: VitalMetric? = null,
) {
    BoxWithConstraints(modifier.fillMaxSize().testTag("today")) {
        val margin = resolveMargin(maxWidth, marginOverride)
        val top = statusBarTop()
        val bottom = feedBottomPadding(marginOverride != null, navigationBarBottom())
        val refreshState = rememberPullToRefreshState()
        val ledger = remember { EntranceLedger() }
        PullToRefreshBox(
            isRefreshing = refreshing,
            onRefresh = onRefresh,
            modifier = Modifier.fillMaxSize(),
            state = refreshState,
            indicator = { RefreshIndicator(refreshState, refreshing, margin) },
        ) {
            val tabletop = posture as? Posture.Tabletop
            val hideDate = refreshing || refreshState.distanceFraction > 0f
            if (tabletop != null && feed.recovery != null) {
                Column(Modifier.fillMaxSize()) {
                    Column(
                        Modifier.height(tabletop.hingeTop).padding(start = margin, end = margin, top = top),
                        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
                    ) {
                        TodayTitle(date = selectedDate ?: feed.recovery.latest?.date, hideDate = hideDate)
                        RecoveryCard(feed.recovery, selectedDate, { onOpen(DetailKind.Recovery) }, active = activeDetail == DetailKind.Recovery)
                    }
                    Spacer(Modifier.height(tabletop.hingeBottom - tabletop.hingeTop))
                    LazyColumn(
                        Modifier.fillMaxSize(),
                        contentPadding = feedPadding(margin, OuraLabSpace.M, bottom),
                        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
                    ) { todayItems(ledger, feed, freshness, zone, selectedDate, onSelectDate, onOpen, onVital, onRefresh, activeDetail, activeVital, includeRecovery = false, expandMore = false) }
                }
            } else {
                LazyColumn(
                    Modifier.fillMaxSize(),
                    contentPadding = feedPadding(margin, top, bottom),
                    verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
                ) {
                    entering(ledger, 0, "title") { TodayTitle(date = selectedDate ?: feed.recovery?.latest?.date, hideDate = hideDate) }
                    todayItems(ledger, feed, freshness, zone, selectedDate, onSelectDate, onOpen, onVital, onRefresh, activeDetail, activeVital, includeRecovery = true, expandMore = marginOverride != null)
                }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

private fun LazyListScope.todayItems(
    ledger: EntranceLedger,
    feed: StoryFeed,
    freshness: Freshness,
    zone: ZoneId,
    selectedDate: LocalDate?,
    onSelectDate: (LocalDate) -> Unit,
    onOpen: (DetailKind) -> Unit,
    onVital: (VitalMetric) -> Unit,
    onRefresh: () -> Unit,
    activeDetail: DetailKind?,
    activeVital: VitalMetric?,
    includeRecovery: Boolean,
    expandMore: Boolean,
) {
    if (freshness.stale) entering(ledger, 1, "stale") { StaleBanner(freshness, zone, onRefresh) }
    val recovery = feed.recovery
    if (recovery != null) {
        val days = calendarCells(recovery.nights, 7)
        entering(ledger, 1, "strip") { WeekStrip(days, selectedDate ?: recovery.latest?.date, onSelectDate) }
        val present = recovery.nights.count { it.index != null }
        if (present < CalibrationNights) {
            entering(ledger, 2, "calibrating") { CalibratingCard(present, CalibrationNights) }
        } else if (includeRecovery) {
            entering(ledger, 2, "recovery") { RecoveryCard(recovery, selectedDate, { onOpen(DetailKind.Recovery) }, active = activeDetail == DetailKind.Recovery) }
        }
    }
    val vitals = feed.vitals
    if (vitals != null) {
        vitalsRows(ledger, feed, vitals, selectedDate, onOpen, onVital, activeDetail, activeVital)
    } else {
        val sleep: (@Composable (Modifier) -> Unit)? = feed.sleep?.let { story ->
            { card -> SleepMiniCard(story, selectedDate, { onOpen(DetailKind.Sleep) }, card, activeDetail == DetailKind.Sleep) }
        }
        val balance: (@Composable (Modifier) -> Unit)? =
            if (feed.activity?.hasStress == true) null
            else feed.balance?.let { story -> { card -> BalanceMiniCard(story, { onOpen(DetailKind.Balance) }, card, activeDetail == DetailKind.Balance) } }
        val first = listOfNotNull(sleep, balance)
        if (first.isNotEmpty()) entering(ledger, 3, "minis") { MiniRow(first) }
        feed.activity?.let { story -> activityRow(ledger, feed, story, selectedDate, onOpen, activeDetail) }
    }
    feed.associations?.let { story ->
        entering(ledger, 3, "top-signal") {
            TopSignalCard(story, { onOpen(DetailKind.Associations) }, active = activeDetail == DetailKind.Associations)
        }
    }
    moreMetrics(ledger, feed, selectedDate, onOpen, activeDetail, expandMore)
}

/** Cards of one row of mini cards. A single card takes the whole row. */
@Composable
private fun MiniRow(cards: List<@Composable (Modifier) -> Unit>) {
    if (cards.isEmpty()) return
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap)) {
        cards.forEach { card -> card(Modifier.weight(1f).fillMaxHeight()) }
    }
}

/**
 * The primary cards of Today when the snapshot carries night vitals: Sleep beside one Night vitals
 * card, then Activity and Stress. A card the snapshot lacks leaves its row to the other.
 */
private fun LazyListScope.vitalsRows(
    ledger: EntranceLedger,
    feed: StoryFeed,
    vitals: VitalsStory,
    selectedDate: LocalDate?,
    onOpen: (DetailKind) -> Unit,
    onVital: (VitalMetric) -> Unit,
    activeDetail: DetailKind?,
    activeVital: VitalMetric?,
) {
    val sleep: (@Composable (Modifier) -> Unit)? = feed.sleep?.let { story ->
        { card -> SleepMiniCard(story, selectedDate, { onOpen(DetailKind.Sleep) }, card, activeDetail == DetailKind.Sleep) }
    }
    val night: (@Composable (Modifier) -> Unit) = { card ->
        NightVitalsMiniCard(
            vitals, selectedDate, { onVital(activeVital ?: VitalMetric.Hrv) }, card,
            activeDetail == DetailKind.NightVitals,
        )
    }
    entering(ledger, 3, "row-sleep") { MiniRow(listOfNotNull(sleep, night)) }
    feed.activity?.let { story -> activityRow(ledger, feed, story, selectedDate, onOpen, activeDetail) }
}

/**
 * The activity row of Today: steps with the intensity bar, and stress with Oura's day summary. The
 * stress card is left out when the snapshot carries no stress summary, and then steps take the row.
 */
private fun LazyListScope.activityRow(
    ledger: EntranceLedger,
    feed: StoryFeed,
    story: ActivityStory,
    selectedDate: LocalDate?,
    onOpen: (DetailKind) -> Unit,
    activeDetail: DetailKind?,
) {
    val cards = listOfNotNull<@Composable (Modifier) -> Unit>(
        { card -> ActivityMiniCard(story, selectedDate, { onOpen(DetailKind.Activity) }, card, activeDetail == DetailKind.Activity) },
        if (story.hasStress) {
            { card ->
                StressMiniCard(
                    story, selectedDate, { onOpen(DetailKind.Stress) }, card, activeDetail == DetailKind.Stress,
                    balance = feed.balance,
                )
            }
        } else {
            null
        },
    )
    entering(ledger, 3, "row-activity") { MiniRow(cards) }
}

/** Heart rate, workouts and weight sit under More metrics. Collapsed on the phone, open in a pane. */
private fun LazyListScope.moreMetrics(
    ledger: EntranceLedger,
    feed: StoryFeed,
    selectedDate: LocalDate?,
    onOpen: (DetailKind) -> Unit,
    activeDetail: DetailKind?,
    expandMore: Boolean,
) {
    val hasMore = feed.heart != null || feed.weight != null || (feed.balance != null && feed.activity?.hasStress != true)
    if (!hasMore) return
    entering(ledger, 3, "more-metrics") {
        MoreMetricsBlock(feed, selectedDate, onOpen, activeDetail, expandMore)
    }
}

@Composable
private fun MoreMetricsBlock(
    feed: StoryFeed,
    selectedDate: LocalDate?,
    onOpen: (DetailKind) -> Unit,
    activeDetail: DetailKind?,
    expandMore: Boolean,
) {
    var open by rememberSaveable { mutableStateOf(expandMore) }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap)) {
        StoryCard(
            modifier = Modifier.testTag("more-metrics"),
            onClick = { open = !open },
            description = if (open) "More metrics, expanded" else "More metrics, collapsed",
        ) {
            Kicker("More metrics")
            BasicText(
                listOfNotNull(
                    feed.heart?.let { "Heart rate" },
                    feed.heart?.takeIf { it.hasWorkouts }?.let { "Workouts" },
                    feed.weight?.let { "Weight" },
                    feed.balance?.takeIf { feed.activity?.hasStress != true }?.let { "Balance" },
                ).joinToString(" ${StoryFormat.MIDDOT} "),
                style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink2),
            )
        }
        if (open) {
            feed.heart?.let { story ->
                MiniRow(
                    listOfNotNull<@Composable (Modifier) -> Unit>(
                        { card -> HeartMiniCard(story, selectedDate, { onOpen(DetailKind.HeartRate) }, card, activeDetail == DetailKind.HeartRate) },
                        if (story.hasWorkouts) {
                            { card -> WorkoutsMiniCard(story, selectedDate, { onOpen(DetailKind.Workouts) }, card, activeDetail == DetailKind.Workouts) }
                        } else {
                            null
                        },
                    ),
                )
            }
            val last = listOfNotNull<@Composable (Modifier) -> Unit>(
                feed.balance?.takeIf { feed.activity?.hasStress != true }?.let { story ->
                    { card -> BalanceMiniCard(story, { onOpen(DetailKind.Balance) }, card, activeDetail == DetailKind.Balance) }
                },
                feed.weight?.let { story ->
                    { card -> WeightMiniCard(story, { onOpen(DetailKind.Weight) }, card, activeDetail == DetailKind.Weight) }
                },
            )
            if (last.isNotEmpty()) MiniRow(last)
        }
    }
}

/** Which findings the Highlights feed shows. */
enum class HighlightFilter(val label: String) {
    All("All findings"),
    Recovery("Recovery"),
    Balance("Balance"),
    Sleep("Sleep"),
    Heart("Heart & recovery"),
    Activity("Activity"),
    Stress("Stress"),
    Workouts("Workouts"),
}

/** A filter shows when its block is in the snapshot. Activity, Stress and Workouts hide with no block. */
private fun HighlightFilter.shown(feed: StoryFeed?): Boolean = when (this) {
    HighlightFilter.Activity -> feed == null || feed.activity != null
    HighlightFilter.Stress -> feed == null || feed.activity?.hasStress == true
    HighlightFilter.Workouts -> feed == null || feed.heart?.hasWorkouts == true
    else -> true
}

@Composable
fun FilterRow(selected: HighlightFilter, onSelect: (HighlightFilter) -> Unit, modifier: Modifier = Modifier, feed: StoryFeed? = null) {
    val palette = LocalOuraPalette.current
    val filters = HighlightFilter.entries.filter { it.shown(feed) }
    val listState = rememberLazyListState()
    val index = filters.indexOf(selected).coerceAtLeast(0)
    LaunchedEffect(selected, filters) {
        listState.animateScrollToItem(index)
    }
    Box(modifier.fillMaxWidth()) {
        LazyRow(
            state = listState,
            modifier = Modifier.fillMaxWidth().testTag("filter-row"),
            horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
        ) {
            items(filters, key = { it.name }) { filter ->
                SelectPill(filter.label, filter == selected, "filter-${filter.name.lowercase()}") { onSelect(filter) }
            }
        }
        Box(
            Modifier
                .align(Alignment.CenterEnd)
                .height(OuraLabSpace.TouchTarget)
                .width(OuraLabSpace.Xl)
                .background(Brush.horizontalGradient(listOf(palette.ground.copy(alpha = 0f), palette.ground))),
        )
    }
}

/** A pill of a pill bar: moss when selected, a tile otherwise. It reports itself as a selected tab. */
@Composable
internal fun SelectPill(
    label: String,
    on: Boolean,
    tag: String,
    padH: Dp = OuraLabSpace.L,
    onClick: () -> Unit,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    Row(
        Modifier
            .height(OuraLabSpace.TouchTarget)
            .clip(shape)
            .background(if (on) palette.moss else palette.tile)
            .border(OuraLabStroke.Hairline, if (on) palette.moss else palette.hairline, shape)
            .selectable(selected = on, role = Role.Tab, onClick = onClick)
            .padding(horizontal = padH)
            .testTag(tag),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        BasicText(label, style = type.bodyStrong.copy(color = if (on) palette.ctaOnMoss else palette.ink), maxLines = 1)
    }
}

/** Associations, lags and the share of nights by zone, filtered. */
@Composable
fun HighlightsScreen(
    feed: StoryFeed,
    filter: HighlightFilter,
    onFilter: (HighlightFilter) -> Unit,
    onOpen: (DetailKind) -> Unit,
    modifier: Modifier = Modifier,
    marginOverride: Dp? = null,
    activeDetail: DetailKind? = null,
) {
    BoxWithConstraints(modifier.fillMaxSize().testTag("highlights")) {
        val margin = resolveMargin(maxWidth, marginOverride)
        val ledger = remember { EntranceLedger() }
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = feedPadding(margin, statusBarTop(), feedBottomPadding(marginOverride != null, navigationBarBottom())),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
        ) {
            entering(ledger, 0, "title") { ScreenTitle("Highlights") }
            entering(ledger, 1, "filters") { FilterRow(filter, onFilter, feed = feed) }
            val recovery = feed.recovery
            if (filter == HighlightFilter.All || filter == HighlightFilter.Recovery) {
                feed.associations?.let { story ->
                    entering(ledger, 2, "associations") { AssociationsCard(story, { onOpen(DetailKind.Associations) }, rows = story.rows.size, active = activeDetail == DetailKind.Associations) }
                }
                feed.lags?.let { story -> entering(ledger, 3, "lags") { LagsCard(story, rows = story.rows.size) } }
                if (recovery != null) entering(ledger, 3, "zones") { ZoneShareCard(recovery) }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Balance) {
                feed.balance?.let { story -> entering(ledger, 3, "balance") { BalanceCard(story, onOpen = { onOpen(DetailKind.Balance) }, active = activeDetail == DetailKind.Balance) } }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Sleep) {
                feed.sleep?.let { story -> entering(ledger, 3, "sleep") { SleepHighlightsCard(story, { onOpen(DetailKind.Sleep) }, active = activeDetail == DetailKind.Sleep) } }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Heart) {
                feed.vitals?.let { story ->
                    entering(ledger, 3, "vitals") { VitalsHighlightsCard(story, { onOpen(DetailKind.NightVitals) }, active = activeDetail == DetailKind.NightVitals) }
                }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Activity) {
                feed.activity?.let { story ->
                    entering(ledger, 3, "activity") { ActivityHighlightsCard(story, { onOpen(DetailKind.Activity) }, active = activeDetail == DetailKind.Activity) }
                }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Stress) {
                feed.activity?.takeIf { it.hasStress }?.let { story ->
                    entering(ledger, 3, "stress") { StressHighlightsCard(story, { onOpen(DetailKind.Stress) }, active = activeDetail == DetailKind.Stress) }
                }
            }
            if (filter == HighlightFilter.All || filter == HighlightFilter.Workouts) {
                feed.heart?.takeIf { it.hasWorkouts }?.let { story ->
                    entering(ledger, 3, "workouts") { WorkoutsHighlightsCard(story, { onOpen(DetailKind.Workouts) }, active = activeDetail == DetailKind.Workouts) }
                }
            }
            val missing = (filter == HighlightFilter.Heart && feed.vitals == null) ||
                (filter == HighlightFilter.Activity && feed.activity == null) ||
                (filter == HighlightFilter.Stress && feed.activity?.hasStress != true) ||
                (filter == HighlightFilter.Workouts && feed.heart?.hasWorkouts != true)
            if ((feed.isEmpty && feed.associations == null && feed.lags == null) || missing) {
                entering(ledger, 2, "none") { EmptyFindings() }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

@Composable
private fun EmptyFindings() {
    StoryCard(description = "No findings yet.") {
        Kicker("Highlights")
        BasicText("No findings yet", style = LocalOuraType.current.titleCard.copy(color = LocalOuraPalette.current.ink))
        BasicText("Findings appear once a few weeks of nights are in.", style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2))
    }
}

@Composable
fun ZoneShareCard(story: lab.oura.app.story.RecoveryStory, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val share = story.zoneShare(FeedWindow)
    StoryCard(modifier = modifier, description = null) {
        Kicker("Nights by zone ${StoryFormat.MIDDOT} n ${share.total}")
        BasicText(
            "${share.recover} of ${share.total} nights reached the recover zone",
            style = type.titleCard.copy(color = palette.ink),
        )
        ZoneBar(share)
    }
}

@Composable
fun BalanceCard(story: lab.oura.app.story.BalanceStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    StoryCard(modifier = modifier, onClick = onOpen, description = "Balance. Opens the detail.", active = active) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Balance ${StoryFormat.MIDDOT} n ${story.n}")
            if (story.early) EarlyChip()
        }
        BasicText(StoryCopy.balanceTitle(story), style = type.titleCard.copy(color = palette.ink))
        Well { BalanceChart(story, FeedWindow, Modifier.height(lab.oura.design.OuraLabChart.RecoveryHeight), detail = true) }
    }
}

/** The 28 night calendar and the summary of the chosen night. */
@Composable
fun NightsScreen(
    feed: StoryFeed,
    selectedDate: LocalDate?,
    onSelectDate: (LocalDate) -> Unit,
    modifier: Modifier = Modifier,
    marginOverride: Dp? = null,
    showSummary: Boolean = true,
) {
    BoxWithConstraints(modifier.fillMaxSize().testTag("nights")) {
        val margin = resolveMargin(maxWidth, marginOverride)
        val ledger = remember { EntranceLedger() }
        val recovery = feed.recovery
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = feedPadding(margin, statusBarTop(), feedBottomPadding(marginOverride != null, navigationBarBottom())),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
        ) {
            entering(ledger, 0, "title") { ScreenTitle("Nights") }
            if (recovery == null) {
                entering(ledger, 1, "none") { EmptyFindings() }
                return@LazyColumn
            }
            val cells = calendarCells(recovery.nights, 28)
            val chosen = selectedDate ?: recovery.latest?.date
            entering(ledger, 1, "calendar") {
                StoryCard(description = "Last 28 nights.") {
                    Kicker("Last 28 nights ${StoryFormat.MIDDOT} n ${recovery.n}")
                    NightCalendar(cells, chosen, onSelectDate)
                    NightsLegend()
                }
            }
            if (showSummary && chosen != null) {
                entering(ledger, 2, "summary") { NightSummaryCard(recovery, chosen, feed.sleep, feed.vitals, feed.activity, feed.heart) }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

/**
 * The summary of one night. With [withChart] it also draws the recovery curve with that night marked and
 * where the night sits against the hold band, which is what the right pane of an expanded window shows.
 */
@Composable
private fun NightSummaryCard(
    recovery: RecoveryStory,
    chosen: LocalDate,
    sleep: SleepStory?,
    vitals: VitalsStory?,
    activity: ActivityStory?,
    heart: HeartStory? = null,
    withChart: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val night = recovery.nightOn(chosen)
    StoryCard(description = "Summary of ${StoryFormat.monthDay(chosen)}.") {
        Kicker(StoryFormat.fullDay(chosen), Modifier.testTag("nights-summary-kicker"))
        val index = night?.index
        if (index == null || night.zone == null) {
            BasicText("No reading", style = type.titleCard.copy(color = palette.ink))
        } else {
            Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                BasicText(StoryFormat.signed(index, 2), style = type.metricL.copy(color = palette.ink))
                BasicText("${StoryFormat.MIDDOT} ${night.zone.word} zone", style = type.body.copy(color = palette.ink2), modifier = Modifier.padding(bottom = OuraLabSpace.Xs))
            }
        }
        if (sleep != null) SleepNightBlock(sleep, chosen)
        if (vitals != null) VitalsNightBlock(vitals, sleep, chosen)
        if (activity != null) ActivityContextStrip(activity, chosen)
        if (heart != null) SessionContextStrip(heart, chosen)
        if (withChart) {
            Well(Modifier.fillMaxWidth()) {
                Column {
                    RecoveryChart(recovery, FeedWindow, Modifier.height(OuraLabChart.RecoveryHeight), markedDate = chosen)
                    ChartLegend(RecoveryLegend)
                }
            }
            if (index != null) {
                SummaryLine("Against the hold band", StoryFormat.zonePosition(index, recovery.holdLow, recovery.holdHigh))
            }
        }
        SummaryLine("Balance", night?.balance?.let(StoryFormat::minutes) ?: "no reading")
        SummaryLine("7-night mean", sevenNightMean(recovery.nights, chosen)?.let { StoryFormat.signed(it, 2) } ?: "no reading")
        Well(Modifier.fillMaxWidth()) {
            BalanceWeekStrip(balanceWeek(recovery.nights, chosen), Modifier.padding(OuraLabSpace.M))
        }
    }
}

/** The right pane of the expanded window on Nights: the chosen night in full, beside the calendar. */
@Composable
fun NightPane(feed: StoryFeed, selectedDate: LocalDate?, modifier: Modifier = Modifier) {
    val recovery = feed.recovery
    val chosen = selectedDate ?: recovery?.latest?.date
    val ledger = remember { EntranceLedger() }
    Box(modifier.fillMaxSize().testTag("night-pane")) {
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = feedPadding(OuraLabSpace.S0, statusBarTop(), feedBottomPadding(true, navigationBarBottom())),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
        ) {
            if (recovery == null || chosen == null) {
                entering(ledger, 0, "none") { EmptyFindings() }
            } else {
                entering(ledger, 0, "night") { NightSummaryCard(recovery, chosen, feed.sleep, feed.vitals, feed.activity, feed.heart, withChart = true) }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

/** The sleep of one night on the Nights screen: time asleep and the night in 5 minute steps. */
@Composable
private fun SleepNightBlock(sleep: SleepStory, chosen: LocalDate) {
    val night = sleep.nightOn(chosen)
    SummaryLine("Time asleep", night?.totalMin?.let(::durationWords) ?: "no reading")
    if (night?.phases != null) {
        Well(Modifier.fillMaxWidth()) {
            Column {
                Hypnogram(night, sleep.stepMin, Modifier.height(OuraLabChart.RecoveryHeight))
                ChartLegend(HypnogramLegend)
            }
        }
    } else if (night != null) {
        BasicText("Sleep stages unavailable for this night.", style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink2))
    }
}

@Composable
internal fun SummaryLine(label: String, value: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        BasicText(label, style = type.body.copy(color = palette.ink2))
        BasicText(value, style = type.bodyStrong.copy(color = palette.ink))
    }
}
