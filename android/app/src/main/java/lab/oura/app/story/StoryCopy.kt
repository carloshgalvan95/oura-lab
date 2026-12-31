package lab.oura.app.story

import java.time.LocalDate
import kotlin.math.abs

/** Titles that state the finding. They use observational words and never claim a cause. */
object StoryCopy {
    private const val CLEAR = 0.1f
    private const val SLOPE_STEADY = 0.005f

    fun associationsTitle(story: AssociationsStory): String {
        val top = story.rows.firstOrNull() ?: return "No associations yet"
        val outcome = story.outcome.ifBlank { "recovery index" }.replaceFirstChar { it.lowercase() }
        if (abs(top.effect) < CLEAR) return "No clear association with $outcome"
        val direction = if (top.effect > 0f) "higher" else "lower"
        return "${top.label} is associated with a $direction $outcome"
    }

    fun lagsTitle(story: LagsStory): String {
        val best = story.rows
            .flatMap { row -> row.stones.filter { it.rho != null }.map { row to it } }
            .maxByOrNull { (_, stone) -> abs(stone.rho ?: 0f) }
            ?: return "No lag readings yet"
        val (row, stone) = best
        val rho = stone.rho ?: 0f
        if (abs(rho) < CLEAR) return "No lagged pattern stands out"
        val together = if (rho > 0f) "moved together" else "moved in opposite directions"
        return "${row.predictor} and ${row.outcome} $together${lagPhrase(stone.lag)}"
    }

    fun lagPhrase(lag: Int): String = when (lag) {
        0 -> " on the same day"
        1 -> " at a 1 day lag"
        else -> " at a $lag day lag"
    }

    fun weightTitle(story: WeightStory): String {
        val slope = story.weeklySlope ?: return "Weight over the last nights"
        if (abs(slope) < SLOPE_STEADY) return "Weight has been steady"
        val direction = if (slope > 0f) "up" else "down"
        return "Weight is trending $direction ${StoryFormat.plain(abs(slope), 2)} kg per week"
    }

    fun balanceTitle(story: BalanceStory): String {
        val values = story.values.takeLast(28).filterNotNull()
        if (values.isEmpty()) return "Balance has no readings yet"
        val mean = values.average().toFloat()
        return "Balance averaged ${StoryFormat.minutes(mean)} over ${values.size} nights"
    }

    /** The kicker of a detail hero. The n is the nights in the range on screen, so it follows the range pills. */
    fun detailKicker(label: String, windowNights: Int, n: Int): String =
        "$label ${StoryFormat.MIDDOT} last $windowNights nights ${StoryFormat.MIDDOT} n $n"

    /** The recovery detail headline: how many nights of the range sit in the zone of the night on screen. */
    fun recoveryDetailTitle(share: ZoneShare, zone: Zone?): String =
        if (zone == null || share.total == 0) "No nights with a reading in this range"
        else "${share.count(zone)} of ${share.total} nights in the ${zone.word} zone"

    fun balanceDetailTitle(split: BalanceSplit): String =
        if (split.total == 0) "Balance has no readings in this range"
        else "${split.positive} of ${split.total} nights ended with recovery ahead of stress"

    /** The Highlights headline for sleep: how the last seven nights ran against the seven before. */
    fun sleepHighlightsTitle(highlights: SleepHighlights): String {
        val week = highlights.duration ?: return "Sleep over the last nights"
        if (abs(week.change) < SLEEP_STEADY_MIN) return "Sleep has been steady week over week"
        val word = if (week.change > 0f) "longer" else "shorter"
        return "Sleep ran ${durationWords(abs(week.change))} $word than the week before"
    }

    /** The headline of the duration chart: the mean and the nights behind it. */
    fun sleepDurationTitle(range: SleepRange?): String =
        if (range == null) "No sleep readings in this range"
        else "Sleep averaged ${durationWords(range.mean)} over ${range.n} nights"

    /** The headline of the hypnogram card, from the stage minutes of the night on screen. */
    fun hypnogramTitle(night: SleepNight?): String {
        val stages = night?.stages
        return when {
            night == null || !night.hasReading -> "No reading for this night"
            night.phases == null -> "No hypnogram for this night"
            stages == null -> "The night in 5 minute steps"
            else -> "${durationWords(stages.deep)} deep and ${durationWords(stages.rem)} REM"
        }
    }

    private const val SLEEP_STEADY_MIN = 10f

    /** The Highlights headline for the vitals: the first metric with a 7 and a 28 night mean, against that 28 night mean. */
    fun vitalsHighlightsTitle(trends: List<VitalTrend>): String {
        val lead = trends.firstOrNull { it.change != null } ?: return "Heart and recovery over the last nights"
        val change = lead.change ?: return "Heart and recovery over the last nights"
        if (isSteady(lead.metric, change)) return "${lead.metric.label} has been steady against its 28-night mean"
        val word = if (change > 0f) "higher" else "lower"
        return "${lead.metric.label} ran ${VitalFormat.amount(lead.metric, change)} $word than its 28-night mean"
    }

    /** The headline of the vitals trend: the mean of the range on screen and the nights behind it. */
    fun vitalDetailTitle(metric: VitalMetric, values: List<Float?>): String {
        val present = values.filterNotNull()
        if (present.isEmpty()) return "No ${metric.label} readings in this range"
        val mean = present.average().toFloat()
        val phrase = when (metric) {
            VitalMetric.Hrv -> "HRV"
            VitalMetric.NightHr -> "Lowest heart rate"
            VitalMetric.Breathing -> "Breathing rate"
            VitalMetric.Temperature -> "Temperature deviation"
        }
        return "$phrase averaged ${VitalFormat.value(metric, mean)} over ${present.size} nights"
    }

    /** One narrative line for a vital trend: the last 7 nights, the change, and the personal range. */
    fun vitalTrendLine(trend: VitalTrend): String {
        val metric = trend.metric
        val recent = trend.recent ?: return "${metric.label} needs 3 nights in the last 7."
        val against = trend.change?.let { change ->
            if (isSteady(metric, change)) {
                " (steady against the 28-night mean)"
            } else {
                val word = if (change > 0f) "up" else "down"
                " ($word ${VitalFormat.amount(metric, change)} vs the 28-night mean)"
            }
        }.orEmpty()
        val typical = trend.band?.let { " ${StoryFormat.MIDDOT} typical ${VitalFormat.band(metric, it)}" }.orEmpty()
        return "Last 7 nights: ${VitalFormat.value(metric, recent)}$against$typical ${StoryFormat.MIDDOT} n ${trend.nRecent}"
    }

    /** The kicker of an activity or stress detail. The n is the days with a reading in the range on screen. */
    fun activityKicker(label: String, windowDays: Int, n: Int): String =
        "$label ${StoryFormat.MIDDOT} last $windowDays days ${StoryFormat.MIDDOT} n $n"

    /** The kicker of the workouts detail. The hero is the window total, so the kicker names that window. */
    fun workoutsKicker(windowDays: Int, n: Int): String =
        "last $windowDays days ${StoryFormat.MIDDOT} n $n"

    /** The Highlights headline for steps: the mean of the complete days and the days behind it. */
    fun activityHighlightsTitle(mean: Float?, n: Int): String =
        if (mean == null) "Activity over the last days" else "Steps averaged ${ActivityFormat.meanSteps(mean)} a day over $n days"

    /** The headline of the steps chart: the mean of the complete days in the range on screen. */
    fun stepsDetailTitle(values: List<Float?>): String {
        val present = values.filterNotNull()
        if (present.isEmpty()) return "No step readings in this range"
        return "Steps averaged ${ActivityFormat.meanSteps(present.average().toFloat())} a day over ${present.size} days"
    }

    /** The headline of the intensity chart: the mean time in the three bands together. */
    fun intensityDetailTitle(active: List<Float?>): String {
        val present = active.filterNotNull()
        if (present.isEmpty()) return "No intensity readings in this range"
        return "Active time averaged ${durationWords(present.average().toFloat())} a day over ${present.size} days"
    }

    /** The Highlights headline for stress: the mean stress minutes, with the mean recovery minutes when carried. */
    fun stressHighlightsTitle(stress: Float?, recovery: Float?, n: Int): String {
        if (stress == null) return "Stress over the last days"
        val against = recovery?.let { " against ${durationWords(it)} of recovery" }.orEmpty()
        return "Stress averaged ${durationWords(stress)} a day$against over $n days"
    }

    /** The headline of the stress chart: the means of the range on screen. */
    fun stressDetailTitle(stress: List<Float?>, recovery: List<Float?>): String {
        val present = stress.filterNotNull()
        if (present.isEmpty()) return "No stress readings in this range"
        val rest = recovery.filterNotNull()
        val against = if (rest.isEmpty()) "" else " against ${durationWords(rest.average().toFloat())} of recovery"
        return "Stress averaged ${durationWords(present.average().toFloat())} a day$against over ${present.size} days"
    }

    fun recoveryHeadline(story: RecoveryStory): String = story.verdict.ifBlank { "Recovery over the last nights" }

    /** The headline of the awake range chart: the lowest and highest awake readings in the range on screen. */
    fun heartRangeTitle(days: List<HeartDay>): String {
        val present = days.filter { it.minBpm != null && it.maxBpm != null }
        if (present.isEmpty()) return "No awake heart rate readings in this range"
        val low = present.minOf { it.minBpm!! }
        val high = present.maxOf { it.maxBpm!! }
        return "Awake heart rate ranged $low to $high bpm over ${present.size} days"
    }

    /** The headline of the day curve: the day on screen and which segments are marked. */
    fun heartCurveTitle(date: LocalDate, hasWorkouts: Boolean, hasSessions: Boolean): String {
        val day = StoryFormat.monthDay(date)
        val marks = when {
            hasWorkouts && hasSessions -> ", with workouts and sessions marked"
            hasWorkouts -> ", with workouts marked"
            hasSessions -> ", with sessions marked"
            else -> ""
        }
        return "Heart rate on $day$marks"
    }

    /** The headline of the workout minutes chart: the time of the range on screen. */
    fun workoutsRangeTitle(minutes: Float, days: Int): String {
        if (minutes <= 0f) return "No workout time over $days days"
        return "Workout time was ${durationWords(minutes)} over $days days"
    }

    /** The Highlights headline for workouts: the activity with the most minutes, and n. */
    fun workoutsHighlightsTitle(rows: List<Pair<String, Float>>, days: Int): String {
        val top = rows.firstOrNull() ?: return "No workouts in the last $days days"
        return "${HeartFormat.activityWord(top.first)} made up the most workout time over $days days"
    }

    /** The headline of the type bars: the activity with the most minutes in the range on screen. */
    fun workoutsTypeTitle(rows: List<Pair<String, Float>>, days: Int): String {
        val top = rows.firstOrNull() ?: return "No workout time by type in this range"
        return "${HeartFormat.activityWord(top.first)} made up the most workout time over $days days"
    }
}
