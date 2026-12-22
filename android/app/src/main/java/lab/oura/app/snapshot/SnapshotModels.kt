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
