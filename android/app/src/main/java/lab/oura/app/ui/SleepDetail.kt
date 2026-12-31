package lab.oura.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import java.time.LocalDate
import kotlin.math.roundToInt
import lab.oura.app.story.SleepNight
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.clockOfMinutes
import lab.oura.app.story.durationWords
import lab.oura.app.story.sleepRange
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabSpace

/** The window Oura reports for a night, as a clock span, or null when the snapshot has none. */
fun ouraWindow(night: SleepNight?): String? {
    val start = night?.windowStartMin ?: return null
    val end = night.windowEndMin ?: return null
    return "${StoryFormat.clock(clockOfMinutes(start))} to ${StoryFormat.clock(clockOfMinutes(end))}"
}

/** The naps of a night's day: none, or how many and how long. Null when the snapshot has no figure. */
fun napWords(night: SleepNight?): String? {
    val count = night?.napCount ?: return null
    if (count == 0) return "none"
    val minutes = night.napMin?.let { " ${StoryFormat.MIDDOT} ${durationWords(it)}" }.orEmpty()
    return "$count$minutes"
}

/**
 * The sleep detail: the night in 5 minute steps with a scrub that reads the time and the stage, the
 * split of the night by stage, time asleep over the range, and the facts around the night. A night
 * picked on the duration chart, or the day Today had open, becomes the night on screen.
 */
@Composable
internal fun SleepDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.sleep ?: return NoReading()
    val shown = story.nights.takeLast(range.nights)
    val present = shown.count { it.hasReading }
    val picked = selected?.let { shown.getOrNull(it) }
    val day = picked?.date ?: focusDate ?: story.latest?.date
    val night = story.nightOn(day)
    val label = if (day != null && day != story.latest?.date) StoryFormat.fullDay(day) else "Latest night"
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(
        StoryCopy.hypnogramTitle(night),
        DetailHero(
            kicker = StoryCopy.detailKicker(label, shown.size, present),
            numeral = night?.totalMin?.let(::durationWords) ?: "No reading",
            words = bedWindow(night)?.let { "${StoryFormat.MIDDOT} $it" } ?: "",
        ),
        showNumeral, range, onRange, story.nights.size, compact = compact,
    )

    var step by remember(night?.date) { mutableStateOf<Int?>(null) }
    val haptic = LocalHapticFeedback.current
    val stage = night?.let { found -> step?.let(found::stageAt) }
    LaunchedEffect(stage) { if (stage != null) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove) }
    ChartCard {
        if (night?.phases != null) {
            ScrubWell(
                night.phases.size,
                step,
                step?.let { stepCallout(night, it, story.stepMin) },
                rightMargin = AxisLabelMargin,
                legend = HypnogramLegend,
                chartHeight = chartHeight,
            ) { chartModifier ->
                Hypnogram(night, story.stepMin, chartModifier, step, { step = it }, OuraLabChart.CalloutLane)
            }
        }
        if (night?.stages != null) {
            Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                StageBar(night.stages)
                StageLegend(night.stages)
            }
        }
    }

    if (!compact) ChartCard(StoryCopy.sleepDurationTitle(sleepRange(shown))) {
        ScrubWell(
            shown.size,
            selected,
            picked?.let { calloutFor(it.date, it.totalMin?.let(::durationWords)) },
            rightMargin = AxisLabelMargin,
            legend = SleepLegend,
            chartHeight = chartHeight,
        ) { chartModifier ->
            SleepDurationChart(story.nights, story.n, story.early, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane)
        }
    }

    if (!compact) {
        StoryCard {
            Kicker("Around the night")
            if (night == null) {
                BasicText("No reading for this night.", style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2))
            } else {
                val parts = listOfNotNull(
                    night.latencyMin?.let { "fell asleep in ${it.roundToInt()} min" },
                    night.efficiencyPct?.let { "efficiency ${it.roundToInt()}%" },
                    napWords(night)?.let { "naps that day $it" },
                    ouraWindow(night)?.let { "Oura-reported window $it" },
                )
                BasicText(
                    if (parts.isEmpty()) "No other reading for this night."
                    else parts.joinToString(" ${StoryFormat.MIDDOT} ").replaceFirstChar { it.uppercase() } + ".",
                    style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2),
                )
            }
        }
    }
}
