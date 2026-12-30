package lab.oura.app.story

import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException
import kotlin.math.abs
import lab.oura.app.snapshot.NightVitalsDomain

/** The four night vitals the hub reads. */
enum class VitalMetric(
    val label: String,
    val short: String,
    val unit: String,
    val decimals: Int,
    val signed: Boolean,
    val steady: Float,
) {
    Hrv("HRV", "HRV", "ms", 0, false, 1f),
    NightHr("Night HR", "Night HR", "bpm", 0, false, 0.5f),
    Breathing("Breathing", "Breathing", "br/min", 1, false, 0.1f),
    Temperature("Temperature", "Temp", "\u00B0C", 1, true, 0.05f),
}

/** The fewest present values a personal range or a 28 night trend needs before it stops being an early signal. */
const val VITALS_EARLY_BELOW = 14

/** A personal range: where this person's own nights sit. It is descriptive and never a threshold. */
data class VitalBand(val low: Float, val high: Float)

/** The 5 minute samples of one night, starting at [start] and [stepS] seconds apart. A sample is null when missing. */
data class Overnight(val start: OffsetDateTime, val stepS: Int, val hr: List<Int?>?, val hrv: List<Int?>?) {
    fun samples(metric: VitalMetric): List<Int?>? = when (metric) {
        VitalMetric.Hrv -> hrv
        VitalMetric.NightHr -> hr
        else -> null
    }

    val steps: Int get() = maxOf(hr?.size ?: 0, hrv?.size ?: 0)
    val hasCurves: Boolean get() = !hr.isNullOrEmpty() || !hrv.isNullOrEmpty()
}

/** One night of the vitals domain. A value the snapshot does not carry is null, never zero. */
data class VitalNight(
    val date: LocalDate,
    val hrv: Float?,
    val lowestHr: Float?,
    val lowestHrAt: OffsetDateTime?,
    val breath: Float?,
    val temp: Float?,
    val tempTrend: Float?,
    val overnight: Overnight?,
) {
    val hasReading: Boolean get() = hrv != null || lowestHr != null || breath != null || temp != null

    fun value(metric: VitalMetric): Float? = when (metric) {
        VitalMetric.Hrv -> hrv
        VitalMetric.NightHr -> lowestHr
        VitalMetric.Breathing -> breath
        VitalMetric.Temperature -> temp
    }

    /** The clock of the lowest heart rate in the offset the snapshot gave, or null when it is not carried. */
    val lowestHrClock: LocalTime? get() = lowestHrAt?.toLocalTime()
}

/** The vitals domain as the screens read it, oldest night first. */
data class VitalsStory(
    val nights: List<VitalNight>,
    val n: Int,
    val early: Boolean,
    val bands: Map<VitalMetric, VitalBand>,
) {
    val latest: VitalNight? get() = nights.lastOrNull { it.hasReading }

    fun band(metric: VitalMetric): VitalBand? = bands[metric]

    fun values(metric: VitalMetric): List<Float?> = nights.map { it.value(metric) }

    /** The night of [date], or the latest night with a reading when [date] is null. A date with no night is null. */
    fun nightOn(date: LocalDate?): VitalNight? =
        if (date == null) latest else nights.firstOrNull { it.date == date && it.hasReading }

    /** True when any night carries this metric. */
    fun has(metric: VitalMetric): Boolean = nights.any { it.value(metric) != null }
}

/** Where the last seven nights sit against the personal range of a metric. */
enum class BandPosition(val words: String) {
    Inside("inside your personal range"),
    Above("above your personal range"),
    Below("below your personal range"),
}

/**
 * The last seven nights of a metric against its last 28, with how many nights each side holds. The
 * range is the one the snapshot carries. A trend is an early signal below 14 nights in the 28.
 */
data class VitalTrend(
    val metric: VitalMetric,
    val recent: Float?,
    val nRecent: Int,
    val longMean: Float?,
    val nLong: Int,
    val band: VitalBand?,
) {
    val early: Boolean get() = nLong < VITALS_EARLY_BELOW
    val change: Float? get() = if (recent != null && longMean != null) recent - longMean else null

    val position: BandPosition?
        get() {
            val value = recent ?: return null
            val range = band ?: return null
            return when {
                value > range.high -> BandPosition.Above
                value < range.low -> BandPosition.Below
                else -> BandPosition.Inside
            }
        }
}

/** The nights a recent mean needs before it is read. */
const val MIN_RECENT_VITALS = 3

/** The nights the long mean needs before it is read. */
const val MIN_LONG_VITALS = 7

fun vitalTrend(story: VitalsStory, metric: VitalMetric): VitalTrend {
    val values = story.values(metric)
    val recent = values.takeLast(7).filterNotNull()
    val long = values.takeLast(28).filterNotNull()
    return VitalTrend(
        metric = metric,
        recent = if (recent.size >= MIN_RECENT_VITALS) recent.average().toFloat() else null,
        nRecent = recent.size,
        longMean = if (long.size >= MIN_LONG_VITALS) long.average().toFloat() else null,
        nLong = long.size,
        band = story.band(metric),
    )
}

/** The metrics the snapshot carries any value for, in reading order. */
fun carriedMetrics(story: VitalsStory): List<VitalMetric> = VitalMetric.entries.filter(story::has)

/** Number words for a vital. The minus sign is U+2212. A temperature deviation always carries its sign. */
object VitalFormat {
    /** The figure with its unit: `54 ms`, `+0.1 \u00B0C`. */
    fun value(metric: VitalMetric, value: Float, fine: Boolean = false): String = "${number(metric, value, fine)} ${metric.unit}"

    fun number(metric: VitalMetric, value: Float, fine: Boolean = false): String {
        val decimals = if (metric == VitalMetric.Temperature && fine) 2 else metric.decimals
        return if (metric.signed) StoryFormat.signed(value, decimals) else StoryFormat.plain(value, decimals)
    }

    /** A change in the unit of the metric, always signed. */
    fun change(metric: VitalMetric, value: Float): String {
        val decimals = if (metric == VitalMetric.Temperature) 2 else metric.decimals
        return "${StoryFormat.signed(value, decimals)} ${metric.unit}"
    }

    /** A size without a sign, for a phrase that already says higher or lower: `3 ms`, `0.12 \u00B0C`. */
    fun amount(metric: VitalMetric, value: Float): String {
        val decimals = if (metric == VitalMetric.Temperature) 2 else metric.decimals
        return "${StoryFormat.plain(abs(value), decimals)} ${metric.unit}"
    }

    fun band(metric: VitalMetric, band: VitalBand): String =
        "${number(metric, band.low)} to ${number(metric, band.high)} ${metric.unit}"

    /** The clock the lowest heart rate happened at, for example `03:25`. */
    fun clock(night: VitalNight): String? = night.lowestHrClock?.let(StoryFormat::clock)
}

/** The vitals domain of a snapshot as a story. Null when it carries no night with a vital. */
internal fun vitalsStory(domain: NightVitalsDomain?): VitalsStory? {
    if (domain == null || domain.days.isEmpty()) return null
    val nights = domain.days.mapIndexedNotNull { i, day ->
        val date = parseDate(day) ?: return@mapIndexedNotNull null
        VitalNight(
            date = date,
            hrv = domain.averageHrvMs.getOrNull(i),
            lowestHr = domain.lowestHrBpm.getOrNull(i),
            lowestHrAt = domain.lowestHrAt.getOrNull(i)?.let(::parseOffset),
            breath = domain.averageBreath.getOrNull(i),
            temp = domain.temperatureDeviationC.getOrNull(i),
            tempTrend = domain.temperatureTrendDeviationC.getOrNull(i),
            overnight = overnightOf(domain, i),
        )
    }.sortedBy { it.date }
    if (nights.none { it.hasReading }) return null
    val n = domain.n.takeIf { it > 0 } ?: nights.count { it.hasReading }
    return VitalsStory(
        nights = nights,
        n = n,
        early = domain.early || n < EARLY_BELOW_N,
        bands = bandsOf(domain),
    )
}

private fun overnightOf(domain: NightVitalsDomain, index: Int): Overnight? {
    val start = domain.overnightStart.getOrNull(index)?.let(::parseOffset) ?: return null
    val step = domain.overnightStepS.takeIf { it > 0 } ?: return null
    val hr = domain.overnightHrBpm.getOrNull(index)?.takeIf { it.isNotEmpty() }
    val hrv = domain.overnightHrvMs.getOrNull(index)?.takeIf { it.isNotEmpty() }
    if (hr == null && hrv == null) return null
    return Overnight(start, step, hr, hrv)
}

private fun bandsOf(domain: NightVitalsDomain): Map<VitalMetric, VitalBand> {
    val pairs = mapOf(
        VitalMetric.Hrv to (domain.hrvBaseLow to domain.hrvBaseHigh),
        VitalMetric.NightHr to (domain.hrBaseLow to domain.hrBaseHigh),
        VitalMetric.Breathing to (domain.breathBaseLow to domain.breathBaseHigh),
        VitalMetric.Temperature to (domain.tempBaseLow to domain.tempBaseHigh),
    )
    return pairs.mapNotNull { (metric, edges) ->
        val low = edges.first
        val high = edges.second
        if (low != null && high != null && low < high) metric to VitalBand(low, high) else null
    }.toMap()
}

private fun parseOffset(value: String): OffsetDateTime? = try {
    OffsetDateTime.parse(value)
} catch (_: DateTimeParseException) {
    null
}

/** The vertical domain of a vital: the range of the values and the band, padded by 10%, and never flat. */
fun vitalDomain(metric: VitalMetric, values: List<Float?>, band: VitalBand?): Pair<Float, Float> {
    val present = values.filterNotNull() + listOfNotNull(band?.low, band?.high)
    if (present.isEmpty()) return 0f to 1f
    val low = present.min()
    val high = present.max()
    val floor = when (metric) {
        VitalMetric.Hrv -> 10f
        VitalMetric.NightHr -> 6f
        VitalMetric.Breathing -> 1f
        VitalMetric.Temperature -> 0.4f
    }
    val span = maxOf(high - low, floor)
    val pad = span * 0.1f
    val mid = (low + high) / 2f
    return (mid - span / 2f - pad) to (mid + span / 2f + pad)
}

/** True when the change is too small to call a direction. */
fun isSteady(metric: VitalMetric, change: Float): Boolean = abs(change) < metric.steady

/** The time axis the overnight curves share with the hypnogram: its [origin] and how many seconds it spans. */
data class OvernightAxis(val origin: OffsetDateTime, val spanS: Long) {
    /** Where a series that starts at [start] begins on this axis, in seconds. */
    fun offsetOf(start: OffsetDateTime): Long = java.time.Duration.between(origin, start).seconds
}

/**
 * The bedtime to wake axis of a night. With a hypnogram it is the hypnogram's own axis, so a curve
 * lines up with the stages above it. Without one it is the span of the overnight series.
 */
fun overnightAxis(night: VitalNight, sleep: SleepNight?, stepMin: Int): OvernightAxis? {
    val overnight = night.overnight?.takeIf { it.hasCurves } ?: return null
    val bed = sleep?.bedStart
    val phases = sleep?.phases
    val seriesEnd = overnight.steps.toLong() * overnight.stepS
    if (bed == null || phases.isNullOrEmpty()) return OvernightAxis(overnight.start, seriesEnd)
    val offset = java.time.Duration.between(bed, overnight.start).seconds
    val hypnogramSpan = phases.size.toLong() * stepMin * 60L
    return OvernightAxis(bed, maxOf(hypnogramSpan, offset + seriesEnd))
}
