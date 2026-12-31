package lab.oura.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import lab.oura.app.story.ACTIVITY_EARLY_BELOW
import lab.oura.app.story.ActivityDay
import lab.oura.app.story.ActivityFormat
import lab.oura.app.story.ActivityStory
import lab.oura.app.story.Intensity
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.durationWords
import lab.oura.app.story.weekMeans
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabSpace

private fun stepsCallout(day: ActivityDay): String =
    calloutFor(day.date, day.steps?.let { ActivityFormat.stepsWithUnit(it) + if (day.partial) " so far" else "" })

private fun activeCallout(day: ActivityDay): String =
    calloutFor(day.date, day.activeMin?.let { "${durationWords(it)} active" })

private fun stressCallout(day: ActivityDay): String {
    val stress = day.stressMin ?: return calloutFor(day.date, null)
    val recovery = day.recoveryMin?.let { ", recovery ${durationWords(it)}" }.orEmpty()
    return calloutFor(day.date, "stress ${durationWords(stress)}$recovery")
}

private fun dayLabel(day: ActivityDay?, story: ActivityStory, picked: Boolean): String {
    if (day == null) return "Latest day"
    val word = if (!picked && day.date == story.latest?.date) "Latest day" else StoryFormat.fullDay(day.date)
    return word + if (day.partial) " (in progress)" else ""
}

/** The day a detail reads: the one picked on the chart, else the day Today had open, else the latest. */
private fun readDay(shown: List<ActivityDay>, selected: Int?, focusDate: LocalDate?): ActivityDay? =
    selected?.let { shown.getOrNull(it) } ?: focusDate?.let { date -> shown.firstOrNull { it.date == date && it.steps != null } }

/**
 * The activity detail: steps for every day of the range with rest mode shaded, the minutes by
 * intensity, the facts around the chosen day, and the day in 5 minute steps when the snapshot carries
 * it. A day picked on a chart, or the day Today had open, becomes the day on screen.
 */
@Composable
internal fun ActivityDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.activity ?: return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val picked = selected?.let { shown.getOrNull(it) }
    val day = readDay(shown, selected, focusDate) ?: story.latest
    val steps = day?.steps
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    val complete = shown.filter { !it.partial }
    HubDetailLead(
        StoryCopy.stepsDetailTitle(complete.map { it.steps?.toFloat() }),
        DetailHero(
            kicker = StoryCopy.activityKicker(dayLabel(day, story, picked != null), shown.size, shown.count { it.steps != null }),
            numeral = steps?.let(ActivityFormat::steps) ?: "No reading",
            words = if (steps == null) "" else "${StoryFormat.MIDDOT} steps" + if (day.partial) " so far" else "",
        ),
        showNumeral, range, onRange, story.days.size, unit = "days", compact = compact,
    )
    ChartCard {
        ScrubWell(
            shown.size,
            selected,
            picked?.let(::stepsCallout),
            rightMargin = AxisLabelMargin,
            legend = stepsLegend(story),
            chartHeight = chartHeight,
        ) { chartModifier ->
            StepsChart(story, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane)
        }
    }

    if (!compact && shown.any { it.hasIntensity }) {
        ChartCard(StoryCopy.intensityDetailTitle(complete.map { it.activeMin })) {
            ScrubWell(
                shown.size,
                selected,
                picked?.let(::activeCallout),
                rightMargin = AxisLabelMargin,
                legend = intensityLegend(story),
                chartHeight = chartHeight,
            ) { chartModifier ->
                IntensityChart(story, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane)
            }
        }
    }

    if (!compact) StoryCard {
        Kicker("Around the day${day?.let { " ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(it.date)}" }.orEmpty()}")
        if (day == null) {
            BasicText("No reading for this day.", style = type.body.copy(color = palette.ink2))
        } else {
            val parts = buildList {
                day.activeKcal?.let { add("Active calories ${ActivityFormat.kcal(it)}") }
                day.totalKcal?.let { add("Total calories ${ActivityFormat.kcal(it)}") }
                day.walkingM?.let { add("Energy-equivalent distance ${ActivityFormat.km(it)}") }
                Intensity.entries.forEach { band ->
                    day.minutes(band)?.let { add("${durationWords(it)} at ${band.word} intensity") }
                }
                day.sedentaryMin?.let { add("Sedentary time ${durationWords(it)}") }
                day.nonWearMin?.let { add("Time not worn ${durationWords(it)}") }
                if (story.inRest(day.date)) add("Rest mode on this day")
            }
            if (day.hasIntensity) IntensityBar(day)
            BasicText(
                if (parts.isEmpty()) "No other reading for this day."
                else parts.joinToString(" ${StoryFormat.MIDDOT} ").replaceFirstChar { it.uppercase() } + ".",
                style = type.body.copy(color = palette.ink2),
            )
            if (day.partial) BasicText("This day is not over, so its figures are partial.", style = type.caption.copy(color = palette.ink2))
            if (shown.any { it.partial }) {
                BasicText("${complete.size} complete days ${StoryFormat.MIDDOT} today in progress", style = type.caption.copy(color = palette.ink2))
            }
            if (day.walkingM != null) {
                BasicText(WalkingEquivalentNote, style = type.caption.copy(color = palette.ink2), modifier = Modifier.testTag("walking-note"))
            }
        }
    }

    val weeks = weekMeans(story.completeDays.map { it.steps?.toFloat() })
    if (!compact) StoryCard {
        Kicker("What changed this week")
        if (weeks == null) {
            BasicText("Needs 6 days with a step count.", style = type.body.copy(color = palette.ink2))
        } else {
            val change = "${if (weeks.change > 0f) "+" else ""}${ActivityFormat.meanSteps(weeks.change)} steps"
            BasicText(
                "Last 7 days averaged ${ActivityFormat.meanSteps(weeks.recent)} steps (${change} vs the 7 before) ${StoryFormat.MIDDOT} n ${weeks.nRecent}",
                style = type.body.copy(color = palette.ink2),
            )
        }
        if (story.early) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                EarlyChip()
                BasicText("n ${story.n} of $ACTIVITY_EARLY_BELOW days", style = type.caption.copy(color = palette.ink2))
            }
        }
        BasicText("Excludes today (in progress).", style = type.caption.copy(color = palette.ink3))
    }

    val curve = day?.curve?.takeIf { it.hasWear }
    if (!compact && day != null && curve != null) {
        var step by remember(day.date) { mutableStateOf<Int?>(null) }
        StoryCard {
            Kicker("The day in 5 minute steps ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(day.date)}")
            ScrubWell(
                curve.classes.size,
                step,
                step?.let { curveCallout(curve, it) },
                rightMargin = AxisLabelMargin,
                legend = DayCurveLegend,
            ) { chartModifier ->
                DayCurveChart(
                    curve,
                    "The day in 5 minute steps. Height and color follow the activity class.",
                    chartModifier,
                    step,
                    { step = it },
                    OuraLabChart.CalloutLane,
                )
            }
        }
    }
}

/**
 * The stress detail: stress minutes and recovery minutes for every day of the range as diverging bars,
 * Oura's day summary and resilience level for the chosen day, and how the last week compares. It is a
 * daily summary and the note says so. There is no intraday series.
 */
@Composable
internal fun StressDetail(
    feed: StoryFeed,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.activity?.takeIf { it.hasStress } ?: return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shown = story.days.takeLast(range.nights)
    val picked = selected?.let { shown.getOrNull(it) }
    val day = picked ?: story.stressDayFor(focusDate)
    val stress = day?.stressMin
    val label = when {
        day == null -> "Latest day"
        picked != null || day.date != story.latestStress?.date -> StoryFormat.fullDay(day.date)
        else -> "Latest day"
    }
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    val stressValues = shown.map { it.stressMin }
    HubDetailLead(
        StoryCopy.stressDetailTitle(stressValues, shown.map { it.recoveryMin }),
        DetailHero(
            kicker = StoryCopy.activityKicker(label, shown.size, shown.count { it.stressMin != null }),
            numeral = stress?.let(::durationWords) ?: "No reading",
            words = if (stress == null) "" else "${StoryFormat.MIDDOT} stress minutes",
        ),
        showNumeral, range, onRange, story.days.size, unit = "days", compact = compact,
    )
    ChartCard {
        ScrubWell(
            shown.size,
            selected,
            picked?.let(::stressCallout),
            rightMargin = AxisLabelMargin,
            legend = stressLegend(story),
            chartHeight = chartHeight,
        ) { chartModifier ->
            StressChart(story, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane)
        }
        BasicText(StressNote, style = type.annotation.copy(color = palette.ink2), modifier = Modifier.testTag("stress-note"))
    }

    if (!compact) {
        StoryCard {
            Kicker("Around the day${day?.let { " ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(it.date)}" }.orEmpty()}")
            if (day == null) {
                BasicText("No summary for this day.", style = type.body.copy(color = palette.ink2))
            } else {
                if (day.stressMin != null || day.recoveryMin != null) {
                    StressPairBars(day.stressMin, day.recoveryMin)
                }
                val parts = buildList {
                    day.stressMin?.let { add("Stress minutes ${durationWords(it)}") }
                    day.recoveryMin?.let { add("Recovery minutes ${durationWords(it)}") }
                    day.stress?.let { add("Oura day summary ${it.word}") }
                    day.resilience?.let { add("Oura resilience level ${it.word}") }
                    if (story.inRest(day.date)) add("Rest mode on this day")
                }
                BasicText(
                    if (parts.isEmpty()) "No summary for this day."
                    else parts.joinToString(" ${StoryFormat.MIDDOT} ").replaceFirstChar { it.uppercase() } + ".",
                    style = type.body.copy(color = palette.ink2),
                )
            }
        }
    }

    val weeksStress = weekMeans(story.completeDays.map { it.stressMin })
    val weeksRecovery = weekMeans(story.completeDays.map { it.recoveryMin })
    if (!compact) StoryCard {
        Kicker("What changed this week")
        if (weeksStress == null) {
            BasicText("Needs 6 days with a stress summary.", style = type.body.copy(color = palette.ink2))
        } else {
            BasicText(
                "Last 7 days averaged ${durationWords(weeksStress.recent)} of stress, against ${durationWords(weeksStress.before)} in the 7 before ${StoryFormat.MIDDOT} n ${weeksStress.nRecent}",
                style = type.body.copy(color = palette.ink2),
            )
        }
        if (weeksRecovery != null) {
            BasicText(
                "Recovery averaged ${durationWords(weeksRecovery.recent)} in the last 7 days and ${durationWords(weeksRecovery.before)} in the 7 before.",
                style = type.body.copy(color = palette.ink2),
            )
        }
        if (story.stressN < ACTIVITY_EARLY_BELOW) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                EarlyChip()
                BasicText("n ${story.stressN} of $ACTIVITY_EARLY_BELOW days", style = type.caption.copy(color = palette.ink2))
            }
        }
        BasicText("Excludes today (in progress).", style = type.caption.copy(color = palette.ink3))
    }
}
