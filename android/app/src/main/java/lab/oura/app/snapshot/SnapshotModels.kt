package lab.oura.app.snapshot

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

private val json = Json { ignoreUnknownKeys = true }

private val knownTypes = setOf("scatter", "line", "heatmap", "bars", "stacked", "columns")

@Serializable
data class Snapshot(
    @SerialName("schema_version") val schemaVersion: String,
    val stale: Boolean = false,
    val meta: SnapshotMeta = SnapshotMeta(),
    val verdict: SnapshotVerdict = SnapshotVerdict(),
    val blocks: List<ChartBlock> = emptyList(),
    @SerialName("generated_at") val generatedAt: String? = null,
    val ranges: Map<String, List<Int>> = emptyMap(),
    val domains: SnapshotDomains = SnapshotDomains(),
)

/** The optional personal hub facts of a snapshot (ADR 0019). A client that does not know a domain ignores it. */
@Serializable
data class SnapshotDomains(
    val sleep: SleepDomain? = null,
    @SerialName("night_vitals") val nightVitals: NightVitalsDomain? = null,
    val activity: ActivityDomain? = null,
    val heart: HeartDomain? = null,
)

/**
 * Factual sleep metrics, one entry per night, every list aligned with [days]. A missing value is
 * null. [hypnogram] holds one 5 minute phase string per night for the latest 28 nights: 1 deep,
 * 2 light, 3 REM, 4 awake.
 */
@Serializable
data class SleepDomain(
    val id: String = "sleep",
    val n: Int = 0,
    val early: Boolean = false,
    val days: List<String> = emptyList(),
    val title: String = "",
    val caption: String = "",
    @SerialName("total_sleep_min") val totalSleepMin: List<Float?> = emptyList(),
    @SerialName("bedtime_start") val bedtimeStart: List<String?> = emptyList(),
    @SerialName("bedtime_end") val bedtimeEnd: List<String?> = emptyList(),
    @SerialName("latency_min") val latencyMin: List<Float?> = emptyList(),
    @SerialName("efficiency_pct") val efficiencyPct: List<Float?> = emptyList(),
    @SerialName("deep_min") val deepMin: List<Float?> = emptyList(),
    @SerialName("rem_min") val remMin: List<Float?> = emptyList(),
    @SerialName("light_min") val lightMin: List<Float?> = emptyList(),
    @SerialName("awake_min") val awakeMin: List<Float?> = emptyList(),
    @SerialName("nap_count") val napCount: List<Int?> = emptyList(),
    @SerialName("nap_min") val napMin: List<Float?> = emptyList(),
    @SerialName("oura_window_start_min") val ouraWindowStartMin: List<Float?> = emptyList(),
    @SerialName("oura_window_end_min") val ouraWindowEndMin: List<Float?> = emptyList(),
    val hypnogram: List<String?> = emptyList(),
    @SerialName("hypnogram_step_min") val hypnogramStepMin: Int = 5,
)

/**
 * Factual night vitals (ADR 0020), one entry per night, every list aligned with [days]. A missing
 * value is null. A personal range is null before 14 nights. The overnight lists hold 5 minute
 * samples for the latest 14 nights and start at the matching [overnightStart] entry.
 */
@Serializable
data class NightVitalsDomain(
    val id: String = "night_vitals",
    val n: Int = 0,
    val early: Boolean = false,
    val days: List<String> = emptyList(),
    val title: String = "",
    val caption: String = "",
    @SerialName("average_hrv_ms") val averageHrvMs: List<Float?> = emptyList(),
    @SerialName("lowest_hr_bpm") val lowestHrBpm: List<Float?> = emptyList(),
    @SerialName("lowest_hr_at") val lowestHrAt: List<String?> = emptyList(),
    @SerialName("average_breath") val averageBreath: List<Float?> = emptyList(),
    @SerialName("temperature_deviation_c") val temperatureDeviationC: List<Float?> = emptyList(),
    @SerialName("temperature_trend_deviation_c") val temperatureTrendDeviationC: List<Float?> = emptyList(),
    @SerialName("hrv_base_low") val hrvBaseLow: Float? = null,
    @SerialName("hrv_base_high") val hrvBaseHigh: Float? = null,
    @SerialName("hr_base_low") val hrBaseLow: Float? = null,
    @SerialName("hr_base_high") val hrBaseHigh: Float? = null,
    @SerialName("breath_base_low") val breathBaseLow: Float? = null,
    @SerialName("breath_base_high") val breathBaseHigh: Float? = null,
    @SerialName("temp_base_low") val tempBaseLow: Float? = null,
    @SerialName("temp_base_high") val tempBaseHigh: Float? = null,
    @SerialName("overnight_start") val overnightStart: List<String?> = emptyList(),
    @SerialName("overnight_step_s") val overnightStepS: Int = 300,
    @SerialName("overnight_hr_bpm") val overnightHrBpm: List<List<Int?>?> = emptyList(),
    @SerialName("overnight_hrv_ms") val overnightHrvMs: List<List<Int?>?> = emptyList(),
)

/**
 * Factual daily activity (ADR 0021), one entry per calendar day without gaps, every list aligned
 * with [days]. A missing value is null. Everything from [stressMin] on is optional and absent when
 * the warehouse holds nothing for it. [partialDay] names a last day that is not over. [class5Min]
 * holds the 5 minute activity class of the latest 14 days, from [classStartMin] after local midnight.
 */
@Serializable
data class ActivityDomain(
    val id: String = "activity",
    val n: Int = 0,
    val early: Boolean = false,
    val days: List<String> = emptyList(),
    val title: String = "",
    val caption: String = "",
    @SerialName("partial_day") val partialDay: String? = null,
    @SerialName("step_count") val stepCount: List<Int?> = emptyList(),
    @SerialName("active_kcal") val activeKcal: List<Int?> = emptyList(),
    @SerialName("total_kcal") val totalKcal: List<Int?> = emptyList(),
    @SerialName("walking_equivalent_m") val walkingEquivalentM: List<Int?> = emptyList(),
    @SerialName("low_min") val lowMin: List<Float?> = emptyList(),
    @SerialName("medium_min") val mediumMin: List<Float?> = emptyList(),
    @SerialName("high_min") val highMin: List<Float?> = emptyList(),
    @SerialName("sedentary_min") val sedentaryMin: List<Float?> = emptyList(),
    @SerialName("non_wear_min") val nonWearMin: List<Float?> = emptyList(),
    @SerialName("stress_min") val stressMin: List<Float?> = emptyList(),
    @SerialName("recovery_min") val recoveryMin: List<Float?> = emptyList(),
    @SerialName("stress_summary") val stressSummary: List<String?> = emptyList(),
    @SerialName("resilience_level") val resilienceLevel: List<String?> = emptyList(),
    @SerialName("rest_mode_periods") val restModePeriods: List<RestModePeriod> = emptyList(),
    @SerialName("class_5_min") val class5Min: List<String?> = emptyList(),
    @SerialName("class_step_min") val classStepMin: Int = 5,
    @SerialName("class_start_min") val classStartMin: Int = 240,
)

/**
 * Daily awake heart rate, workouts and sessions (ADR 0022). Heart rate arrays align with [days].
 * [workouts] and [sessions] cover the latest 28 days. [hr5Min] is the 5 minute curve of the latest
 * 14 days, with a gap as null.
 */
@Serializable
data class HeartDomain(
    val id: String = "heart",
    val n: Int = 0,
    val early: Boolean = false,
    val days: List<String> = emptyList(),
    val title: String = "",
    val caption: String = "",
    @SerialName("hr_min_bpm") val hrMinBpm: List<Int?> = emptyList(),
    @SerialName("hr_max_bpm") val hrMaxBpm: List<Int?> = emptyList(),
    @SerialName("hr_avg_awake_bpm") val hrAvgAwakeBpm: List<Int?> = emptyList(),
    val workouts: List<WorkoutFact> = emptyList(),
    val sessions: List<SessionFact> = emptyList(),
    @SerialName("hr_5_min") val hr5Min: List<List<Int?>?> = emptyList(),
    @SerialName("hr_step_s") val hrStepS: Int = 300,
)

/** One workout fact. Intensity and calories stay null when Oura did not report them. */
@Serializable
data class WorkoutFact(
    val day: String = "",
    val activity: String = "",
    @SerialName("duration_min") val durationMin: Float = 0f,
    val intensity: String? = null,
    val kcal: Float? = null,
    val start: String = "",
    val end: String = "",
)

/** One session fact. */
@Serializable
data class SessionFact(
    val day: String = "",
    @SerialName("session_type") val sessionType: String = "",
    @SerialName("duration_min") val durationMin: Float = 0f,
    val start: String = "",
)

/** One rest mode period. A null [end] means the period is still open. */
@Serializable
data class RestModePeriod(
    val start: String = "",
    val end: String? = null,
)

@Serializable
data class SnapshotMeta(
    val slot: String = "",
    val quiet: Boolean = false,
)

@Serializable
data class SnapshotVerdict(
    val mode: String = "hold",
    val line: String = "",
)

@Serializable
data class StackedSeries(
    val name: String = "",
    val values: List<Float?> = emptyList(),
    val label: String = "",
    val unit: String = "",
)

@Serializable
data class ForestTest(
    val exposure: String = "",
    val outcome: String = "",
    @SerialName("n_with") val nWith: Int = 0,
    @SerialName("n_without") val nWithout: Int = 0,
    val n: Int = 0,
    val g: Float = 0f,
    @SerialName("ci_low") val ciLow: Float = 0f,
    @SerialName("ci_high") val ciHigh: Float = 0f,
    val p: Float? = null,
    val q: Float? = null,
    val early: Boolean = false,
    @SerialName("exposure_label") val exposureLabel: String = "",
    @SerialName("outcome_label") val outcomeLabel: String = "",
)

@Serializable
data class LagCell(
    val predictor: String = "",
    val outcome: String = "",
    val lag: Int = 0,
    val n: Int = 0,
    val rho: Float? = null,
    val p: Float? = null,
    val q: Float? = null,
    val early: Boolean = false,
)

@Serializable
data class RegimeMark(
    val dir: String = "",
    val i: Int = 0,
)

@Serializable
data class ChartBlock(
    val type: String = "",
    val id: String = "",
    val n: Int = 0,
    val early: Boolean = false,
    val days: List<String> = emptyList(),
    val index: List<Float?> = emptyList(),
    val balance: List<Float?> = emptyList(),
    val kg: List<Float?> = emptyList(),
    @SerialName("weekly_slope") val weeklySlope: Float? = null,
    @SerialName("slope_low") val slopeLow: Float? = null,
    @SerialName("slope_high") val slopeHigh: Float? = null,
    val series: List<StackedSeries> = emptyList(),
    val tests: List<ForestTest> = emptyList(),
    val cells: List<LagCell> = emptyList(),
    val ewma: List<Float?> = emptyList(),
    val regime: RegimeMark? = null,
    @SerialName("hold_low") val holdLow: Float? = null,
    @SerialName("hold_high") val holdHigh: Float? = null,
    val modes: List<String?> = emptyList(),
    @SerialName("base_low") val baseLow: Float? = null,
    @SerialName("base_high") val baseHigh: Float? = null,
    @SerialName("stress_min") val stressMin: List<Float?> = emptyList(),
    @SerialName("recovery_min") val recoveryMin: List<Float?> = emptyList(),
    val cumulative: List<Float?> = emptyList(),
    @SerialName("weekday_mean") val weekdayMean: List<Float?> = emptyList(),
    @SerialName("weekday_n") val weekdayN: List<Int> = emptyList(),
    @SerialName("anchor_day") val anchorDay: String? = null,
    @SerialName("anchor_kg") val anchorKg: Float? = null,
    val source: String = "",
    val title: String = "",
    val unit: String = "",
    val caption: String = "",
    @SerialName("ci_level") val ciLevel: Float? = null,
    @SerialName("window_start") val windowStart: String? = null,
    @SerialName("window_end") val windowEnd: String? = null,
    @SerialName("window_days") val windowDays: Int? = null,
    val labels: Map<String, String> = emptyMap(),
    val total: List<Float?> = emptyList(),
    @SerialName("ramp_order") val rampOrder: List<String> = emptyList(),
)

@Serializable
data class StatusPayload(
    @SerialName("schema_version") val schemaVersion: String,
    @SerialName("needs_reauth") val needsReauth: Boolean = false,
    @SerialName("sync_state") val syncState: String = "idle",
    val stale: Boolean = false,
)

@Serializable
data class ConsentPayload(
    @SerialName("schema_version") val schemaVersion: String,
    val consented: Boolean = false,
    @SerialName("text_version") val textVersion: String = "",
    val scopes: List<String> = emptyList(),
)

fun parseSnapshot(text: String): Snapshot {
    val parsed = json.decodeFromString<Snapshot>(text)
    return parsed.copy(blocks = parsed.blocks.filter { it.type in knownTypes })
}

fun parseStatus(text: String): StatusPayload = json.decodeFromString(text)

fun parseConsent(text: String): ConsentPayload = json.decodeFromString(text)

fun interface SnapshotSource {
    fun load(name: String): Snapshot
}

class TextSnapshotSource(
    private val read: (String) -> String,
) : SnapshotSource {
    override fun load(name: String): Snapshot = parseSnapshot(read(name))
}

@Serializable
data class ConnectPayload(
    @SerialName("schema_version") val schemaVersion: String,
    @SerialName("authorize_url") val authorizeUrl: String,
)

@Serializable
data class AckPayload(
    @SerialName("schema_version") val schemaVersion: String,
    val done: Boolean = false,
)

fun parseConnect(text: String): ConnectPayload = json.decodeFromString(text)

fun parseAck(text: String): AckPayload = json.decodeFromString(text)

fun parseBlock(text: String): ChartBlock = json.decodeFromString(text)
