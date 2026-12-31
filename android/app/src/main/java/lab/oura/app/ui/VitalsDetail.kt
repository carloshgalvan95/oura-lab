package lab.oura.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.VitalFormat
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.VitalNight
import lab.oura.app.story.carriedMetrics
import lab.oura.app.story.overnightAxis
import lab.oura.app.story.vitalTrend
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabSpace

/** The note under the lowest heart rate. The figure is the lowest sample, which Oura may compute a little differently. */
const val LowestHrNote = "Calculation may differ slightly from the Oura app."

/** The metric pill bar of the vitals detail. Only metrics the snapshot carries are offered. */
@Composable
internal fun VitalPills(selected: VitalMetric, carried: List<VitalMetric>, onSelect: (VitalMetric) -> Unit, modifier: Modifier = Modifier) {
    Row(
        modifier.fillMaxWidth().testTag("vital-pills"),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
    ) {
        carried.forEach { metric ->
            SelectPill(metric.short, metric == selected, "vital-${metric.name.lowercase()}", padH = OuraLabSpace.M) { onSelect(metric) }
        }
    }
}

private fun curveMetric(active: VitalMetric, night: VitalNight): VitalMetric? {
    val overnight = night.overnight ?: return null
    return when {
        active == VitalMetric.NightHr && overnight.hr != null -> VitalMetric.NightHr
        overnight.hrv != null -> VitalMetric.Hrv
        overnight.hr != null -> VitalMetric.NightHr
        else -> null
    }
}

/**
 * The night vitals detail: a pill bar of the four metrics, a scrubbable trend with its personal range,
 * the lowest heart rate with its note, and what changed this week. A night picked on the trend, or the
 * day Today had open, becomes the night on screen. n follows the range pills.
 */
@Composable
internal fun VitalsDetail(
    feed: StoryFeed,
    metric: VitalMetric,
    range: DetailRange,
    selected: Int?,
    focusDate: LocalDate?,
    showNumeral: Boolean,
    onMetric: (VitalMetric) -> Unit,
    onRange: (DetailRange) -> Unit,
    onScrub: (Int) -> Unit,
    compact: Boolean = false,
) {
    val story = feed.vitals ?: return NoReading()
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val carried = carriedMetrics(story)
    val active = metric.takeIf { it in carried } ?: carried.firstOrNull() ?: return NoReading()
    val shown = story.nights.takeLast(range.nights)
    val values = shown.map { it.value(active) }
    val picked = selected?.let { shown.getOrNull(it) }
    val day = picked?.date ?: focusDate ?: story.latest?.date
    val night = story.nightOn(day)
    val label = if (day != null && day != story.latest?.date) StoryFormat.fullDay(day) else "Latest night"
    val value = night?.value(active)
    val chartHeight = if (compact) OuraLabChart.CompactDetailHeight else OuraLabChart.DetailHeight
    val hasBand = story.n >= 7 && story.band(active) != null
    HubDetailLead(
        StoryCopy.vitalDetailTitle(active, values),
        DetailHero(
            kicker = StoryCopy.detailKicker(label, shown.size, values.count { it != null }),
            numeral = value?.let { VitalFormat.value(active, it) } ?: "No reading",
            words = "${StoryFormat.MIDDOT} ${vitalNote(active)}",
        ),
        showNumeral, range, onRange, story.nights.size, compact = compact,
        pills = { VitalPills(active, carried, onMetric) },
    )

    ChartCard {
        ScrubWell(
            shown.size,
            selected,
            picked?.let { calloutFor(it.date, it.value(active)?.let { v -> VitalFormat.value(active, v) }) },
            rightMargin = AxisLabelMargin,
            legend = vitalLegend(active, hasBand),
            chartHeight = chartHeight,
        ) { chartModifier ->
            VitalTrendChart(story, active, range.nights, chartModifier, selected, onScrub, OuraLabChart.CalloutLane)
        }
        if (active == VitalMetric.NightHr) {
            Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs), modifier = Modifier.testTag("lowest-hr-note")) {
                val clock = night?.let { VitalFormat.clock(it) }
                BasicText(
                    "Lowest during sleep" + (clock?.let { " ${StoryFormat.MIDDOT} at $it" } ?: ""),
                    style = type.bodyStrong.copy(color = palette.ink),
                )
                BasicText(LowestHrNote, style = type.annotation.copy(color = palette.ink2))
            }
        }
    }

    if (!compact) {
        StoryCard {
            Kicker("What changed this week")
            val trend = vitalTrend(story, active)
            val recent = trend.recent
            val longMean = trend.longMean
            if (recent == null || longMean == null) {
                BasicText("Needs 3 nights in the last 7 and 7 in the last 28.", style = type.body.copy(color = palette.ink2))
            } else {
                BasicText(StoryCopy.vitalTrendLine(trend), style = type.body.copy(color = palette.ink2))
            }
            val band = if (story.n >= 7) trend.band else null
            val position = trend.position
            if (band != null && position != null) {
                BasicText(
                    "The last 7 nights sit ${position.words}, ${VitalFormat.band(active, band)}.",
                    style = type.caption.copy(color = palette.ink2),
                )
            } else if (band == null) {
                BasicText("A personal range needs 14 nights.", style = type.caption.copy(color = palette.ink2))
            }
            if (trend.early) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
                    EarlyChip()
                    BasicText("n ${trend.nLong} of 28 nights", style = type.caption.copy(color = palette.ink2))
                }
            }
            val curve = night?.let { found -> curveMetric(active, found)?.let { found to it } }
            if (night != null && curve != null) {
                val (found, metricOfCurve) = curve
                val overnight = found.overnight
                val axis = overnightAxis(found, feed.sleep?.nightOn(found.date), feed.sleep?.stepMin ?: 5)
                val series = overnight?.samples(metricOfCurve)
                if (overnight != null && axis != null && series != null) {
                    Kicker("Overnight ${metricOfCurve.label} ${StoryFormat.MIDDOT} ${StoryFormat.monthDay(found.date)}")
                    Well(Modifier.fillMaxWidth().testTag("overnight-context")) {
                        Column {
                            OvernightCurve(
                                series, axis.offsetOf(overnight.start), overnight.stepS, axis.spanS, axis.origin, metricOfCurve,
                                "Overnight ${metricOfCurve.label} in 5 minute steps.",
                                Modifier.height(OuraLabChart.RecoveryHeight),
                                markLowest = metricOfCurve == VitalMetric.NightHr,
                            )
                            ChartLegend("Line: ${metricOfCurve.label} (${metricOfCurve.unit}) ${StoryFormat.MIDDOT} 5 minute steps")
                        }
                    }
                }
            }
        }
    }
}
