package lab.oura.app.story

import java.time.LocalDate
import java.time.OffsetDateTime
import lab.oura.app.snapshot.HeartDomain
import lab.oura.app.snapshot.SessionFact
import lab.oura.app.snapshot.WorkoutFact

/** Days a heart finding needs before it stops being an early signal. */
const val HEART_EARLY_BELOW = 14

/** Days the Highlights workouts chart draws. */
const val HEART_HIGHLIGHT_DAYS = 28

/** One calendar day of the heart domain. A missing range is null, never zero. */
data class HeartDay(
    val date: LocalDate,
    val minBpm: Int?,
    val maxBpm: Int?,
    val avgAwakeBpm: Int?,
    val curve: List<Int?>?,
)

/** One workout on a day. */
data class WorkoutItem(
    val date: LocalDate,
    val activity: String,
    val durationMin: Float,
    val intensity: String?,
    val kcal: Float?,
    val start: OffsetDateTime?,
    val end: OffsetDateTime?,
)

/** One session on a day. */
data class SessionItem(
    val date: LocalDate,
    val sessionType: String,
    val durationMin: Float,
    val start: OffsetDateTime?,
)

/** Heart rate, workouts and sessions derived from [HeartDomain]. */
data class HeartStory(
    val days: List<HeartDay>,
    val workouts: List<WorkoutItem>,
    val sessions: List<SessionItem>,
    val n: Int,
    val early: Boolean,
    val stepS: Int,
) {
    val latest: HeartDay? get() = days.lastOrNull { it.avgAwakeBpm != null } ?: days.lastOrNull()

    val hasWorkouts: Boolean get() = workouts.isNotEmpty()

    val hasSessions: Boolean get() = sessions.isNotEmpty()

    fun dayOn(date: LocalDate?): HeartDay? = date?.let { chosen -> days.firstOrNull { it.date == chosen } }

    fun workoutsOn(date: LocalDate): List<WorkoutItem> = workouts.filter { it.date == date }

    fun sessionsOn(date: LocalDate): List<SessionItem> = sessions.filter { it.date == date }

    /** Minutes of workouts on [date]. A day with no workout is 0, which the chart draws as a dash. */
    fun minutesOn(date: LocalDate): Float =
        workoutsOn(date).sumOf { it.durationMin.toDouble() }.toFloat()

    /** Minutes of workouts in the [days] ending on [end], inclusive. */
    fun rangeMinutes(end: LocalDate, days: Int): Float {
        val first = end.minusDays((days - 1).toLong())
        return workouts.filter { !it.date.isBefore(first) && !it.date.isAfter(end) }
            .sumOf { it.durationMin.toDouble() }
            .toFloat()
    }

    /** Minutes of workouts in the 7 days ending on [end], inclusive. */
    fun weekMinutes(end: LocalDate): Float = rangeMinutes(end, 7)

    /** Daily workout minutes for the [days] ending on [end], oldest first. */
    fun dailyMinutes(end: LocalDate, days: Int): List<Pair<LocalDate, Float>> =
        ((days - 1) downTo 0).map { offset ->
            val date = end.minusDays(offset.toLong())
            date to minutesOn(date)
        }

    /**
     * Weekly workout minutes for the [days] ending on [end], oldest first. Each bucket is up to 7
     * days and is keyed by the last day of that bucket.
     */
    fun weeklyMinutes(end: LocalDate, days: Int): List<Pair<LocalDate, Float>> {
        val start = end.minusDays((days - 1).toLong())
        val buckets = ArrayList<Pair<LocalDate, Float>>()
        var cursor = start
        while (!cursor.isAfter(end)) {
            val bucketEnd = minOf(cursor.plusDays(6), end)
            val total = workouts
                .filter { !it.date.isBefore(cursor) && !it.date.isAfter(bucketEnd) }
                .sumOf { it.durationMin.toDouble() }
                .toFloat()
            buckets += bucketEnd to total
            cursor = bucketEnd.plusDays(1)
        }
        return buckets
    }

    /** Workouts whose day falls in the [days] ending on [end], inclusive. */
    fun workoutsIn(end: LocalDate, days: Int): Int {
        val first = end.minusDays((days - 1).toLong())
        return workouts.count { !it.date.isBefore(first) && !it.date.isAfter(end) }
    }

    /** Workout minutes by activity over [days] ending on the latest day. */
    fun minutesByActivity(days: Int = HEART_HIGHLIGHT_DAYS): List<Pair<String, Float>> {
        val last = this.days.lastOrNull()?.date ?: return emptyList()
        val first = last.minusDays((days - 1).toLong())
        return workouts
            .filter { !it.date.isBefore(first) && !it.date.isAfter(last) }
            .groupBy { it.activity }
            .map { (activity, items) -> activity to items.sumOf { it.durationMin.toDouble() }.toFloat() }
            .sortedByDescending { it.second }
    }

    /** Workout minutes by intensity over [days]. A workout with no intensity is left out. */
    fun minutesByIntensity(days: Int = HEART_HIGHLIGHT_DAYS): List<Pair<String, Float>> {
        val last = this.days.lastOrNull()?.date ?: return emptyList()
        val first = last.minusDays((days - 1).toLong())
        return listOf("easy", "moderate", "hard").mapNotNull { level ->
            val total = workouts
                .filter { it.intensity == level && !it.date.isBefore(first) && !it.date.isAfter(last) }
                .sumOf { it.durationMin.toDouble() }
                .toFloat()
            if (total > 0f) level to total else null
        }
    }

    /** The last relaxation session that ended before [night], if the snapshot carries one. */
    fun relaxationBefore(night: LocalDate): SessionItem? =
        sessions
            .filter { it.sessionType.contains("relax", ignoreCase = true) || it.sessionType.contains("breath", ignoreCase = true) }
            .filter { !it.date.isAfter(night) }
            .maxByOrNull { it.start ?: OffsetDateTime.MIN }
}

/** Builds a [HeartStory] when the snapshot carries a heart domain with at least one day. */
fun heartStory(domain: HeartDomain?): HeartStory? {
    if (domain == null || domain.days.isEmpty()) return null
    val days = domain.days.mapIndexedNotNull { index, text ->
        val date = runCatching { LocalDate.parse(text) }.getOrNull() ?: return@mapIndexedNotNull null
        HeartDay(
            date = date,
            minBpm = domain.hrMinBpm.getOrNull(index),
            maxBpm = domain.hrMaxBpm.getOrNull(index),
            avgAwakeBpm = domain.hrAvgAwakeBpm.getOrNull(index),
            curve = domain.hr5Min.getOrNull(index),
        )
    }
    if (days.isEmpty()) return null
    return HeartStory(
        days = days,
        workouts = domain.workouts.mapNotNull(::workoutItem),
        sessions = domain.sessions.mapNotNull(::sessionItem),
        n = domain.n,
        early = domain.early || domain.n < HEART_EARLY_BELOW,
        stepS = domain.hrStepS,
    )
}

private fun workoutItem(fact: WorkoutFact): WorkoutItem? {
    val date = runCatching { LocalDate.parse(fact.day) }.getOrNull() ?: return null
    if (fact.activity.isBlank()) return null
    val start = runCatching { OffsetDateTime.parse(fact.start) }.getOrNull()
    val end = runCatching { OffsetDateTime.parse(fact.end) }.getOrNull()
    return WorkoutItem(date, fact.activity, fact.durationMin, fact.intensity, fact.kcal, start, end)
}

private fun sessionItem(fact: SessionFact): SessionItem? {
    val date = runCatching { LocalDate.parse(fact.day) }.getOrNull() ?: return null
    if (fact.sessionType.isBlank()) return null
    val start = runCatching { OffsetDateTime.parse(fact.start) }.getOrNull()
    return SessionItem(date, fact.sessionType, fact.durationMin, start)
}

/** Display helpers for heart rate and workout minutes. */
object HeartFormat {
    fun bpm(value: Int): String = "$value bpm"

    fun range(day: HeartDay): String? {
        val low = day.minBpm ?: return null
        val high = day.maxBpm ?: return null
        return "$low to $high bpm"
    }

    fun minutes(value: Float): String = durationWords(value)

    fun activityWord(activity: String): String =
        activity.replace('_', ' ').replaceFirstChar { it.uppercase() }

    /** A bpm axis tick: the whole number, with no unit, so the labels stay short. */
    fun bpmTick(value: Float): String = "%d".format(java.util.Locale.US, kotlin.math.round(value).toInt())
}

/**
 * The bpm axis of a heart chart: the readings padded by 4 bpm, then rounded out to a multiple of 10.
 * An empty list keeps a 40 to 120 scale so a chart with no reading still has a frame.
 */
fun heartDomain(values: List<Int>): Pair<Float, Float> {
    if (values.isEmpty()) return 40f to 120f
    val low = values.min()
    val high = values.max()
    val floor = ((low - 4).coerceAtLeast(0) / 10) * 10
    var ceil = ((high + 4 + 9) / 10) * 10
    if (ceil <= floor) ceil = floor + 10
    return floor.toFloat() to ceil.toFloat()
}
