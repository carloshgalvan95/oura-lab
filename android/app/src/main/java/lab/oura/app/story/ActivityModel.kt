package lab.oura.app.story

import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalTime
import java.util.Locale
import kotlin.math.roundToInt
import lab.oura.app.snapshot.ActivityDomain

/** The fewest days a figure needs before it stops being an early signal. */
const val ACTIVITY_EARLY_BELOW = 14

/** The days the Highlights activity and stress charts draw. */
const val ACTIVITY_HIGHLIGHT_DAYS = 28

/** The three intensity bands Oura reports. Sedentary time and non wear time are not bands of activity. */
enum class Intensity(val word: String) {
    Low("low"),
    Medium("medium"),
    High("high"),
}

/** The day summary of stress, in the word Oura gives it. The app never rates a day itself. */
enum class StressLabel(val code: String, val word: String) {
    Restored("restored", "Restored"),
    Normal("normal", "Normal"),
    Stressful("stressful", "Stressful");

    companion object {
        fun of(code: String?): StressLabel? = entries.firstOrNull { it.code == code }
    }
}

/** Oura's resilience level for a day, in the word Oura gives it. */
enum class ResilienceLevel(val code: String, val word: String) {
    Limited("limited", "Limited"),
    Adequate("adequate", "Adequate"),
    Solid("solid", "Solid"),
    Strong("strong", "Strong"),
    Exceptional("exceptional", "Exceptional");

    companion object {
        fun of(code: String?): ResilienceLevel? = entries.firstOrNull { it.code == code }
    }
}

/**
 * One activity day in 5 minute steps. A class is 0 for no wear, 1 for rest, 2 for inactive, 3 for
 * low, 4 for medium and 5 for high activity. The first step starts [startMin] after local midnight.
 */
data class DayCurve(val classes: List<Int>, val stepMin: Int, val startMin: Int) {
    fun clockAt(step: Int): LocalTime {
        val minutes = (startMin + step * stepMin) % MINUTES_PER_DAY
        return LocalTime.of(minutes / 60, minutes % 60)
    }

    /** True when at least one step carries a class other than no wear. */
    val hasWear: Boolean get() = classes.any { it != 0 }
}

/** One rest mode period. An open period has no end and runs to the last day of the window. */
data class RestPeriod(val start: LocalDate, val end: LocalDate?) {
    fun covers(date: LocalDate): Boolean = !date.isBefore(start) && (end == null || !date.isAfter(end))
}

/** One calendar day of the activity domain. A value the snapshot does not carry is null, never zero. */
data class ActivityDay(
    val date: LocalDate,
    val steps: Int?,
    val activeKcal: Int?,
    val totalKcal: Int?,
    val walkingM: Int?,
    val lowMin: Float?,
    val mediumMin: Float?,
    val highMin: Float?,
    val sedentaryMin: Float?,
    val nonWearMin: Float?,
    val stressMin: Float?,
    val recoveryMin: Float?,
    val stress: StressLabel?,
    val resilience: ResilienceLevel?,
    val partial: Boolean,
    val curve: DayCurve?,
) {
    val hasActivity: Boolean get() = steps != null
    val hasStress: Boolean get() = stressMin != null

    fun minutes(band: Intensity): Float? = when (band) {
        Intensity.Low -> lowMin
        Intensity.Medium -> mediumMin
        Intensity.High -> highMin
    }

    /** The time in the three bands together, or null while any band is missing. */
    val activeMin: Float?
        get() {
            val parts = Intensity.entries.map(::minutes)
            return if (parts.any { it == null }) null else parts.filterNotNull().sum()
        }

    val hasIntensity: Boolean get() = Intensity.entries.any { minutes(it) != null }
}

/** The activity domain as the screens read it, oldest day first, without gaps. */
data class ActivityStory(
    val days: List<ActivityDay>,
    val n: Int,
    val early: Boolean,
    val rest: List<RestPeriod>,
) {
    val latest: ActivityDay? get() = days.lastOrNull { it.hasActivity }

    /** The day of [date], or the latest day with steps when [date] is null. A date with no steps is null. */
    fun dayOn(date: LocalDate?): ActivityDay? =
        if (date == null) latest else days.firstOrNull { it.date == date && it.hasActivity }

    val hasStress: Boolean get() = days.any { it.hasStress }

    /** The days with a stress summary. */
    val stressN: Int get() = days.count { it.hasStress }

    /** The days that are over. The partial day is left out of every mean and every week comparison. */
    val completeDays: List<ActivityDay> get() = days.filter { !it.partial }
    val hasResilience: Boolean get() = days.any { it.resilience != null }
    val hasCurves: Boolean get() = days.any { it.curve?.hasWear == true }
    val hasRest: Boolean get() = rest.isNotEmpty()
    val lastDate: LocalDate? get() = days.lastOrNull()?.date

    fun inRest(date: LocalDate): Boolean = rest.any { it.covers(date) }

    /** The latest day with a stress summary, or null. */
    val latestStress: ActivityDay? get() = days.lastOrNull { it.hasStress }

    /**
     * The day the stress card reads for [selected]. Stress is a daily summary that exists once the
     * day is over, so on the partial day, or after the last day, it is the latest day that has one.
     * Any other day with no summary is null, and the card says so.
     */
    fun stressDayFor(selected: LocalDate?): ActivityDay? {
        if (selected == null) return latestStress
        val day = days.firstOrNull { it.date == selected }
        if (day?.hasStress == true) return day
        val beyond = lastDate?.let { selected.isAfter(it) } ?: false
        return if (day?.partial == true || beyond) latestStress else null
    }

}

/** The words of one 5 minute activity class. */
fun classWord(value: Int): String = when (value) {
    0 -> "not worn"
    1 -> "resting"
    2 -> "inactive"
    3 -> "low"
    4 -> "medium"
    5 -> "high"
    else -> "no reading"
}

/** The mean of one weekday over a window, with the number of days behind it. A weekday with no day has no mean. */
data class WeekdayMean(val weekday: DayOfWeek, val mean: Float?, val n: Int)

/** The mean of each weekday, Monday first, over [points]. A null value is not counted. */
fun weekdayPattern(points: List<Pair<LocalDate, Float?>>): List<WeekdayMean> =
    DayOfWeek.entries.map { weekday ->
        val values = points.filter { it.first.dayOfWeek == weekday }.mapNotNull { it.second }
        WeekdayMean(weekday, if (values.isEmpty()) null else values.average().toFloat(), values.size)
    }

/** How many days carry each Oura stress label, and how many carry any. */
data class StressLabelCounts(val restored: Int, val normal: Int, val stressful: Int) {
    val total: Int get() = restored + normal + stressful

    fun of(label: StressLabel): Int = when (label) {
        StressLabel.Restored -> restored
        StressLabel.Normal -> normal
        StressLabel.Stressful -> stressful
    }
}

fun stressLabelCounts(days: List<ActivityDay>): StressLabelCounts = StressLabelCounts(
    restored = days.count { it.stress == StressLabel.Restored },
    normal = days.count { it.stress == StressLabel.Normal },
    stressful = days.count { it.stress == StressLabel.Stressful },
)

/** Steps, calories and distance in words. */
object ActivityFormat {
    fun steps(value: Int): String = "%,d".format(Locale.US, value)

    fun stepsWithUnit(value: Int): String = "${steps(value)} steps"

    fun kcal(value: Int): String = "${steps(value)} kcal"

    /** The energy-equivalent distance in kilometers with one decimal, for example `6.2 km`. */
    fun km(meters: Int): String = "%.1f km".format(Locale.US, meters / 1000f)

    fun meanSteps(value: Float): String = steps(value.roundToInt())

    /** A nice round ceiling for a step axis: 2,000, 5,000, 10,000, 15,000 and so on. */
    fun stepAxisTop(maxSteps: Float): Float {
        val steps = listOf(2_000f, 5_000f, 10_000f, 15_000f, 20_000f, 30_000f, 40_000f, 60_000f)
        return steps.firstOrNull { it >= maxSteps } ?: (kotlin.math.ceil(maxSteps / 10_000f) * 10_000f)
    }

    /** The step axis tick text: `0`, `5k`, `10k`. */
    fun stepTick(value: Float): String = if (value < 1_000f) "%d".format(Locale.US, value.roundToInt()) else "${(value / 1000f).roundToInt()}k"

    /** A minute axis tick: `0`, `30m`, `2h`. */
    fun minuteTick(value: Float): String {
        val minutes = value.roundToInt()
        return when {
            minutes == 0 -> "0"
            minutes < 60 -> "${minutes}m"
            minutes % 60 == 0 -> "${minutes / 60}h"
            else -> "${minutes / 60}h ${minutes % 60}m"
        }
    }

    /** A nice ceiling for a minute axis, in whole 30 minute steps, never below 60. */
    fun minuteAxisTop(maxMinutes: Float): Float = maxOf(60f, kotlin.math.ceil(maxMinutes / 30f) * 30f)
}

/** The activity domain of a snapshot as a story. Null when it carries no day with a step count. */
internal fun activityStory(domain: ActivityDomain?): ActivityStory? {
    if (domain == null || domain.days.isEmpty()) return null
    val partial = domain.partialDay?.let(::parseDate)
    val days = domain.days.mapIndexedNotNull { i, text ->
        val date = parseDate(text) ?: return@mapIndexedNotNull null
        ActivityDay(
            date = date,
            steps = domain.stepCount.getOrNull(i),
            activeKcal = domain.activeKcal.getOrNull(i),
            totalKcal = domain.totalKcal.getOrNull(i),
            walkingM = domain.walkingEquivalentM.getOrNull(i),
            lowMin = domain.lowMin.getOrNull(i),
            mediumMin = domain.mediumMin.getOrNull(i),
            highMin = domain.highMin.getOrNull(i),
            sedentaryMin = domain.sedentaryMin.getOrNull(i),
            nonWearMin = domain.nonWearMin.getOrNull(i),
            stressMin = domain.stressMin.getOrNull(i),
            recoveryMin = domain.recoveryMin.getOrNull(i),
            stress = StressLabel.of(domain.stressSummary.getOrNull(i)),
            resilience = ResilienceLevel.of(domain.resilienceLevel.getOrNull(i)),
            partial = partial != null && date == partial,
            curve = curveOf(domain, i),
        )
    }.sortedBy { it.date }
    if (days.none { it.hasActivity }) return null
    val n = domain.n.takeIf { it > 0 } ?: days.count { it.hasActivity }
    return ActivityStory(
        days = days,
        n = n,
        early = domain.early || n < ACTIVITY_EARLY_BELOW,
        rest = domain.restModePeriods.mapNotNull(::restPeriod),
    )
}

private fun restPeriod(period: lab.oura.app.snapshot.RestModePeriod): RestPeriod? {
    val start = parseDate(period.start) ?: return null
    val end = period.end?.let(::parseDate)
    return if (end != null && end.isBefore(start)) null else RestPeriod(start, end)
}

private fun curveOf(domain: ActivityDomain, index: Int): DayCurve? {
    val text = domain.class5Min.getOrNull(index)?.takeIf { it.isNotEmpty() } ?: return null
    val step = domain.classStepMin.takeIf { it > 0 } ?: return null
    val classes = ArrayList<Int>(text.length)
    for (code in text) {
        val value = code - '0'
        if (value !in 0..5) return null
        classes += value
    }
    return DayCurve(classes, step, domain.classStartMin)
}
