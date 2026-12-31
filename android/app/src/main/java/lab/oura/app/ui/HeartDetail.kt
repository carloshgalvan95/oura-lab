package lab.oura.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import java.time.LocalDate
import lab.oura.app.story.HeartFormat
import lab.oura.app.story.HeartStory
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat

/** Day heart rate curve with workout and session segments. Selecting a segment highlights it. */
@Composable
internal fun HeartDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    @Suppress("UNUSED_PARAMETER") onScrub: (Int) -> Unit,
) {
    val story = feed.heart ?: return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val picked = selected?.let { shown.getOrNull(it) }
    val day = picked ?: focusDate?.let(story::dayOn) ?: story.latest
    var segment by remember(day?.date) { mutableStateOf<IntRange?>(null) }
    HeroBlock(
        DetailHero(
            kicker = "Heart rate ${StoryFormat.MIDDOT} n ${shown.count { it.avgAwakeBpm != null }}",
            numeral = day?.avgAwakeBpm?.let(HeartFormat::bpm) ?: "No reading",
            words = day?.let(HeartFormat::range)?.let { "${StoryFormat.MIDDOT} $it" } ?: "",
        ),
        showNumeral,
    )
    RangePills(range, onRange, available = story.days.size, unit = "days")
    ChartCard("Awake range") {
        ScrubWell(
            shown.size,
            selected,
            day?.let { calloutFor(it.date, HeartFormat.range(it)) },
            legend = "Min to max awake heart rate. The mark is the mean.",
        ) { chartModifier ->
            HeartRangeChart(shown, chartModifier, selected)
        }
    }
    val curve = day?.curve
    if (day != null && curve != null) {
        val workouts = story.workoutsOn(day.date)
        val sessions = story.sessionsOn(day.date)
        ChartCard("Day curve") {
            HeartDayCurve(curve, Modifier.fillMaxWidth().testTag("heart-day-curve"), highlight = segment)
            workouts.forEachIndexed { index, workout ->
                val rangeOf = segmentHighlight(curve, workout.start, workout.end, day.date, story.stepS)
                SummaryLine(
                    HeartFormat.activityWord(workout.activity),
                    HeartFormat.minutes(workout.durationMin),
                    Modifier
                        .clickable(role = Role.Button) { segment = rangeOf }
                        .testTag("heart-segment-workout-$index"),
                )
            }
            sessions.forEachIndexed { index, session ->
                val end = session.start?.plusMinutes(session.durationMin.toLong())
                val rangeOf = segmentHighlight(curve, session.start, end, day.date, story.stepS)
                SummaryLine(
                    HeartFormat.activityWord(session.sessionType),
                    HeartFormat.minutes(session.durationMin),
                    Modifier
                        .clickable(role = Role.Button) { segment = rangeOf }
                        .testTag("heart-segment-session-$index"),
                )
            }
        }
    }
    StoryCard {
        Kicker("Around the day")
        if (day == null) {
            BasicText("No reading for this day.", style = type.body.copy(color = palette.ink2))
        } else {
            day.minBpm?.let { SummaryLine("Lowest awake", HeartFormat.bpm(it)) }
            day.maxBpm?.let { SummaryLine("Highest awake", HeartFormat.bpm(it)) }
            day.avgAwakeBpm?.let { SummaryLine("Mean awake", HeartFormat.bpm(it)) }
        }
    }
}

/** Workouts detail: week minutes, type and intensity, and the sessions of the window. */
@Composable
internal fun WorkoutsDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    @Suppress("UNUSED_PARAMETER") onScrub: (Int) -> Unit,
) {
    val story = feed.heart ?: return NoReading()
    if (!story.hasWorkouts && !story.hasSessions) return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val day = selected?.let { shown.getOrNull(it) } ?: focusDate?.let(story::dayOn) ?: story.latest
    val end = day?.date ?: story.days.last().date
    val minutes = story.weekMinutes(end)
    HeroBlock(
        DetailHero(
            kicker = "Workouts ${StoryFormat.MIDDOT} n ${story.workouts.size}",
            numeral = HeartFormat.minutes(minutes),
            words = "${StoryFormat.MIDDOT} this week",
        ),
        showNumeral,
    )
    RangePills(range, onRange, available = story.days.size, unit = "days")
    ChartCard("Week minutes") {
        WorkoutWeekChart(story, end, Modifier.fillMaxWidth().height(lab.oura.design.OuraLabChart.DetailHeight))
    }
    val byType = story.minutesByActivity(range.nights)
    if (byType.isNotEmpty()) {
        ChartCard("By type") {
            WorkoutTypeBars(byType)
            byType.forEach { (activity, total) ->
                SummaryLine(HeartFormat.activityWord(activity), HeartFormat.minutes(total))
            }
        }
    }
    val byIntensity = story.minutesByIntensity(range.nights)
    if (byIntensity.isNotEmpty()) {
        StoryCard {
            Kicker("By intensity")
            byIntensity.forEach { (level, total) ->
                SummaryLine(level.replaceFirstChar { it.uppercase() }, HeartFormat.minutes(total))
            }
        }
    }
    if (story.hasSessions) {
        StoryCard {
            Kicker("Sessions ${StoryFormat.MIDDOT} n ${story.sessions.size}")
            story.sessions.takeLast(8).forEach { session ->
                SummaryLine(
                    "${StoryFormat.monthDay(session.date)} ${StoryFormat.MIDDOT} ${HeartFormat.activityWord(session.sessionType)}",
                    HeartFormat.minutes(session.durationMin),
                )
            }
        }
    }
    BasicText(
        "These charts describe workouts and sessions in your own data. They are not a training plan.",
        style = type.caption.copy(color = palette.ink2),
        modifier = Modifier.testTag("workouts-note"),
    )
}
