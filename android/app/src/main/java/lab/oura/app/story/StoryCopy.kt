package lab.oura.app.story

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

    fun recoveryHeadline(story: RecoveryStory): String = story.verdict.ifBlank { "Recovery over the last nights" }
}
