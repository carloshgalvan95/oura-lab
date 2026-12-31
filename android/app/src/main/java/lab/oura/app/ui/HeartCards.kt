package lab.oura.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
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
import lab.oura.app.story.HEART_HIGHLIGHT_DAYS
import lab.oura.app.story.HeartFormat
import lab.oura.app.story.HeartStory
import lab.oura.app.story.StoryFormat
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace

/** Awake heart rate range on Today. Hidden when the snapshot has no heart domain. */
@Composable
fun HeartMiniCard(
    story: HeartStory,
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
        modifier = modifier.testTag("heart-card"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "Heart rate, ${day?.let(HeartFormat::range) ?: "no reading"}. Opens the detail.",
        active = active,
    ) {
        Kicker("Heart rate ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(
            day?.avgAwakeBpm?.let(HeartFormat::bpm) ?: "No reading",
            style = type.metricL.copy(color = if (day?.avgAwakeBpm == null) palette.ink3 else palette.ink),
            maxLines = 1,
        )
        BasicText(
            day?.let(HeartFormat::range) ?: "awake range",
            style = type.caption.copy(color = palette.ink2),
            maxLines = 1,
        )
        Well(Modifier.fillMaxWidth()) {
            HeartRangeChart(story.days.takeLast(14), Modifier.height(OuraLabChart.MiniHeight).fillMaxWidth())
        }
        if (story.early || story.n < 7) EarlyChip()
    }
}

/** Workout minutes of the week on Today. Hidden when the snapshot has no workouts. */
@Composable
fun WorkoutsMiniCard(
    story: HeartStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val end = selected ?: story.days.lastOrNull()?.date ?: return
    val minutes = story.weekMinutes(end)
    val marks = story.workouts.count { !it.date.isBefore(end.minusDays(6)) && !it.date.isAfter(end) }
    StoryCard(
        modifier = modifier.testTag("workouts-card"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "Workouts, ${HeartFormat.minutes(minutes)} this week. Opens the detail.",
        active = active,
    ) {
        Kicker("Workouts ${StoryFormat.MIDDOT} n $marks")
        BasicText(
            if (marks == 0) "No reading" else HeartFormat.minutes(minutes),
            style = type.metricL.copy(color = if (marks == 0) palette.ink3 else palette.ink),
            maxLines = 1,
        )
        BasicText("this week", style = type.caption.copy(color = palette.ink2), maxLines = 1)
        Well(Modifier.fillMaxWidth()) {
            WorkoutWeekChart(story, end, Modifier.height(OuraLabChart.MiniHeight).fillMaxWidth())
        }
        if (story.early || story.n < 7) EarlyChip()
    }
}

/** Workouts finding: weekly time by type and intensity, with n. */
@Composable
fun WorkoutsHighlightsCard(
    story: HeartStory,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val byType = remember(story) { story.minutesByActivity() }
    val byIntensity = remember(story) { story.minutesByIntensity() }
    val n = story.workouts.count {
        val last = story.days.lastOrNull()?.date ?: return@count false
        !it.date.isBefore(last.minusDays((HEART_HIGHLIGHT_DAYS - 1).toLong()))
    }
    StoryCard(
        modifier = modifier.testTag("workouts-highlights"),
        onClick = onOpen,
        description = "Workouts. Opens the detail.",
        active = active,
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Workouts ${StoryFormat.MIDDOT} n $n")
            if (n < 14) EarlyChip()
        }
        BasicText(lab.oura.app.story.StoryCopy.workoutsHighlightsTitle(byType, HEART_HIGHLIGHT_DAYS), style = type.titleCard.copy(color = palette.ink))
        if (byType.isNotEmpty()) {
            Well(Modifier.fillMaxWidth()) {
                WorkoutTypeBars(byType, Modifier.fillMaxWidth().padding(OuraLabSpace.M))
            }
        }
        if (byIntensity.isNotEmpty()) {
            Kicker("By intensity")
            WorkoutIntensityBar(byIntensity)
        }
        BasicText("n $n workouts in the last 28 days.", style = type.caption.copy(color = palette.ink2))
    }
}

/** Last relaxation session before the chosen night, hidden when there is none. */
@Composable
internal fun SessionContextStrip(story: HeartStory, chosen: LocalDate) {
    val session = story.relaxationBefore(chosen) ?: return
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    StoryCard(
        modifier = Modifier.testTag("session-context"),
        description = "Last session before this night.",
    ) {
        Kicker("Session")
        BasicText(
            "${HeartFormat.activityWord(session.sessionType)} ${StoryFormat.MIDDOT} ${HeartFormat.minutes(session.durationMin)}",
            style = type.body.copy(color = palette.ink2),
        )
    }
}
