package lab.oura.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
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
import lab.oura.app.story.HeartDay
import lab.oura.app.story.HeartFormat
import lab.oura.app.story.HeartStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabSpace

private fun heartDayLabel(day: HeartDay?, story: HeartStory, picked: Boolean): String {
    if (day == null) return "Latest day"
    return if (!picked && day.date == story.latest?.date) "Latest day" else StoryFormat.fullDay(day.date)
}

private fun rangeCallout(day: HeartDay): String = calloutFor(day.date, HeartFormat.range(day))

/** Day heart rate curve with workout and session segments. Selecting a segment highlights it. */
@Composable
internal fun HeartDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.heart ?: return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val picked = selected?.let { shown.getOrNull(it) }
    val day = picked ?: focusDate?.let(story::dayOn) ?: story.latest
    var segment by remember(day?.date) { mutableStateOf<IntRange?>(null) }
    var step by remember(day?.date) { mutableStateOf<Int?>(null) }
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(
        StoryCopy.heartRangeTitle(shown),
        DetailHero(
            kicker = StoryCopy.activityKicker(
                heartDayLabel(day, story, picked != null),
                shown.size,
                shown.count { it.avgAwakeBpm != null },
            ),
            numeral = day?.avgAwakeBpm?.let(HeartFormat::bpm) ?: "No reading",
            words = day?.let(HeartFormat::range)?.let { "${StoryFormat.MIDDOT} $it" } ?: "",
        ),
        showNumeral, range, onRange, story.days.size, unit = "days", compact = compact,
    )
    ChartCard {
        ScrubWell(
            shown.size,
            selected,
            picked?.let(::rangeCallout),
            rightMargin = AxisLabelMargin,
            legend = HeartRangeLegend,
            chartHeight = chartHeight,
        ) { chartModifier ->
            HeartRangeChart(shown, chartModifier, selected, detail = true, onScrub = onScrub, topLane = OuraLabChart.CalloutLane)
        }
    }
    val curve = day?.curve
    if (!compact && day != null && curve != null) {
        val workouts = story.workoutsOn(day.date)
        val sessions = story.sessionsOn(day.date)
        val workoutRanges = workouts.mapNotNull { workout ->
            segmentHighlight(curve, workout.start, workout.end, day.date, story.stepS)
        }
        val sessionRanges = sessions.mapNotNull { session ->
            val end = session.start?.plusMinutes(session.durationMin.toLong())
            segmentHighlight(curve, session.start, end, day.date, story.stepS)
        }
        ChartCard(StoryCopy.heartCurveTitle(day.date, workouts.isNotEmpty(), sessions.isNotEmpty())) {
            ScrubWell(
                curve.size,
                step,
                step?.let { heartCurveCallout(curve, it, story.stepS) },
                rightMargin = AxisLabelMargin,
                legend = heartCurveLegend(workouts.isNotEmpty(), sessions.isNotEmpty()),
            ) { chartModifier ->
                HeartDayCurve(
                    curve,
                    chartModifier,
                    stepS = story.stepS,
                    workoutRanges = workoutRanges,
                    sessionRanges = sessionRanges,
                    highlight = segment,
                    selected = step,
                    onScrub = { step = it },
                    topLane = OuraLabChart.CalloutLane,
                )
            }
            workouts.forEachIndexed { index, workout ->
                val rangeOf = segmentHighlight(curve, workout.start, workout.end, day.date, story.stepS)
                BasicText(
                    "${HeartFormat.activityWord(workout.activity)} ${StoryFormat.MIDDOT} ${HeartFormat.minutes(workout.durationMin)}",
                    style = type.body.copy(color = palette.ink2),
                    modifier = Modifier
                        .clickable(role = Role.Button) { segment = rangeOf }
                        .testTag("heart-segment-workout-$index"),
                )
            }
            sessions.forEachIndexed { index, session ->
                val end = session.start?.plusMinutes(session.durationMin.toLong())
                val rangeOf = segmentHighlight(curve, session.start, end, day.date, story.stepS)
                BasicText(
                    "${HeartFormat.activityWord(session.sessionType)} ${StoryFormat.MIDDOT} ${HeartFormat.minutes(session.durationMin)}",
                    style = type.body.copy(color = palette.ink2),
                    modifier = Modifier
                        .clickable(role = Role.Button) { segment = rangeOf }
                        .testTag("heart-segment-session-$index"),
                )
            }
        }
    }
    if (!compact) {
        StoryCard {
            Kicker("Around the day${day?.let { " ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(it.date)}" }.orEmpty()}")
            if (day == null) {
                BasicText("No reading for this day.", style = type.body.copy(color = palette.ink2))
            } else {
                val parts = listOfNotNull(
                    day.minBpm?.let { "lowest awake ${HeartFormat.bpm(it)}" },
                    day.maxBpm?.let { "highest ${HeartFormat.bpm(it)}" },
                    day.avgAwakeBpm?.let { "mean ${HeartFormat.bpm(it)}" },
                )
                BasicText(
                    if (parts.isEmpty()) "No reading for this day." else parts.joinToString(" ${StoryFormat.MIDDOT} ")
                        .replaceFirstChar { it.uppercase() } + ".",
                    style = type.body.copy(color = palette.ink2),
                )
            }
        }
    }
}

/** Workouts detail: week minutes, type and intensity, and the sessions of the window. */
@Composable
internal fun WorkoutsDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    @Suppress("UNUSED_PARAMETER") focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.heart ?: return NoReading()
    if (!story.hasWorkouts && !story.hasSessions) return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val window = shown.size.coerceAtLeast(1)
    val end = shown.lastOrNull()?.date ?: story.days.last().date
    val weekly = window > 28
    val minutes = story.rangeMinutes(end, window)
    val chartDays = if (weekly) story.weeklyMinutes(end, window) else story.dailyMinutes(end, window)
    val chartIndex = selected?.let { index ->
        val date = shown.getOrNull(index)?.date ?: return@let null
        if (weekly) {
            chartDays.indexOfLast { !it.first.isBefore(date) && it.first.minusDays(6) <= date }.takeIf { it >= 0 }
        } else {
            chartDays.indexOfFirst { it.first == date }.takeIf { it >= 0 }
        }
    }
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    HubDetailLead(
        StoryCopy.workoutsRangeTitle(minutes, window),
        DetailHero(
            kicker = StoryCopy.workoutsKicker(window, story.workoutsIn(end, window)),
            numeral = HeartFormat.minutes(minutes),
            words = "${StoryFormat.MIDDOT} over $window days",
        ),
        showNumeral, range, onRange, story.days.size, unit = "days", compact = compact,
    )
    ChartCard {
        ScrubWell(
            chartDays.size,
            chartIndex,
            chartIndex?.let { index ->
                val (date, dayMinutes) = chartDays[index]
                calloutFor(date, if (dayMinutes > 0f) HeartFormat.minutes(dayMinutes) else null)
            },
            rightMargin = AxisLabelMargin,
            legend = if (weekly) "Bars: weekly workout minutes ${StoryFormat.MIDDOT} Dash: no workout" else WorkoutsWeekLegend,
            chartHeight = chartHeight,
        ) { chartModifier ->
            WorkoutWeekChart(
                story,
                end,
                chartModifier,
                selected = chartIndex,
                detail = true,
                onScrub = { index ->
                    val date = chartDays.getOrNull(index)?.first ?: return@WorkoutWeekChart
                    val mapped = shown.indexOfFirst { it.date == date }
                    if (mapped >= 0) onScrub(mapped)
                },
                topLane = OuraLabChart.CalloutLane,
                window = window,
                weekly = weekly,
            )
        }
    }
    val byType = story.minutesByActivity(window)
    if (!compact && byType.isNotEmpty()) {
        ChartCard(StoryCopy.workoutsTypeTitle(byType, window)) {
            Well(Modifier.fillMaxWidth()) {
                WorkoutTypeBars(
                    byType,
                    Modifier.fillMaxWidth().padding(OuraLabSpace.M),
                    detail = true,
                )
            }
        }
    }
    val byIntensity = story.minutesByIntensity(window)
    if (!compact && byIntensity.isNotEmpty()) {
        StoryCard {
            Kicker("By intensity")
            WorkoutIntensityBar(byIntensity)
        }
    }
    if (!compact && story.hasSessions) {
        StoryCard {
            Kicker("Sessions ${StoryFormat.MIDDOT} n ${story.sessions.size}")
            story.sessions.takeLast(8).forEach { session ->
                BasicText(
                    "${StoryFormat.monthDay(session.date)} ${StoryFormat.MIDDOT} ${HeartFormat.activityWord(session.sessionType)} ${StoryFormat.MIDDOT} ${HeartFormat.minutes(session.durationMin)}",
                    style = type.body.copy(color = palette.ink2),
                )
            }
        }
    }
    if (!compact) {
        BasicText(
            "These charts describe workouts and sessions in your own data. They are not a training plan.",
            style = type.caption.copy(color = palette.ink2),
            modifier = Modifier.testTag("workouts-note"),
        )
    }
}
