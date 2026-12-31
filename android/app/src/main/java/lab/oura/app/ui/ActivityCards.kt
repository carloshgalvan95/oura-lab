package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import lab.oura.app.story.ACTIVITY_EARLY_BELOW
import lab.oura.app.story.ACTIVITY_HIGHLIGHT_DAYS
import lab.oura.app.story.ActivityDay
import lab.oura.app.story.ActivityFormat
import lab.oura.app.story.ActivityStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.durationWords
import lab.oura.app.story.stressLabelCounts
import lab.oura.app.story.weekMeans
import lab.oura.app.story.weekdayPattern
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace

/** The note under the figure of the stress card and detail. Oura gives a day summary, never an intraday series. */
const val StressNote = "Oura provides a daily summary, not an intraday stress curve."

/** The label under the energy-equivalent distance. It is derived from active calories, not measured by steps. */
const val WalkingEquivalentNote = "Energy-equivalent distance from Oura, not distance actually walked."

/** What a screen reader hears for the steps of [date]. */
internal fun activityWords(date: LocalDate?, day: ActivityDay?): String {
    val label = date?.let { StoryFormat.dayAndDate(it) } ?: "Latest day"
    val steps = day?.steps ?: return "$label, no reading"
    return "$label, ${ActivityFormat.stepsWithUnit(steps)}" + if (day.partial) " so far" else ""
}

/** What a screen reader hears for the stress minutes of [day], or of [date] when it has no summary. */
internal fun stressWords(date: LocalDate?, day: ActivityDay?): String {
    val label = (day?.date ?: date)?.let { StoryFormat.dayAndDate(it) } ?: "Latest day"
    val minutes = day?.stressMin ?: return "$label, no reading"
    return "$label, stress ${durationWords(minutes)}" + (day.stress?.let { ", Oura says ${it.word}" } ?: "")
}

/**
 * Steps on Today, half the width of the feed. It reads the day of [selected], so a day picked in the 7
 * day strip moves it with the recovery card. A day in progress says so, and a day with no reading says so.
 */
@Composable
fun ActivityMiniCard(
    story: ActivityStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val date = selected ?: story.latest?.date
    val day = story.dayOn(date)
    StoryCard(
        modifier = modifier.testTag("activity-card"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "Activity, ${activityWords(date, day)}. Opens the detail.",
        active = active,
    ) {
        Kicker("Activity ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(
            day?.steps?.let(ActivityFormat::steps) ?: "No reading",
            style = type.metricL.copy(color = if (day == null) palette.ink3 else palette.ink),
            maxLines = 1,
        )
        BasicText(
            when {
                day == null -> date?.let { "no reading on ${StoryFormat.dayAndDate(it)}" } ?: "no day"
                day.partial -> "steps so far"
                else -> "steps"
            },
            style = type.caption.copy(color = palette.ink2),
            maxLines = 1,
        )
        Well(Modifier.fillMaxWidth()) {
            Column(
                Modifier.fillMaxWidth().height(OuraLabChart.MiniHeight).padding(horizontal = OuraLabSpace.M),
                verticalArrangement = Arrangement.Center,
            ) {
                IntensityBar(day)
                Spacer(Modifier.height(OuraLabSpace.S))
                BasicText("active ${day?.activeMin?.let(::durationWords) ?: "no reading"}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
                BasicText(
                    "medium ${day?.mediumMin?.let(::durationWords) ?: "no reading"}",
                    style = type.micro.copy(color = palette.ink3),
                    maxLines = 1,
                )
            }
        }
        if (story.early || story.n < 7) EarlyChip()
    }
}

/**
 * The stress minutes of a day on Today, next to the Oura activity card: stress and recovery minutes
 * as two bars, and the day summary in the word Oura gives it. On a day with no summary yet it reads
 * the latest day that has one and names it.
 */
@Composable
fun StressMiniCard(
    story: ActivityStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
    balance: lab.oura.app.story.BalanceStory? = null,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val day = story.stressDayFor(selected)
    val stress = day?.stressMin
    StoryCard(
        modifier = modifier.testTag("stress-card"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "Stress, ${stressWords(selected, day)}. Opens the detail.",
        active = active,
    ) {
        Kicker((if (balance != null) "Stress & balance" else "Stress") + " ${StoryFormat.MIDDOT} n ${story.stressN}")
        BasicText(
            stress?.let(::durationWords) ?: "No reading",
            style = type.metricL.copy(color = if (stress == null) palette.ink3 else palette.ink),
            maxLines = 1,
        )
        BasicText(
            when {
                day == null -> selected?.let { "no summary on ${StoryFormat.dayAndDate(it)}" } ?: "no day"
                selected != null && day.date != selected -> "stress minutes ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(day.date)}"
                else -> "stress minutes"
            },
            style = type.caption.copy(color = palette.ink2),
            maxLines = 1,
        )
        Well(Modifier.fillMaxWidth()) {
            Column(
                Modifier.fillMaxWidth().height(OuraLabChart.MiniHeight).padding(horizontal = OuraLabSpace.M),
                verticalArrangement = Arrangement.Center,
            ) {
                StressPairBars(stress, day?.recoveryMin)
                Spacer(Modifier.height(OuraLabSpace.S))
                BasicText("recovery ${day?.recoveryMin?.let(::durationWords) ?: "no reading"}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
                BasicText("Oura: ${day?.stress?.word ?: "no label"}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
                balance?.last?.let {
                    BasicText("balance ${StoryFormat.minutes(it)}", style = type.micro.copy(color = palette.ink3), maxLines = 1)
                }
            }
        }
        if (story.stressN < ACTIVITY_EARLY_BELOW) EarlyChip()
    }
}

/** The stacked share of Oura day labels: restored, normal, stressful. */
@Composable
private fun StressLabelBar(labels: lab.oura.app.story.StressLabelCounts) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val parts = listOf(
        Triple("Restored", labels.restored, palette.moss),
        Triple("Normal", labels.normal, palette.stone),
        Triple("Stressful", labels.stressful, palette.clay),
    )
    Column(Modifier.fillMaxWidth().testTag("stress-label-bar"), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        Row(
            Modifier
                .fillMaxWidth()
                .height(OuraLabChart.ZoneBar)
                .clip(RoundedCornerShape(OuraLabRadius.Full)),
            horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs),
        ) {
            parts.forEach { (_, count, color) ->
                if (count > 0) {
                    Box(Modifier.weight(count.toFloat()).fillMaxHeight().background(color))
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.M)) {
            parts.forEach { (word, count, color) ->
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                    Box(Modifier.size(OuraLabSpace.S).clip(RoundedCornerShape(OuraLabRadius.Full)).background(color))
                    BasicText("$word $count", style = type.caption.copy(color = palette.ink2), maxLines = 1)
                }
            }
        }
    }
}

/**
 * The activity finding of Highlights: the last 28 days of steps with rest mode shaded, the last seven
 * days against the seven before, and the mean of each weekday with its n. It describes and does not rate.
 */
@Composable
fun ActivityHighlightsCard(story: ActivityStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val complete = remember(story) { story.completeDays.takeLast(ACTIVITY_HIGHLIGHT_DAYS) }
    val steps = remember(complete) { complete.map { it.steps?.toFloat() } }
    val present = steps.filterNotNull()
    val weeks = remember(story) { weekMeans(story.completeDays.map { it.steps?.toFloat() }) }
    val pattern = remember(complete) { weekdayPattern(complete.map { it.date to it.steps?.toFloat() }) }
    StoryCard(modifier = modifier.testTag("activity-highlights"), onClick = onOpen, description = "Activity. Opens the detail.", active = active) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Activity ${StoryFormat.MIDDOT} n ${story.n}")
            if (story.early) EarlyChip()
        }
        BasicText(
            StoryCopy.activityHighlightsTitle(if (present.isEmpty()) null else present.average().toFloat(), present.size),
            style = type.titleCard.copy(color = palette.ink),
        )
        Well(Modifier.fillMaxWidth()) {
            Column {
                StepsChart(story, ACTIVITY_HIGHLIGHT_DAYS, Modifier.height(OuraLabChart.RecoveryHeight))
                ChartLegend(stepsLegend(story))
            }
        }
        if (weeks == null) {
            BasicText("Needs 6 days with a step count.", style = type.body.copy(color = palette.ink2))
        } else {
            val change = "${if (weeks.change > 0f) "+" else ""}${ActivityFormat.meanSteps(weeks.change)} steps"
            BasicText(
                "Last 7 days averaged ${ActivityFormat.meanSteps(weeks.recent)} steps (${change} vs the 7 before) ${StoryFormat.MIDDOT} n ${weeks.nRecent}",
                style = type.caption.copy(color = palette.ink2),
            )
        }
        Kicker("Mean steps by weekday")
        Well(Modifier.fillMaxWidth()) {
            Column {
                WeekdayBars(
                    pattern, palette.moss, { ActivityFormat.meanSteps(it) },
                    "Mean steps by weekday over the last ${complete.size} days.",
                    Modifier.height(OuraLabChart.RecoveryHeight),
                )
                ChartLegend(WeekdayLegend)
            }
        }
        BasicText("Excludes today (in progress).", style = type.caption.copy(color = palette.ink3))
    }
}

/**
 * The stress finding of Highlights: the last 28 days of stress and recovery minutes with rest mode
 * shaded, the last seven days, the mean of each weekday with its n, and how many days Oura labelled
 * restored, normal and stressful. It is Oura's daily summary and not a series within the day.
 */
@Composable
fun StressHighlightsCard(story: ActivityStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val complete = remember(story) { story.completeDays.takeLast(ACTIVITY_HIGHLIGHT_DAYS) }
    val stress = remember(complete) { complete.map { it.stressMin } }
    val recovery = remember(complete) { complete.map { it.recoveryMin } }
    val stressPresent = stress.filterNotNull()
    val recoveryPresent = recovery.filterNotNull()
    val weeks = remember(story) { weekMeans(story.completeDays.map { it.stressMin }) }
    val pattern = remember(complete) { weekdayPattern(complete.map { it.date to it.stressMin }) }
    val labels = remember(complete) { stressLabelCounts(complete) }
    val early = story.stressN < ACTIVITY_EARLY_BELOW
    StoryCard(modifier = modifier.testTag("stress-highlights"), onClick = onOpen, description = "Stress. Opens the detail.", active = active) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Stress ${StoryFormat.MIDDOT} n ${story.stressN}")
            if (early) EarlyChip()
        }
        BasicText(
            StoryCopy.stressHighlightsTitle(
                if (stressPresent.isEmpty()) null else stressPresent.average().toFloat(),
                if (recoveryPresent.isEmpty()) null else recoveryPresent.average().toFloat(),
                stressPresent.size,
            ),
            style = type.titleCard.copy(color = palette.ink),
        )
        Well(Modifier.fillMaxWidth()) {
            Column {
                StressChart(story, ACTIVITY_HIGHLIGHT_DAYS, Modifier.height(OuraLabChart.RecoveryHeight))
                ChartLegend(stressLegend(story))
            }
        }
        if (weeks == null) {
            BasicText("Needs 6 days with a stress summary.", style = type.body.copy(color = palette.ink2))
        } else {
            BasicText(
                "Last 7 days averaged ${durationWords(weeks.recent)} of stress, against ${durationWords(weeks.before)} in the 7 before ${StoryFormat.MIDDOT} n ${weeks.nRecent}",
                style = type.caption.copy(color = palette.ink2),
            )
        }
        if (labels.total > 0) {
            Kicker("Day summary ${StoryFormat.MIDDOT} n ${labels.total}")
            StressLabelBar(labels)
        }
        Kicker("Mean stress minutes by weekday")
        Well(Modifier.fillMaxWidth()) {
            Column {
                WeekdayBars(
                    pattern, stressColor(palette), ::durationWords,
                    "Mean stress minutes by weekday over the last ${stressPresent.size} days.",
                    Modifier.height(OuraLabChart.RecoveryHeight),
                )
                ChartLegend(WeekdayLegend)
            }
        }
        BasicText(StressNote, style = type.annotation.copy(color = palette.ink2), modifier = Modifier.testTag("stress-note"))
        BasicText("Excludes today (in progress).", style = type.caption.copy(color = palette.ink3))
    }
}

@Composable
private fun ContextChip(label: String, number: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Well))
            .background(palette.well)
            .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.M),
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs),
    ) {
        BasicText(label, style = type.micro.copy(color = palette.ink3), maxLines = 1)
        BasicText(number, style = type.bodyStrong.copy(color = palette.ink), maxLines = 1)
    }
}

/**
 * The day before a night, as a small strip on Nights: its steps, its stress minutes and Oura's day
 * summary. It is context beside the night and says so. A day the snapshot lacks leaves the strip out.
 */
@Composable
internal fun ActivityContextStrip(story: ActivityStory, chosen: LocalDate) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val day = story.days.firstOrNull { it.date == chosen.minusDays(1) } ?: return
    val chips = buildList {
        day.steps?.let { add("Steps" to ActivityFormat.steps(it)) }
        day.stressMin?.let { add("Stress" to durationWords(it)) }
        day.stress?.let { add("Oura summary" to it.word) }
    }
    if (chips.isEmpty()) return
    Column(Modifier.fillMaxWidth().testTag("activity-context"), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        BasicText(
            "Day before ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(day.date)} ${StoryFormat.MIDDOT} context only",
            style = type.caption.copy(color = palette.ink2),
        )
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
            chips.forEach { (label, number) -> ContextChip(label, number, Modifier.weight(1f)) }
        }
    }
}
