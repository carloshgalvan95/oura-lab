package lab.oura.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import kotlin.math.roundToInt
import lab.oura.app.story.SleepNight
import lab.oura.app.story.SleepStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.durationChange
import lab.oura.app.story.durationWords
import lab.oura.app.story.sleepHighlights
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace

/** The bed and wake clock of a night, for example `22:45 to 06:10`, or null when the snapshot lacks either. */
fun bedWindow(night: SleepNight?): String? {
    val start = night?.bedStart?.toLocalTime() ?: return null
    val end = night.bedEnd?.toLocalTime() ?: return null
    return "${StoryFormat.clock(start)} to ${StoryFormat.clock(end)}"
}

/** What a screen reader hears for the sleep figure of [night] on [date]. */
internal fun sleepWords(date: LocalDate?, night: SleepNight?): String {
    val day = date?.let { StoryFormat.dayAndDate(it) } ?: "Latest night"
    val total = night?.totalMin ?: return "$day, no reading"
    return "$day, ${durationWords(total)}"
}

/**
 * The sleep card of Today, half the width of the feed beside Balance. It reads the night of [selected],
 * so a day picked in the 7 day strip moves it with the recovery card. A day with no night says so.
 */
@Composable
fun SleepMiniCard(
    story: SleepStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val date = selected ?: story.latest?.date
    val night = story.nightOn(date)
    StoryCard(
        modifier = modifier.testTag("sleep-card"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "Sleep, ${sleepWords(date, night)}. Opens the detail.",
        active = active,
    ) {
        Kicker("Sleep ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(night?.totalMin?.let(::durationWords) ?: "No reading", style = type.metricL.copy(color = palette.ink))
        BasicText(
            bedWindow(night) ?: date?.let { "no night on ${StoryFormat.dayAndDate(it)}" } ?: "no night",
            style = type.caption.copy(color = palette.ink2),
        )
        Well(Modifier.fillMaxWidth()) {
            Column(
                Modifier.fillMaxWidth().height(OuraLabChart.MiniHeight).padding(horizontal = OuraLabSpace.M),
                verticalArrangement = Arrangement.Center,
            ) {
                StageBar(night?.stages)
                val stages = night?.stages
                Spacer(Modifier.height(OuraLabSpace.S))
                BasicText("deep ${stages?.deep?.let(::durationWords) ?: "no reading"}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
                BasicText("REM ${stages?.rem?.let(::durationWords) ?: "no reading"}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
            }
        }
        if (story.early || story.n < 7) EarlyChip()
    }
}

/**
 * The sleep finding of Highlights: the last 14 nights as a duration chart, the last seven nights
 * against the seven before them, and how much bedtime moved in each week. Every figure carries its n.
 */
@Composable
fun SleepHighlightsCard(story: SleepStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val highlights = remember(story) { sleepHighlights(story) }
    StoryCard(modifier = modifier, onClick = onOpen, description = "Sleep. Opens the detail.", active = active) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Sleep ${StoryFormat.MIDDOT} n ${story.n}")
            if (story.early) EarlyChip()
        }
        BasicText(StoryCopy.sleepHighlightsTitle(highlights), style = type.titleCard.copy(color = palette.ink))
        Well(Modifier.fillMaxWidth()) {
            Column {
                SleepDurationChart(story.nights, story.n, story.early, HighlightNights, Modifier.height(OuraLabChart.RecoveryHeight))
                ChartLegend(SleepLegend)
            }
        }
        val stages = story.latest?.stages
        if (stages != null) {
            StageBar(stages)
            StageLegend(stages)
        }
        val week = highlights.duration
        if (week == null) {
            BasicText("Needs 6 nights with a reading.", style = type.body.copy(color = palette.ink2))
        } else {
            val change = durationChange(week.change)
            BasicText(
                "Last 7 nights averaged ${durationWords(week.recent)} (${change} vs the 7 before) ${StoryFormat.MIDDOT} n ${week.nRecent}",
                style = type.caption.copy(color = palette.ink2),
            )
        }
        val bedtime = highlights.bedtime
        if (bedtime == null) {
            BasicText("Bedtime regularity needs 3 nights with a bedtime in each week.", style = type.body.copy(color = palette.ink2))
        } else {
            BasicText(
                "Bedtime spread was ${bedtime.recent.roundToInt()} min in the last 7 nights and ${bedtime.before.roundToInt()} min in the 7 before.",
                style = type.caption.copy(color = palette.ink2),
            )
        }
        BasicText("Excludes nights with no reading.", style = type.caption.copy(color = palette.ink3))
    }
}

/** The nights the Highlights sleep chart draws. */
const val HighlightNights = 14
