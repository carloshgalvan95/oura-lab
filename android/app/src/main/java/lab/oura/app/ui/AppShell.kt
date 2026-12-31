package lab.oura.app.ui

import androidx.activity.compose.BackHandler
import lab.oura.app.live.LiveState
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.border
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.FiniteAnimationSpec
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.material3.adaptive.layout.AnimatedPane
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffold
import androidx.compose.material3.adaptive.layout.PaneAdaptedValue
import androidx.compose.material3.adaptive.layout.PaneScaffoldDirective
import androidx.compose.material3.adaptive.layout.ThreePaneScaffoldValue
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import java.time.ZoneId
import lab.oura.app.story.Freshness
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.calendarCells
import lab.oura.app.story.resolveDay
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The widest the Account column grows on an expanded window, so its lines stay short. */
internal val AccountColumnMax = OuraLabChart.AccountColumnMax

/** The four places of the app. */
enum class Destination(val label: String) {
    Today("Today"),
    Highlights("Highlights"),
    Nights("Nights"),
    Account("Account"),
}

/**
 * The app frame. A phone gets a vertical feed above a fixed 76 dp bar. The expanded window gets an
 * 80 dp rail and a list and detail pair around a crease centered on the fold. A detail on a phone
 * takes the whole screen and hides the bar.
 */
@Composable
fun AppShell(
    feed: StoryFeed,
    freshness: Freshness,
    zone: ZoneId,
    theme: ThemePreference,
    onTheme: (ThemePreference) -> Unit,
    live: LiveAccount?,
    refreshing: Boolean,
    onRefresh: () -> Unit,
    windowWidth: Dp,
    posture: Posture,
    modifier: Modifier = Modifier,
    startAt: Destination = Destination.Today,
    startDetail: DetailKind? = null,
    startDay: LocalDate? = null,
    startFilter: HighlightFilter = HighlightFilter.All,
    startNight: LocalDate? = null,
    startVital: VitalMetric = VitalMetric.Hrv,
) {
    val sizeClass = OuraLabSizeClass.fromWidth(windowWidth.value)
    var destination by rememberSaveable { mutableStateOf(startAt) }
    var detail by rememberSaveable { mutableStateOf(startDetail) }
    var todayDay by rememberSaveable { mutableStateOf(startDay?.toEpochDay()) }
    var nightDay by rememberSaveable { mutableStateOf(startNight?.toEpochDay()) }
    var filter by rememberSaveable { mutableStateOf(startFilter) }
    var vital by rememberSaveable { mutableStateOf(startVital) }
    val recovery = feed.recovery
    val latestDate = recovery?.latest?.date
    val todayDate = resolveDay(todayDay?.let(LocalDate::ofEpochDay), recovery?.let { story -> calendarCells(story.nights, 7).map { it.first } }.orEmpty(), latestDate)
    val nightDate = resolveDay(nightDay?.let(LocalDate::ofEpochDay), recovery?.let { story -> calendarCells(story.nights, 28).map { it.first } }.orEmpty(), latestDate)

    val expanded = sizeClass == OuraLabSizeClass.EXPANDED
    val paneDetail = if (expanded) detail ?: DetailKind.Recovery else null

    val tab: FiniteAnimationSpec<Float> = if (LocalReducedMotion.current) OuraLabMotion.reduced() else OuraLabMotion.tab()
    val content: @Composable (Dp?) -> Unit = { margin ->
        Crossfade(targetState = destination, animationSpec = tab, label = "tab") { shown ->
            when (shown) {
                Destination.Today -> TodayScreen(
                    feed, freshness, zone, todayDate, { todayDay = it.toEpochDay() }, { detail = it },
                    refreshing, onRefresh,
                    posture = posture.takeIf { !expanded } ?: Posture.Unfolded,
                    marginOverride = margin,
                    activeDetail = paneDetail,
                    onVital = { vital = it; detail = DetailKind.NightVitals },
                    activeVital = vital,
                )
                Destination.Highlights -> HighlightsScreen(
                    feed, filter, { filter = it }, { detail = it }, marginOverride = margin, activeDetail = paneDetail,
                )
                Destination.Nights -> NightsScreen(
                    feed, nightDate, { nightDay = it.toEpochDay() }, marginOverride = margin, showSummary = !expanded,
                )
                Destination.Account -> AccountScreen(
                    feed, freshness, zone, theme, onTheme, live,
                    modifier = if (margin == null) Modifier else Modifier.widthIn(max = AccountColumnMax),
                    onActed = { destination = Destination.Today },
                    inPane = margin != null,
                    marginOverride = margin,
                )
            }
        }
    }

    val notice = live?.state?.let(::shellNotice)
    var dismissedNotice by rememberSaveable { mutableStateOf<String?>(null) }
    LaunchedEffect(notice) { if (notice == null) dismissedNotice = null }

    Box(modifier.fillMaxSize().testTag("shell")) {
        if (expanded && destination == Destination.Account && posture !is Posture.Tabletop) {
            Row(Modifier.fillMaxSize()) {
                NavRail(destination, { destination = it })
                Box(
                    Modifier.weight(1f).fillMaxHeight().padding(horizontal = OuraLabSpace.MarginExpanded),
                    contentAlignment = Alignment.TopCenter,
                ) { content(OuraLabSpace.S0) }
            }
        } else if (expanded) {
            ExpandedShell(
                destination = destination,
                onDestination = { destination = it },
                windowWidth = windowWidth,
                posture = posture,
                listPane = { content(OuraLabSpace.S0) },
                detailPane = {
                    if (destination == Destination.Nights) {
                        NightPane(feed, nightDate)
                    } else {
                        DetailScreen(
                            paneDetail ?: DetailKind.Recovery, feed, onBack = null, focusDate = todayDate,
                            marginOverride = OuraLabSpace.S0, vital = vital, onVital = { vital = it },
                            compact = posture is Posture.Tabletop,
                        )
                    }
                },
            )
        } else {
            BackHandler(enabled = detail != null) { detail = null }
            val open = detail
            if (open != null) {
                DetailScreen(open, feed, onBack = { detail = null }, focusDate = todayDate, vital = vital, onVital = { vital = it })
            } else {
                Box(Modifier.fillMaxSize()) {
                    content(null)
                    BarFade(Modifier.align(Alignment.BottomCenter))
                    NavBar(destination, { destination = it }, Modifier.align(Alignment.BottomCenter))
                }
            }
        }
        if (notice != null && notice != dismissedNotice && destination != Destination.Account) {
            val barHeight = if (expanded || detail != null) OuraLabSpace.S0 else OuraLabSpace.NavHeight
            val side = OuraLabSizeClass.marginFor(windowWidth.value) + if (expanded) OuraLabSpace.RailWidth else OuraLabSpace.S0
            ShellNotice(
                text = notice,
                warn = live.state.offline,
                onDismiss = { dismissedNotice = notice },
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(start = side, end = OuraLabSizeClass.marginFor(windowWidth.value), bottom = barHeight + navigationBarBottom() + OuraLabSpace.S),
            )
        }
    }
}

/**
 * What a screen other than Account says about the live state: the offline notice, or the note the
 * last action left, such as the return from Oura. Account always shows both in its own card.
 */
internal fun shellNotice(state: LiveState.Ready): String? = if (state.offline) OfflineNotice else state.notice

/** A raised notice above the bar. It is polite for a screen reader and goes away on Dismiss. */
@Composable
internal fun ShellNotice(text: String, warn: Boolean, onDismiss: () -> Unit, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shape = RoundedCornerShape(OuraLabRadius.Banner)
    Row(
        modifier
            .fillMaxWidth()
            .widthIn(max = AccountColumnMax)
            .cardShadow(OuraLabRadius.Banner)
            .clip(shape)
            .background(palette.tile)
            .border(OuraLabStroke.Hairline, if (warn) palette.ochre else palette.hairline, shape)
            .padding(start = OuraLabSpace.L)
            .semantics { liveRegion = LiveRegionMode.Polite }
            .testTag("shell-notice"),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        BasicText(text, style = type.caption.copy(color = if (warn) palette.ink else palette.ink2), modifier = Modifier.weight(1f).padding(vertical = OuraLabSpace.M))
        Box(
            Modifier
                .heightIn(min = OuraLabSpace.TouchTarget)
                .clip(RoundedCornerShape(OuraLabRadius.Full))
                .clickable(role = Role.Button, onClick = onDismiss)
                .padding(horizontal = OuraLabSpace.L)
                .testTag("shell-notice-dismiss"),
            contentAlignment = Alignment.Center,
        ) { BasicText("Dismiss", style = type.bodyStrong.copy(color = palette.ink)) }
    }
}

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
private fun ExpandedShell(
    destination: Destination,
    onDestination: (Destination) -> Unit,
    windowWidth: Dp,
    posture: Posture,
    listPane: @Composable () -> Unit,
    detailPane: @Composable () -> Unit,
) {
    if (posture is Posture.Tabletop) {
        TabletopShell(destination, onDestination, posture, listPane, detailPane)
        return
    }
    val plan = panePlan(windowWidth, posture)
    val directive = PaneScaffoldDirective(
        maxHorizontalPartitions = 2,
        horizontalPartitionSpacerSize = plan.crease,
        maxVerticalPartitions = 1,
        verticalPartitionSpacerSize = OuraLabSpace.S0,
        defaultPanePreferredWidth = plan.list,
        excludedBounds = emptyList(),
    )
    val value = ThreePaneScaffoldValue(
        primary = PaneAdaptedValue.Expanded,
        secondary = PaneAdaptedValue.Expanded,
        tertiary = PaneAdaptedValue.Hidden,
    )
    Row(Modifier.fillMaxSize()) {
        NavRail(destination, onDestination)
        ListDetailPaneScaffold(
            directive = directive,
            value = value,
            modifier = Modifier.weight(1f).padding(start = plan.margin, end = plan.margin).testTag("list-detail"),
            listPane = { AnimatedPane(Modifier.preferredWidth(plan.list)) { listPane() } },
            detailPane = { AnimatedPane { detailPane() } },
        )
    }
}

/** The rail, then the finding above the hinge and the list below it, around a horizontal crease. */
@Composable
private fun TabletopShell(
    destination: Destination,
    onDestination: (Destination) -> Unit,
    posture: Posture.Tabletop,
    listPane: @Composable () -> Unit,
    detailPane: @Composable () -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxSize().testTag("tabletop")) {
        val plan = tabletopPlan(maxHeight, posture)
        Row(Modifier.fillMaxSize()) {
            NavRail(destination, onDestination)
            Column(Modifier.weight(1f).padding(horizontal = OuraLabSpace.MarginExpanded)) {
                Box(Modifier.fillMaxWidth().height(plan.top)) { detailPane() }
                Spacer(Modifier.height(plan.crease))
                Box(Modifier.fillMaxWidth().weight(1f)) { listPane() }
            }
        }
    }
}

/**
 * One nav glyph, drawn inside a square box with a single stroke weight and round caps, so the four
 * icons read as a family. The box keeps half a stroke of room, so no edge is clipped.
 */
private fun DrawScope.drawNavIcon(destination: Destination, color: Color) {
    val weight = OuraLabStroke.NavIcon.toPx()
    val stroke = Stroke(width = weight, cap = StrokeCap.Round, join = StrokeJoin.Round)
    val inset = weight / 2f
    val w = size.width
    val h = size.height
    when (destination) {
        Destination.Today -> {
            drawCircle(color, radius = w / 2f - inset, center = center, style = stroke)
            drawCircle(color, radius = w * 0.14f, center = center)
        }
        Destination.Highlights -> {
            listOf(0.22f to 0.35f, 0.5f to 0.8f, 0.78f to 0.55f).forEach { (x, fill) ->
                val bottom = h - inset
                drawLine(color, Offset(w * x, bottom), Offset(w * x, bottom - fill * (h - 2 * inset)), weight, StrokeCap.Round)
            }
        }
        Destination.Nights -> {
            val gap = w * 0.16f
            val cell = (w - 2 * inset - gap) / 2f
            listOf(0f, 1f).forEach { column ->
                listOf(0f, 1f).forEach { row ->
                    drawRoundRect(
                        color,
                        Offset(inset + column * (cell + gap), inset + row * (cell + gap)),
                        Size(cell, cell),
                        CornerRadius(cell * 0.3f),
                        style = stroke,
                    )
                }
            }
        }
        Destination.Account -> {
            drawCircle(color, radius = w * 0.2f, center = Offset(w / 2f, h * 0.32f), style = stroke)
            drawArc(
                color,
                startAngle = 180f,
                sweepAngle = 180f,
                useCenter = false,
                topLeft = Offset(inset, h * 0.62f),
                size = Size(w - 2 * inset, h * 0.5f),
                style = stroke,
            )
        }
    }
}

@Composable
private fun NavItem(
    destination: Destination,
    selected: Boolean,
    onSelect: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val ink = if (selected) palette.navActivePillFg else palette.ink2
    Column(
        modifier
            .clickable(role = Role.Tab, onClick = onSelect)
            .semantics(mergeDescendants = true) {
                contentDescription = destination.label
                this.selected = selected
            }
            .testTag("nav-${destination.name.lowercase()}"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Box(
            Modifier
                .size(width = OuraLabSpace.S5xl, height = OuraLabSpace.S3xl)
                .clip(RoundedCornerShape(OuraLabRadius.Full))
                .background(if (selected) palette.navActivePillBg else Color.Transparent),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(Modifier.size(lab.oura.design.OuraLabSize.NavIcon).clearAndSetSemantics { }) { drawNavIcon(destination, ink) }
        }
        BasicText(destination.label, style = type.micro.copy(color = ink))
    }
}

/** A short fade from the screen into the ground color right above the bar, so a card never ends in a hard cut. */
@Composable
private fun BarFade(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    Box(
        modifier
            .padding(bottom = OuraLabSpace.NavHeight + navigationBarBottom())
            .fillMaxWidth()
            .height(OuraLabSpace.S3xl)
            .background(Brush.verticalGradient(listOf(Color.Transparent, palette.ground)))
            .testTag("bar-fade"),
    )
}

/** The fixed 76 dp bar of a phone. It sits on the ground edge and clears the system bar. */
@Composable
fun NavBar(selected: Destination, onSelect: (Destination) -> Unit, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    Box(
        modifier
            .fillMaxWidth()
            .background(palette.tile)
            .drawBehind {
                drawLine(palette.hairline, Offset.Zero, Offset(size.width, 0f), OuraLabStroke.Hairline.toPx())
            }
            .testTag("nav-bar"),
    ) {
        Row(Modifier.navigationBarsPadding().height(OuraLabSpace.NavHeight).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Destination.entries.forEach { item ->
                NavItem(item, item == selected, { onSelect(item) }, Modifier.weight(1f).fillMaxHeight())
            }
        }
    }
}

/** The 80 dp rail of the expanded window. */
@Composable
fun NavRail(selected: Destination, onSelect: (Destination) -> Unit, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    Column(
        modifier
            .width(OuraLabSpace.RailWidth)
            .fillMaxHeight()
            .background(palette.tile)
            .statusBarsPadding()
            .navigationBarsPadding()
            .testTag("nav-rail"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S, Alignment.CenterVertically),
    ) {
        Destination.entries.forEach { item ->
            NavItem(item, item == selected, { onSelect(item) }, Modifier.fillMaxWidth().height(OuraLabSpace.S5xl))
        }
    }
}
