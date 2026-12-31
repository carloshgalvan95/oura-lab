package lab.oura.app.story

import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.ForestTest
import lab.oura.app.snapshot.LagCell
import lab.oura.app.snapshot.Snapshot

/** The three zones of the recovery index. */
enum class Zone(val word: String) {
    Recover("recover"),
    Hold("hold"),
    Push("push"),
}

/**
 * The zone rule. An index at or above [HoldHigh] recovers, an index at or below [HoldLow] pushes,
 * and everything between is the hold band. The band is never called a base.
 */
object ZoneRule {
    const val HoldLow = -0.50f
    const val HoldHigh = 0.75f

    fun of(index: Float, low: Float = HoldLow, high: Float = HoldHigh): Zone = when {
        index >= high -> Zone.Recover
        index <= low -> Zone.Push
        else -> Zone.Hold
    }

    fun fromMode(mode: String?): Zone? = Zone.entries.firstOrNull { it.word == mode }
}

/** The floor of the recovery chart scale. The chart is never narrower than this, and widens only to hold data. */
object RecoveryScale {
    const val FloorMin = -1.35f
    const val FloorMax = 1.15f
    const val Pad = 0.1f
}

/**
 * The vertical domain of the recovery chart for the values on screen. It is [RecoveryScale.FloorMin]
 * to [RecoveryScale.FloorMax], and a reading beyond an edge widens that side by [RecoveryScale.Pad].
 */
fun recoveryDomain(values: List<Float?>): Pair<Float, Float> {
    val present = values.filterNotNull()
    val low = present.minOrNull()
    val high = present.maxOrNull()
    val min = if (low != null && low < RecoveryScale.FloorMin) low - RecoveryScale.Pad else RecoveryScale.FloorMin
    val max = if (high != null && high > RecoveryScale.FloorMax) high + RecoveryScale.Pad else RecoveryScale.FloorMax
    return min to max
}

/** One calendar night. [index] and [balance] are null when the night has no reading. */
data class Night(
    val date: LocalDate,
    val index: Float?,
    val zone: Zone?,
    val balance: Float?,
)

data class ZoneShare(val recover: Int, val hold: Int, val push: Int) {
    val total: Int get() = recover + hold + push

    fun count(zone: Zone): Int = when (zone) {
        Zone.Recover -> recover
        Zone.Hold -> hold
        Zone.Push -> push
    }
}

data class RecoveryStory(
    val nights: List<Night>,
    val holdLow: Float,
    val holdHigh: Float,
    val latest: Night?,
    val n: Int,
    val early: Boolean,
    val weeklyChange: Float?,
    val verdict: String,
) {
    /** The trailing 7-night mean at every night, or null while fewer than [MIN_FOR_MEAN] readings exist. */
    val smooth: List<Float?> by lazy { rollingMean(nights.map { it.index }, WINDOW, MIN_FOR_MEAN) }

    /** The night on [date], or the latest night with a reading when [date] is null. A date with no night is null. */
    fun nightOn(date: LocalDate?): Night? = if (date == null) latest else nights.firstOrNull { it.date == date }

    fun zoneShare(last: Int = nights.size): ZoneShare {
        val zones = nights.takeLast(last).mapNotNull { it.zone }
        return ZoneShare(
            recover = zones.count { it == Zone.Recover },
            hold = zones.count { it == Zone.Hold },
            push = zones.count { it == Zone.Push },
        )
    }

    companion object {
        const val WINDOW = 7
        const val MIN_FOR_MEAN = 3
    }
}

data class WeightStory(
    val dates: List<LocalDate>,
    val kg: List<Float?>,
    val last: Float?,
    val weeklySlope: Float?,
    val slopeLow: Float?,
    val slopeHigh: Float?,
    val anchorKg: Float?,
    val n: Int,
    val early: Boolean,
    val source: String? = null,
)

data class BalanceStory(
    val dates: List<LocalDate>,
    val values: List<Float?>,
    val last: Float?,
    val n: Int,
    val early: Boolean,
)

data class AssociationRow(
    val label: String,
    val effect: Float,
    val low: Float,
    val high: Float,
    val n: Int,
    val early: Boolean,
    val nWith: Int = 0,
    val nWithout: Int = 0,
)

data class AssociationsStory(
    val rows: List<AssociationRow>,
    val outcome: String,
    val intervalLevel: Int?,
    val early: Boolean,
)

data class LagStone(val lag: Int, val rho: Float?, val n: Int, val early: Boolean)

data class LagRow(val predictor: String, val outcome: String, val stones: List<LagStone>) {
    val label: String get() = "$predictor to $outcome"
}

data class LagsStory(val rows: List<LagRow>, val early: Boolean)

/** Everything the screens draw, derived once from a snapshot. Missing parts stay null. */
data class StoryFeed(
    val recovery: RecoveryStory?,
    val weight: WeightStory?,
    val balance: BalanceStory?,
    val associations: AssociationsStory?,
    val lags: LagsStory?,
    val sleep: SleepStory?,
    val vitals: VitalsStory?,
    val activity: ActivityStory?,
    val heart: HeartStory?,
    val generatedAt: Instant?,
    val stale: Boolean,
    val quiet: Boolean,
) {
    val isEmpty: Boolean get() = recovery == null && weight == null && balance == null && sleep == null && vitals == null && activity == null && heart == null
}

/** The sentence every observational card carries. */
const val ASSOCIATION_NOTE = "An association, not a cause."

/** A finding with fewer nights than this is an early signal, whatever the snapshot says. */
const val EARLY_BELOW_N = 5

/** A snapshot older than this is stale even if the server did not mark it. */
val StaleAfter: Duration = Duration.ofHours(30)

object StoryBuilder {
    /** The block ids Recovery and Balance read. No other line or columns block stands in for them. */
    const val RECOVERY_BLOCK = "fatigue"
    const val BALANCE_BLOCK = "stress_balance"

    fun from(snapshot: Snapshot): StoryFeed {
        val recoveryBlock = snapshot.blocks.firstOrNull { it.type == "line" && it.id == RECOVERY_BLOCK }
        val balanceBlock = snapshot.blocks.firstOrNull { it.type == "columns" && it.id == BALANCE_BLOCK }
        val weightBlock = snapshot.blocks.firstOrNull { it.type == "scatter" && it.kg.isNotEmpty() }
        val forest = snapshot.blocks.firstOrNull { it.type == "bars" && it.tests.isNotEmpty() }
        val lagMap = snapshot.blocks.firstOrNull { it.type == "heatmap" && it.cells.isNotEmpty() }
        val balances = balanceBlock?.let { dated(it.days, it.balance) }.orEmpty()
        return StoryFeed(
            recovery = recoveryBlock?.let { recovery(it, balances, snapshot.verdict.line) },
            weight = weightBlock?.let(::weight),
            balance = balanceBlock?.let(::balance),
            associations = forest?.let(::associations),
            lags = lagMap?.let(::lags),
            sleep = sleepStory(snapshot.domains.sleep),
            vitals = vitalsStory(snapshot.domains.nightVitals),
            activity = activityStory(snapshot.domains.activity),
            heart = heartStory(snapshot.domains.heart),
            generatedAt = snapshot.generatedAt?.let(::parseInstant),
            stale = snapshot.stale,
            quiet = snapshot.meta.quiet,
        )
    }

    private fun dated(days: List<String>, values: List<Float?>): Map<LocalDate, Float?> =
        days.mapIndexedNotNull { i, day -> parseDate(day)?.let { it to values.getOrNull(i) } }.toMap()

    private fun recovery(block: ChartBlock, balances: Map<LocalDate, Float?>, verdict: String): RecoveryStory {
        val low = block.holdLow ?: ZoneRule.HoldLow
        val high = block.holdHigh ?: ZoneRule.HoldHigh
        val nights = block.days.mapIndexedNotNull { i, day ->
            val date = parseDate(day) ?: return@mapIndexedNotNull null
            val index = block.index.getOrNull(i)
            val zone = index?.let { ZoneRule.fromMode(block.modes.getOrNull(i)) ?: ZoneRule.of(it, low, high) }
            Night(date, index, zone, balances[date])
        }.sortedBy { it.date }
        val present = nights.count { it.index != null }
        return RecoveryStory(
            nights = nights,
            holdLow = low,
            holdHigh = high,
            latest = nights.lastOrNull { it.index != null },
            n = block.n.takeIf { it > 0 } ?: present,
            early = isEarly(block.early, block.n.takeIf { it > 0 } ?: present),
            weeklyChange = weeklyChange(nights.map { it.index }),
            verdict = verdict,
        )
    }

    private fun weight(block: ChartBlock): WeightStory {
        val pairs = block.days.mapIndexedNotNull { i, day -> parseDate(day)?.let { it to block.kg.getOrNull(i) } }
            .sortedBy { it.first }
        return WeightStory(
            dates = pairs.map { it.first },
            kg = pairs.map { it.second },
            last = pairs.lastOrNull { it.second != null }?.second,
            weeklySlope = block.weeklySlope,
            slopeLow = block.slopeLow,
            slopeHigh = block.slopeHigh,
            anchorKg = block.anchorKg,
            n = block.n,
            early = isEarly(block.early, block.n),
            source = block.source.takeIf { it.isNotBlank() },
        )
    }

    private fun balance(block: ChartBlock): BalanceStory {
        val pairs = block.days.mapIndexedNotNull { i, day -> parseDate(day)?.let { it to block.balance.getOrNull(i) } }
            .sortedBy { it.first }
        return BalanceStory(
            dates = pairs.map { it.first },
            values = pairs.map { it.second },
            last = pairs.lastOrNull { it.second != null }?.second,
            n = block.n,
            early = isEarly(block.early, block.n),
        )
    }

    private fun associations(block: ChartBlock): AssociationsStory {
        val rows = block.tests.map { test -> row(block, test) }.sortedByDescending { abs(it.effect) }
        val outcome = block.tests.firstOrNull()?.let { test ->
            test.outcomeLabel.ifBlank { featureLabel(test.outcome) }
        }.orEmpty()
        return AssociationsStory(
            rows = rows,
            outcome = outcome,
            intervalLevel = block.ciLevel?.let { (it * 100f).roundToInt() },
            early = block.early || rows.any { it.early },
        )
    }

    private fun row(block: ChartBlock, test: ForestTest): AssociationRow = AssociationRow(
        label = test.exposureLabel.ifBlank { block.labels[test.exposure] ?: featureLabel(test.exposure) },
        effect = test.g,
        low = test.ciLow,
        high = test.ciHigh,
        n = test.n,
        early = isEarly(test.early, test.n),
        nWith = test.nWith,
        nWithout = test.nWithout,
    )

    private fun lags(block: ChartBlock): LagsStory {
        val byPair = block.cells.groupBy { it.predictor to it.outcome }
        val rows = byPair.map { (pair, cells) ->
            LagRow(
                predictor = pairLabel(block, pair.first),
                outcome = pairLabel(block, pair.second),
                stones = LAGS.map { lag -> stone(cells.firstOrNull { it.lag == lag }, lag) },
            )
        }.sortedByDescending { row -> row.stones.maxOf { abs(it.rho ?: 0f) } }
        return LagsStory(rows = rows, early = block.early || rows.any { row -> row.stones.any { it.early } })
    }

    private fun pairLabel(block: ChartBlock, key: String): String =
        featureLabel(block.labels[key]?.takeIf { it.isNotBlank() } ?: key)

    private fun stone(cell: LagCell?, lag: Int): LagStone =
        if (cell == null) LagStone(lag, null, 0, false) else LagStone(lag, cell.rho, cell.n, isEarly(cell.early, cell.n))

    private fun isEarly(flag: Boolean, n: Int): Boolean = flag || n < EARLY_BELOW_N

    val LAGS: List<Int> = listOf(0, 1, 2)
}

/** Mean of the last [window] readings at each position. A position with fewer than [min] readings is null. */
fun rollingMean(values: List<Float?>, window: Int, min: Int): List<Float?> =
    values.indices.map { i ->
        val slice = values.subList(maxOf(0, i - window + 1), i + 1).filterNotNull()
        if (values[i] == null || slice.size < min) null else slice.sum() / slice.size
    }

/** The mean of the last seven readings and the mean of the seven before them, with the count in each. */
data class WeekMeans(val recent: Float, val before: Float, val nRecent: Int, val nBefore: Int) {
    val change: Float get() = recent - before
}

/** The last seven readings against the seven before them, when each side has at least 3. */
fun weekMeans(values: List<Float?>): WeekMeans? {
    val present = values.filterNotNull()
    if (present.size < 6) return null
    val recent = present.takeLast(7)
    val before = present.dropLast(recent.size).takeLast(7)
    if (recent.size < 3 || before.size < 3) return null
    return WeekMeans(recent.average().toFloat(), before.average().toFloat(), recent.size, before.size)
}

/** Mean of the last seven readings minus the mean of the seven before them, when each has at least 3. */
fun weeklyChange(values: List<Float?>): Float? = weekMeans(values)?.change

/** The lowest and highest reading of a window, with how many readings it holds. */
data class ValueRange(val low: Float, val high: Float, val n: Int)

fun valueRange(values: List<Float?>): ValueRange? {
    val present = values.filterNotNull()
    if (present.isEmpty()) return null
    return ValueRange(present.min(), present.max(), present.size)
}

/** Nights with recovery ahead of stress, nights with stress ahead, nights at zero, and the mean. */
data class BalanceSplit(val positive: Int, val negative: Int, val even: Int, val mean: Float?) {
    val total: Int get() = positive + negative + even
}

fun balanceSplit(values: List<Float?>): BalanceSplit {
    val present = values.filterNotNull()
    return BalanceSplit(
        positive = present.count { it > 0f },
        negative = present.count { it < 0f },
        even = present.count { it == 0f },
        mean = if (present.isEmpty()) null else present.average().toFloat(),
    )
}

/** [count] evenly spaced axis values from [low] to [high], the first at [low]. */
fun axisTicks(low: Float, high: Float, count: Int = 3): List<Float> {
    require(count >= 2) { "an axis needs at least two ticks" }
    return (0 until count).map { low + (high - low) * it / (count - 1) }
}

/** The weight axis: the range of the readings with 15% of padding each side, at least 0.02 kg. Null with no reading. */
fun weightDomain(values: List<Float?>): Pair<Float, Float>? {
    val range = valueRange(values) ?: return null
    val pad = max((range.high - range.low) * 0.15f, 0.02f)
    return (range.low - pad) to (range.high + pad)
}

/** The whole minutes a balance chart spans on each side of zero. At least 1, so a flat week still draws a scale. */
fun balanceExtent(values: List<Float?>): Float =
    max(kotlin.math.ceil(values.filterNotNull().maxOfOrNull { abs(it) } ?: 0f), 1f)

/**
 * The day a feed reads. It is [selected] when that day is in [window], else [latest] when that is in
 * [window], else the last day of [window]. A feed keeps its own selection, so a day picked in one
 * feed never moves another.
 */
fun resolveDay(selected: LocalDate?, window: List<LocalDate>, latest: LocalDate?): LocalDate? =
    selected?.takeIf { it in window } ?: latest?.takeIf { it in window } ?: window.lastOrNull()

/**
 * Monotone cubic (Fritsch-Carlson) samples through [xs] and [ys]. The curve never overshoots a
 * data point, so a smoothed 7-night mean does not invent a peak. Returns [perSegment] points per
 * segment plus the last point.
 */
fun monotoneSpline(xs: List<Float>, ys: List<Float>, perSegment: Int = 8): List<Pair<Float, Float>> {
    require(xs.size == ys.size) { "xs and ys must have the same size" }
    val n = xs.size
    if (n == 0) return emptyList()
    if (n == 1) return listOf(xs[0] to ys[0])
    val slopes = FloatArray(n - 1) { (ys[it + 1] - ys[it]) / (xs[it + 1] - xs[it]) }
    val tangents = FloatArray(n)
    tangents[0] = slopes[0]
    tangents[n - 1] = slopes[n - 2]
    for (i in 1 until n - 1) {
        tangents[i] = if (slopes[i - 1] * slopes[i] <= 0f) 0f else (slopes[i - 1] + slopes[i]) / 2f
    }
    for (i in 0 until n - 1) {
        if (slopes[i] == 0f) {
            tangents[i] = 0f
            tangents[i + 1] = 0f
            continue
        }
        val a = tangents[i] / slopes[i]
        val b = tangents[i + 1] / slopes[i]
        val norm = a * a + b * b
        if (norm > 9f) {
            val scale = 3f / kotlin.math.sqrt(norm)
            tangents[i] = scale * a * slopes[i]
            tangents[i + 1] = scale * b * slopes[i]
        }
    }
    val out = ArrayList<Pair<Float, Float>>()
    for (i in 0 until n - 1) {
        val h = xs[i + 1] - xs[i]
        for (step in 0 until perSegment) {
            val t = step / perSegment.toFloat()
            val t2 = t * t
            val t3 = t2 * t
            val y = (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * tangents[i] +
                (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * tangents[i + 1]
            out += (xs[i] + t * h) to y
        }
    }
    out += xs[n - 1] to ys[n - 1]
    return out
}

/** The 28 calendar cells ending at the last night. A day with no reading has a null night. */
fun calendarCells(nights: List<Night>, days: Int = 28): List<Pair<LocalDate, Night?>> {
    val last = nights.maxOfOrNull { it.date } ?: return emptyList()
    val byDate = nights.associateBy { it.date }
    return (days - 1 downTo 0).map { back ->
        val date = last.minusDays(back.toLong())
        date to byDate[date]?.takeIf { it.index != null }
    }
}

/** The mean index over the seven days ending at [date], or null with no reading in them. */
fun sevenNightMean(nights: List<Night>, date: LocalDate): Float? {
    val window = nights.filter { !it.date.isAfter(date) && it.date.isAfter(date.minusDays(7)) }
    val values = window.mapNotNull { it.index }
    return if (values.isEmpty()) null else values.average().toFloat()
}

/** The seven days ending at [date], with the balance of each (null when absent). */
fun balanceWeek(nights: List<Night>, date: LocalDate): List<Pair<LocalDate, Float?>> {
    val byDate = nights.associateBy { it.date }
    return (6 downTo 0).map { back ->
        val day = date.minusDays(back.toLong())
        day to byDate[day]?.balance
    }
}

/** What the stale banner needs. A snapshot is stale when marked so or when it is older than [StaleAfter]. */
data class Freshness(val stale: Boolean, val lastSync: Instant?, val lastNight: LocalDate?)

fun freshnessOf(snapshot: Snapshot, feed: StoryFeed, now: Instant): Freshness {
    val generated = feed.generatedAt
    val aged = generated != null && Duration.between(generated, now) > StaleAfter
    return Freshness(
        stale = snapshot.stale || aged,
        lastSync = generated,
        lastNight = feed.recovery?.latest?.date ?: feed.recovery?.nights?.lastOrNull()?.date,
    )
}

fun parseDate(value: String): LocalDate? = try {
    LocalDate.parse(value.take(10))
} catch (_: java.time.format.DateTimeParseException) {
    null
}

fun parseInstant(value: String): Instant? = try {
    OffsetDateTime.parse(value).toInstant()
} catch (_: java.time.format.DateTimeParseException) {
    try {
        Instant.parse(value)
    } catch (_: java.time.format.DateTimeParseException) {
        null
    }
}

/** Number and date words. The minus sign is U+2212, never a hyphen. */
object StoryFormat {
    const val MINUS = "\u2212"
    const val MIDDOT = "\u00B7"

    fun signed(value: Float, decimals: Int): String {
        val text = "%.${decimals}f".format(Locale.US, abs(value))
        val zero = text.all { it == '0' || it == '.' }
        return when {
            zero -> text
            value < 0f -> MINUS + text
            else -> "+$text"
        }
    }

    fun plain(value: Float, decimals: Int): String {
        val text = "%.${decimals}f".format(Locale.US, abs(value))
        val zero = text.all { it == '0' || it == '.' }
        return if (value < 0f && !zero) MINUS + text else text
    }

    fun minutes(value: Float): String = "${signed(value, 0)} min"

    /** The value written on the chosen night's bar, in whole minutes: `+1m`, `0m`. */
    fun balanceBarLabel(value: Float): String = "${signed(value, 0)}m"

    /** What the balance strip says about its scale. */
    fun balanceScale(extent: Float): String = "Bars scale to ${plain(extent, 0)} min each way"

    /** A balance axis tick: zero is bare, any other value carries its sign and unit. */
    fun balanceTick(value: Float): String = if (value == 0f) "0" else minutes(value)

    fun kg(value: Float): String = "${plain(value, 2)} kg"

    fun weeklyKg(slope: Float): String = "${signed(slope, 2)} kg / wk"

    fun zoneLine(index: Float, zone: Zone): String = "${signed(index, 2)} $MIDDOT ${zone.word} zone"

    fun monthDay(date: LocalDate): String =
        "${date.month.getDisplayName(TextStyle.SHORT, Locale.US)} ${date.dayOfMonth}"

    fun dayLetter(date: LocalDate): String =
        date.dayOfWeek.getDisplayName(TextStyle.NARROW, Locale.US)

    /** Two letters, so Tuesday and Thursday, Saturday and Sunday never read the same. */
    fun dayShort(date: LocalDate): String = dayWord(date).take(2)

    /** The weekday, month and day, for example `Mon Jun 24`. */
    fun fullDay(date: LocalDate): String = "${dayWord(date)} ${monthDay(date)}"

    /** The weekday and the day of the month, for example `Mon 24`. */
    fun dayAndDate(date: LocalDate): String = "${dayWord(date)} ${date.dayOfMonth}"

    /** How far an index sits from the hold band: inside it, or the distance beyond the nearer edge. */
    fun zonePosition(index: Float, low: Float, high: Float): String = when {
        index >= high -> "${plain(index - high, 2)} above the hold band"
        index <= low -> "${plain(low - index, 2)} below the hold band"
        else -> "inside the hold band"
    }

    /** `n` for a test, with the with and without split when the snapshot carries it. */
    fun nSplit(n: Int, nWith: Int, nWithout: Int): String =
        if (nWith > 0 && nWithout > 0) "n $nWith$MIDDOT$nWithout" else "n $n"

    /** An association's point estimate and its n, for example `+0.90 ${MIDDOT} n 4${MIDDOT}9`. */
    fun associationReading(effect: Float, n: Int, nWith: Int, nWithout: Int): String =
        "${signed(effect, 2)} $MIDDOT ${nSplit(n, nWith, nWithout)}"

    fun dayWord(date: LocalDate): String =
        date.dayOfWeek.getDisplayName(TextStyle.SHORT, Locale.US)

    /** A wall clock time as `22:45`. */
    fun clock(time: java.time.LocalTime): String =
        "%02d:%02d".format(Locale.US, time.hour, time.minute)

    fun twoDigits(day: Int): String = "%02d".format(Locale.US, day)

    fun stamp(instant: Instant, zone: ZoneId): String =
        DateTimeFormatter.ofPattern("MMM d, HH:mm", Locale.US).withZone(zone).format(instant)

    fun interval(level: Int?): String =
        (if (level == null) "Interval bars" else "$level% interval bars") + " $MIDDOT effect in index units"
}
