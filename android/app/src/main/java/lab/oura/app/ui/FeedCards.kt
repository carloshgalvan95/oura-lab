package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import java.time.LocalDate
import java.time.ZoneId
import lab.oura.app.story.AssociationsStory
import lab.oura.app.story.BalanceStory
import lab.oura.app.story.Freshness
import lab.oura.app.story.LagsStory
import lab.oura.app.story.Night
import lab.oura.app.story.RecoveryStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.WeightStory
import lab.oura.app.story.Zone
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSize
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The window of nights on a Today card. */
const val FeedWindow = 28

@Composable
fun StaleBanner(freshness: Freshness, zone: ZoneId, onRefresh: () -> Unit, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shape = RoundedCornerShape(OuraLabRadius.Banner)
    val since = freshness.lastSync?.let { StoryFormat.monthDay(it.atZone(zone).toLocalDate()) }
        ?: freshness.lastNight?.let(StoryFormat::monthDay)
        ?: "an earlier day"
    val sync = freshness.lastSync?.let { "Last sync ${StoryFormat.stamp(it, zone)}" } ?: "Last sync not recorded"
    Row(
        modifier
            .fillMaxWidth()
            .heightIn(min = OuraLabChart.BannerMin)
            .clip(shape)
            .background(palette.ochre.copy(alpha = if (palette.dark) BANNER_FILL_DARK else BANNER_FILL_LIGHT))
            .border(OuraLabStroke.Hairline, palette.ochre, shape)
            .padding(OuraLabSpace.M),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.M),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            BasicText("Not updated since $since", style = type.bodyStrong.copy(color = palette.ink))
            BasicText("$sync ${StoryFormat.MIDDOT} Pull to refresh", style = type.caption.copy(color = palette.ink2))
        }
        PillButton("Refresh", onRefresh, "stale-refresh")
    }
}

private const val BANNER_FILL_LIGHT = 0.08f
private const val BANNER_FILL_DARK = 0.12f

/** The kicker of the recovery card: the day it reads and the n of the story. */
internal fun recoveryKicker(story: RecoveryStory, date: LocalDate?): String {
    val day = date?.let { StoryFormat.dayAndDate(it) }
    return listOfNotNull("Recovery", day, "n ${story.n}").joinToString(" ${StoryFormat.MIDDOT} ")
}

/** What a screen reader hears for the recovery figure of [night] on [date]. */
internal fun recoveryWords(date: LocalDate?, night: Night?): String {
    val day = date?.let { StoryFormat.dayAndDate(it) } ?: "Latest night"
    val index = night?.index
    val zone = night?.zone
    return if (index == null || zone == null) "$day, no reading" else "$day, ${StoryFormat.signed(index, 2)}, ${zone.word} zone"
}

/**
 * The recovery story card: the figure of the day in [selected], the verdict, the chart with that day
 * marked, and the week's change with n. With no [selected] day it reads the latest night.
 */
@Composable
fun RecoveryCard(
    story: RecoveryStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val date = selected ?: story.latest?.date
    val night = story.nightOn(date)
    val index = night?.index
    StoryCard(
        modifier = modifier,
        onClick = onOpen,
        description = "Recovery, ${recoveryWords(date, night)}. Opens the detail.",
        active = active,
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker(recoveryKicker(story, date))
            if (story.early) EarlyChip()
        }
        if (index != null && night.zone != null) {
            Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                BasicText(StoryFormat.signed(index, 2), style = type.metricXl.copy(color = palette.ink))
                ZoneChip(night.zone, Modifier.padding(bottom = OuraLabSpace.Xs))
            }
        } else {
            BasicText("No reading", style = type.metricXl.copy(color = palette.ink3))
        }
        BasicText(StoryCopy.recoveryHeadline(story), style = type.titleCard.copy(color = palette.ink))
        Well {
            Column {
                RecoveryChart(story, FeedWindow, Modifier.height(OuraLabChart.RecoveryHeight), markedDate = date)
                ChartLegend(RecoveryLegend)
            }
        }
        val change = story.weeklyChange?.let { "Weekly change ${StoryFormat.signed(it, 2)}" } ?: "Weekly change needs 6 nights"
        BasicText("$change ${StoryFormat.MIDDOT} n ${story.n}", style = type.caption.copy(color = palette.ink3))
    }
}

@Composable
fun WeightMiniCard(story: WeightStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    StoryCard(modifier = modifier, radius = OuraLabRadius.Mini, onClick = onOpen, description = "Weight. Opens the detail.", active = active) {
        Kicker("Weight ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(story.last?.let(StoryFormat::kg) ?: "No reading", style = type.metricL.copy(color = palette.ink))
        val trend = story.weeklySlope?.let(StoryFormat::weeklyKg)
        if (trend != null) {
            TrendPill(trend)
        } else {
            BasicText("Trend needs more nights", style = type.caption.copy(color = palette.ink2))
        }
        story.source?.let { BasicText(it, style = type.caption.copy(color = palette.ink3), maxLines = 1) }
        Well { WeightChart(story, FeedWindow, Modifier.height(OuraLabChart.MiniHeight)) }
        if (story.early || story.n < 7) EarlyChip()
    }
}

@Composable
fun BalanceMiniCard(story: BalanceStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    StoryCard(modifier = modifier, radius = OuraLabRadius.Mini, onClick = onOpen, description = "Balance. Opens the detail.", active = active) {
        Kicker("Balance ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(story.last?.let(StoryFormat::minutes) ?: "No reading", style = type.metricL.copy(color = palette.ink))
        BasicText("last night", style = type.caption.copy(color = palette.ink2))
        Well { BalanceChart(story, 7, Modifier.height(OuraLabChart.MiniHeight)) }
        if (story.early || story.n < 7) EarlyChip()
    }
}

@Composable
fun AssociationsCard(
    story: AssociationsStory,
    onOpen: (() -> Unit)?,
    modifier: Modifier = Modifier,
    rows: Int = 4,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val n = story.rows.maxOfOrNull { it.n } ?: 0
    StoryCard(modifier = modifier, onClick = onOpen, description = if (onOpen != null) "Associations. Opens the detail." else null, active = active) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Associations ${StoryFormat.MIDDOT} n $n")
            if (story.early) EarlyChip()
        }
        BasicText(StoryCopy.associationsTitle(story), style = type.titleCard.copy(color = palette.ink))
        Well(Modifier.fillMaxWidth()) {
            ForestPlot(story.rows.take(rows), Modifier.padding(OuraLabSpace.M))
        }
        BasicText(StoryFormat.interval(story.intervalLevel), style = type.caption.copy(color = palette.ink3))
        AssociationNote()
    }
}

@Composable
fun LagsCard(story: LagsStory, modifier: Modifier = Modifier, rows: Int = 3) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val n = story.rows.flatMap { it.stones }.maxOfOrNull { it.n } ?: 0
    StoryCard(modifier = modifier, description = null) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Lags ${StoryFormat.MIDDOT} n $n")
            if (story.early) EarlyChip()
        }
        BasicText(StoryCopy.lagsTitle(story), style = type.titleCard.copy(color = palette.ink))
        Well(Modifier.fillMaxWidth()) {
            LagStoneMap(story.rows.take(rows), Modifier.padding(OuraLabSpace.M))
        }
        AssociationNote()
    }
}

/** The strongest association on Today, opening Highlights. */
@Composable
fun TopSignalCard(
    story: AssociationsStory,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val top = story.rows.maxByOrNull { kotlin.math.abs(it.effect) }
    val n = top?.n ?: 0
    StoryCard(
        modifier = modifier.testTag("top-signal"),
        onClick = onOpen,
        description = "Top signal. Opens Highlights.",
        active = active,
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Top signal ${StoryFormat.MIDDOT} n $n")
            if (story.early || top?.early == true) EarlyChip()
        }
        BasicText(StoryCopy.associationsTitle(story), style = type.titleCard.copy(color = palette.ink), maxLines = 2)
        AssociationNote()
    }
}

/** A card that says how many nights are collected before the index is drawn. */
@Composable
fun CalibratingCard(collected: Int, needed: Int, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    StoryCard(modifier = modifier, description = "$collected of $needed nights collected.") {
        Kicker("Calibrating")
        BasicText("$collected of $needed nights collected", style = type.titleCard.copy(color = palette.ink))
        Well(Modifier.fillMaxWidth()) {
            Row(Modifier.fillMaxWidth().padding(OuraLabSpace.M), horizontalArrangement = Arrangement.SpaceEvenly) {
                repeat(needed) { i ->
                    Canvas(Modifier.size(OuraLabSize.StoneSlot).clearAndSetSemantics { }) {
                        drawStone(Zone.Hold, center, palette, 1.4f, hollow = i >= collected, tint = palette.moss)
                    }
                }
            }
        }
        BasicText(
            "Everything is provisional until a week of nights is in.",
            style = type.annotation.copy(color = palette.ink2),
        )
    }
}
