package lab.oura.app.chart

/**
 * The one place that turns a feature key into the words the app shows. A key a snapshot sends
 * without a label ("lat_min") never reaches the screen as it is.
 */
private val FEATURE_NAMES: Map<String, String> = mapOf(
    "index" to "Recovery index",
    "fatigue_index" to "Recovery index",
    "hrv" to "HRV",
    "rhr_min" to "Resting heart rate",
    "temp" to "Temperature deviation",
    "readiness" to "Readiness",
    "lat_min" to "Sleep latency",
    "night_h" to "Night sleep hours",
    "stress_high_min" to "High stress minutes",
    "recovery_high_min" to "High recovery minutes",
    "stress_bal" to "Stress balance",
    "steps" to "Steps",
    "active_min" to "Active minutes",
    "sed_min" to "Sedentary minutes",
    "nap_h" to "Nap hours",
    "bed_min" to "Bedtime",
)

private val MACHINE_KEY = Regex("^[a-z0-9_]+$")

/**
 * Short English label for a feature key. Text that is already written for people ("Late or long
 * nap") is returned as it came. An unknown machine key is split on underscores and title cased.
 */
fun featureLabel(key: String): String {
    val trimmed = key.trim()
    if (trimmed.isEmpty()) return ""
    FEATURE_NAMES[trimmed]?.let { return it }
    if (!MACHINE_KEY.matches(trimmed)) return trimmed
    return trimmed.split('_')
        .filter { it.isNotEmpty() }
        .joinToString(" ") { word -> word.replaceFirstChar { it.uppercase() } }
}
