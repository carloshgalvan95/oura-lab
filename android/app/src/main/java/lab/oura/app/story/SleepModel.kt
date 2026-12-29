package lab.oura.app.story

import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.roundToInt
import kotlin.math.sqrt
import lab.oura.app.snapshot.SleepDomain

/** One phase of a night, as the snapshot hypnogram codes it: 1 deep, 2 light, 3 REM, 4 awake. */
enum class SleepStage(val code: Char, val word: String) {
    Deep('1', "deep"),
    Light('2', "light"),
    Rem('3', "REM"),
    Awake('4', "awake");

    companion object {
        fun of(code: Char): SleepStage? = entries.firstOrNull { it.code == code }
    }
}

/** The minutes of a night in each stage. */
data class StageMinutes(val deep: Float, val light: Float, val rem: Float, val awake: Float) {
    val total: Float get() = deep + light + rem + awake

    fun of(stage: SleepStage): Float = when (stage) {
        SleepStage.Deep -> deep
        SleepStage.Light -> light
        SleepStage.Rem -> rem
        SleepStage.Awake -> awake
    }
}

/**
 * Decodes a 5 minute phase string. A string that is empty or holds any other code is not a
 * hypnogram, so it is null and nothing is drawn from it.
 */
fun decodeHypnogram(text: String?): List<SleepStage>? {
    if (text.isNullOrEmpty()) return null
    val stages = ArrayList<SleepStage>(text.length)
    for (code in text) stages += SleepStage.of(code) ?: return null
    return stages
}

/** One run of the same stage in a hypnogram: [length] steps starting at step [start]. */
data class StageRun(val stage: SleepStage, val start: Int, val length: Int)

/** The hypnogram as runs of one stage, in time order. */
fun stageRuns(stages: List<SleepStage>): List<StageRun> {
    if (stages.isEmpty()) return emptyList()
    val runs = ArrayList<StageRun>()
    var start = 0
    for (i in 1..stages.size) {
        if (i == stages.size || stages[i] != stages[start]) {
            runs += StageRun(stages[start], start, i - start)
            start = i
        }
    }
    return runs
}

/** One night of the sleep domain. A value the snapshot does not carry is null, never zero. */
data class SleepNight(
    val date: LocalDate,
    val totalMin: Float?,
    val bedStart: OffsetDateTime?,
    val bedEnd: OffsetDateTime?,
    val latencyMin: Float?,
    val efficiencyPct: Float?,
    val deepMin: Float?,
    val lightMin: Float?,
    val remMin: Float?,
    val awakeMin: Float?,
    val napCount: Int?,
    val napMin: Float?,
    val windowStartMin: Int?,
    val windowEndMin: Int?,
    val phases: List<SleepStage>?,
) {
    val hasReading: Boolean get() = totalMin != null

    /** The four stage figures, or null when the snapshot lacks any of them. */
    val stages: StageMinutes?
        get() {
            val deep = deepMin ?: return null
            val light = lightMin ?: return null
            val rem = remMin ?: return null
            val awake = awakeMin ?: return null
            return StageMinutes(deep, light, rem, awake)
        }

    /** The stage at hypnogram step [step], or null with no hypnogram or past its end. */
    fun stageAt(step: Int): SleepStage? = phases?.getOrNull(step)

    /** The clock the bed shows at hypnogram step [step], in the offset the snapshot gave. Null without a bedtime. */
    fun clockAt(step: Int, stepMin: Int): LocalTime? = bedStart?.plusMinutes((step * stepMin).toLong())?.toLocalTime()

    /** The bedtime as minutes after 18:00, so 23:30 and 00:30 sit one hour apart. */
    val bedtimeFromEvening: Int?
        get() = bedStart?.toLocalTime()?.let { Math.floorMod(it.hour * 60 + it.minute - EVENING_START, MINUTES_PER_DAY) }
}

/** The start of the evening, in minutes from midnight, that bedtimes are measured from. */
const val EVENING_START = 18 * 60
const val MINUTES_PER_DAY = 24 * 60

/** The sleep domain as the screens read it, oldest night first. */
data class SleepStory(
    val nights: List<SleepNight>,
    val n: Int,
    val early: Boolean,
    val stepMin: Int,
) {
    val latest: SleepNight? get() = nights.lastOrNull { it.hasReading }

    /** The night of [date], or the latest night with a reading when [date] is null. A date with no night is null. */
    fun nightOn(date: LocalDate?): SleepNight? =
        if (date == null) latest else nights.firstOrNull { it.date == date && it.hasReading }
}

/** The mean of the last seven values against the seven before them, with the count in each. */
data class SleepWeek(val recent: Float, val before: Float, val nRecent: Int, val nBefore: Int) {
    val change: Float get() = recent - before
}

/** The spread of bedtimes over the last seven nights with a bedtime and over the seven before, in minutes. */
data class BedtimeSpread(val recent: Float, val before: Float, val nRecent: Int, val nBefore: Int)

/** What the Highlights card says about sleep. Each part is null until the nights it needs are in. */
data class SleepHighlights(
    val duration: SleepWeek?,
    val bedtime: BedtimeSpread?,
    val n: Int,
    val early: Boolean,
)

/** Mean and range of the sleep durations on screen, with how many nights carry one. */
data class SleepRange(val mean: Float, val low: Float, val high: Float, val n: Int)

fun sleepRange(nights: List<SleepNight>): SleepRange? {
    val totals = nights.mapNotNull { it.totalMin }
    if (totals.isEmpty()) return null
    return SleepRange(totals.average().toFloat(), totals.min(), totals.max(), totals.size)
}

/** Sample standard deviation of [values], or null with fewer than [MIN_SPREAD] of them. */
fun spread(values: List<Float>): Float? {
    if (values.size < MIN_SPREAD) return null
    val mean = values.average()
    val variance = values.sumOf { (it - mean) * (it - mean) } / (values.size - 1)
    return sqrt(variance).toFloat()
}

/** The fewest nights a week needs before its bedtime spread or mean is read. */
const val MIN_SPREAD = 3

/** Duration and bedtime regularity of the last seven nights against the seven before them. */
fun sleepHighlights(story: SleepStory): SleepHighlights {
    val weeks = weekMeans(story.nights.map { it.totalMin })?.let { SleepWeek(it.recent, it.before, it.nRecent, it.nBefore) }
    val withBed = story.nights.filter { it.bedtimeFromEvening != null }
    val recent = withBed.takeLast(7).mapNotNull { it.bedtimeFromEvening?.toFloat() }
    val before = withBed.dropLast(recent.size).takeLast(7).mapNotNull { it.bedtimeFromEvening?.toFloat() }
    val recentSpread = spread(recent)
    val beforeSpread = spread(before)
    val bedtime = if (recentSpread != null && beforeSpread != null) {
        BedtimeSpread(recentSpread, beforeSpread, recent.size, before.size)
    } else {
        null
    }
    return SleepHighlights(weeks, bedtime, story.n, story.early)
}

/**
 * The whole-hour ticks of a duration axis, in hours. The axis runs from the hour at or below the
 * shortest night to the hour at or above the longest, at least two hours tall. A span of up to four
 * hours steps by one, up to eight by two, and more by four, and the top tick is a whole step.
 */
fun sleepAxisHours(values: List<Float?>): List<Int> {
    val hours = values.filterNotNull().map { it / 60f }
    if (hours.isEmpty()) return listOf(0, 4, 8)
    val low = hours.min().toInt()
    var high = ceil(hours.max()).toInt()
    if (high - low < 2) high = low + 2
    val span = high - low
    val step = when {
        span <= 4 -> 1
        span <= 8 -> 2
        else -> 4
    }
    val top = low + ceil(span / step.toFloat()).toInt() * step
    return generateSequence(low) { it + step }.takeWhile { it <= top }.toList()
}

/** Rounds a duration to whole minutes and writes it as `7h 12m`, or `45m` under an hour. */
fun durationWords(minutes: Float): String {
    val total = minutes.roundToInt()
    val sign = if (total < 0) StoryFormat.MINUS else ""
    val magnitude = abs(total)
    val hours = magnitude / 60
    val rest = magnitude % 60
    return if (hours == 0) "$sign${rest}m" else "$sign${hours}h ${"%02d".format(java.util.Locale.US, rest)}m"
}

/** A duration change with its sign: `+17m` for a gain, a minus sign before a loss. A change that rounds to zero has none. */
fun durationChange(minutes: Float): String {
    val total = minutes.roundToInt()
    return if (total > 0) "+" + durationWords(minutes) else durationWords(minutes)
}

/** The wall clock of a minute count from midnight. A negative count is before midnight. */
fun clockOfMinutes(minutes: Int): LocalTime = LocalTime.of(Math.floorMod(minutes, MINUTES_PER_DAY) / 60, Math.floorMod(minutes, MINUTES_PER_DAY) % 60)

/** The sleep domain of a snapshot as a story. Null when the snapshot has no sleep nights. */
internal fun sleepStory(domain: SleepDomain?): SleepStory? {
    if (domain == null || domain.days.isEmpty()) return null
    val nights = domain.days.mapIndexedNotNull { i, day ->
        val date = parseDate(day) ?: return@mapIndexedNotNull null
        SleepNight(
            date = date,
            totalMin = domain.totalSleepMin.getOrNull(i),
            bedStart = domain.bedtimeStart.getOrNull(i)?.let(::parseOffset),
            bedEnd = domain.bedtimeEnd.getOrNull(i)?.let(::parseOffset),
            latencyMin = domain.latencyMin.getOrNull(i),
            efficiencyPct = domain.efficiencyPct.getOrNull(i),
            deepMin = domain.deepMin.getOrNull(i),
            lightMin = domain.lightMin.getOrNull(i),
            remMin = domain.remMin.getOrNull(i),
            awakeMin = domain.awakeMin.getOrNull(i),
            napCount = domain.napCount.getOrNull(i),
            napMin = domain.napMin.getOrNull(i),
            windowStartMin = domain.ouraWindowStartMin.getOrNull(i)?.roundToInt(),
            windowEndMin = domain.ouraWindowEndMin.getOrNull(i)?.roundToInt(),
            phases = decodeHypnogram(domain.hypnogram.getOrNull(i)),
        )
    }.sortedBy { it.date }
    if (nights.isEmpty()) return null
    val present = nights.count { it.hasReading }
    val n = domain.n.takeIf { it > 0 } ?: present
    return SleepStory(
        nights = nights,
        n = n,
        early = domain.early || n < EARLY_BELOW_N,
        stepMin = domain.hypnogramStepMin.takeIf { it > 0 } ?: 5,
    )
}

private fun parseOffset(value: String): OffsetDateTime? = try {
    OffsetDateTime.parse(value)
} catch (_: DateTimeParseException) {
    null
}
