package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import lab.oura.app.story.SleepStory
import lab.oura.app.story.StoryCopy
import lab.oura.app.story.StoryFormat
import lab.oura.app.story.VitalFormat
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.VitalNight
import lab.oura.app.story.VitalTrend
import lab.oura.app.story.VitalsStory
import lab.oura.app.story.carriedMetrics
import lab.oura.app.story.overnightAxis
import lab.oura.app.story.vitalTrend
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace

/** What a card says under the figure of a metric. */
fun vitalNote(metric: VitalMetric): String = when (metric) {
    VitalMetric.Hrv -> "overnight average"
    VitalMetric.NightHr -> "lowest during sleep"
    VitalMetric.Breathing -> "overnight average"
    VitalMetric.Temperature -> "skin temperature deviation"
}

/** What a screen reader hears for the figure of [metric] on [date]. */
internal fun vitalWords(date: LocalDate?, metric: VitalMetric, night: VitalNight?): String {
    val day = date?.let { StoryFormat.dayAndDate(it) } ?: "Latest night"
    val value = night?.value(metric) ?: return "$day, no reading"
    return "$day, ${VitalFormat.value(metric, value)}"
}

/**
 * One vital on Today, half the width of the feed. It reads the night of [selected], so a day picked
 * in the 7 day strip moves it with the recovery card. A night with no reading says so.
 */
@Composable
fun VitalMiniCard(
    metric: VitalMetric,
    story: VitalsStory,
    selected: LocalDate?,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
    active: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val date = selected ?: story.latest?.date
    val night = story.nightOn(date)
    val shown = remember(story) { story.nights.takeLast(HighlightNights) }
    val values = remember(shown, metric) { shown.map { it.value(metric) } }
    val value = night?.value(metric)
    StoryCard(
        modifier = modifier.testTag("vital-card-${metric.name.lowercase()}"),
        radius = OuraLabRadius.Mini,
        onClick = onOpen,
        description = "${metric.label}, ${vitalWords(date, metric, night)}. Opens the detail.",
        active = active,
    ) {
        Kicker("${metric.short} ${StoryFormat.MIDDOT} n ${story.n}")
        BasicText(
            value?.let { VitalFormat.value(metric, it) } ?: "No reading",
            style = type.metricL.copy(color = if (value == null) palette.ink3 else palette.ink),
            maxLines = 1,
        )
        BasicText(
            if (value != null) vitalNote(metric) else date?.let { "no reading on ${StoryFormat.dayAndDate(it)}" } ?: "no night",
            style = type.caption.copy(color = palette.ink2),
            maxLines = 1,
        )
        Well(Modifier.fillMaxWidth()) {
            VitalSpark(
                values,
                metric,
                story.band(metric),
                shown.indexOfFirst { it.date == date }.takeIf { it >= 0 && value != null },
                Modifier.height(OuraLabChart.MiniHeight),
            )
        }
        if (story.early) EarlyChip()
    }
}

private fun trendLine(metric: VitalMetric, mean: Float?, n: Int, needs: Int): String =
    if (mean == null) "needs $needs nights" else "${VitalFormat.value(metric, mean)} ${StoryFormat.MIDDOT} n $n"

@Composable
private fun TrendBlock(trend: VitalTrend) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val metric = trend.metric
    Column(Modifier.fillMaxWidth().testTag("vital-trend-${metric.name.lowercase()}"), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
        BasicText(metric.label, style = type.bodyStrong.copy(color = palette.ink))
        SummaryLine("Last 7 nights", trendLine(metric, trend.recent, trend.nRecent, 3))
        SummaryLine("Last 28 nights", trendLine(metric, trend.longMean, trend.nLong, 7))
        val band = trend.band
        val position = trend.position
        val note = when {
            band != null && position != null -> "The last 7 nights sit ${position.words}, ${VitalFormat.band(metric, band)}."
            band == null -> "A personal range needs 14 nights."
            else -> null
        }
        if (note != null) BasicText(note, style = type.caption.copy(color = palette.ink2))
        if (trend.early) BasicText("early signal ${StoryFormat.MIDDOT} n ${trend.nLong} of 28 nights", style = type.caption.copy(color = palette.ochre))
    }
}

/**
 * The vitals finding of Highlights: the first carried metric over 28 nights with its personal range,
 * then for each metric the last seven nights against the last 28. Every figure carries its n, and a
 * trend with fewer than 14 nights says early signal.
 */
@Composable
fun VitalsHighlightsCard(story: VitalsStory, onOpen: () -> Unit, modifier: Modifier = Modifier, active: Boolean = false) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val trends = remember(story) { carriedMetrics(story).map { vitalTrend(story, it) } }
    val lead = trends.firstOrNull()?.metric
    val early = story.early || trends.any { it.early }
    StoryCard(
        modifier = modifier.testTag("vitals-highlights"),
        onClick = onOpen,
        description = "Heart and recovery. Opens the detail.",
        active = active,
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Kicker("Heart & recovery ${StoryFormat.MIDDOT} n ${story.n}")
            if (early) EarlyChip()
        }
        BasicText(StoryCopy.vitalsHighlightsTitle(trends), style = type.titleCard.copy(color = palette.ink))
        if (lead != null) {
            Well(Modifier.fillMaxWidth()) {
                Column {
                    VitalTrendChart(story, lead, FeedWindow, Modifier.height(OuraLabChart.RecoveryHeight))
                    ChartLegend(vitalLegend(lead, story.band(lead) != null))
                }
            }
        }
        trends.forEach { TrendBlock(it) }
        AssociationNote()
    }
}

@Composable
private fun VitalChip(label: String, number: String, unit: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Well))
            .background(palette.well)
            .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.M),
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs),
    ) {
        BasicText(label, style = type.micro.copy(color = palette.ink3), maxLines = 1)
        BasicText(number, style = type.bodyStrong.copy(color = palette.ink), maxLines = 1)
        BasicText(unit, style = type.micro.copy(color = palette.ink3), maxLines = 1)
    }
}

/** The four vitals of a night as chips, for a night with no overnight series. A missing value reads `no reading`. */
@Composable
fun VitalChips(night: VitalNight, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth().testTag("vital-chips"), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        VitalMetric.entries.forEach { metric ->
            val value = night.value(metric)
            val label = if (metric == VitalMetric.NightHr) "Lowest HR" else metric.short
            VitalChip(
                label,
                value?.let { VitalFormat.number(metric, it) } ?: "no reading",
                if (value == null) "" else metric.unit,
                Modifier.weight(1f),
            )
        }
    }
}

private fun nightLine(night: VitalNight): String {
    val parts = ArrayList<String>()
    night.hrv?.let { parts += "HRV ${VitalFormat.value(VitalMetric.Hrv, it)}" }
    night.lowestHr?.let { low ->
        parts += "Lowest HR ${VitalFormat.value(VitalMetric.NightHr, low)}" + (VitalFormat.clock(night)?.let { " at $it" } ?: "")
    }
    night.breath?.let { parts += "Breathing ${VitalFormat.value(VitalMetric.Breathing, it)}" }
    night.temp?.let { parts += "Temp ${VitalFormat.value(VitalMetric.Temperature, it)}" }
    return parts.joinToString(" ${StoryFormat.MIDDOT} ")
}

/**
 * The vitals of one night on the Nights screen. With an overnight series it draws the HRV and heart
 * rate curves on the bedtime to wake axis of the hypnogram above it. Without one it shows chips.
 */
@Composable
internal fun VitalsNightBlock(vitals: VitalsStory, sleep: SleepStory?, chosen: LocalDate) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    val night = vitals.nightOn(chosen)
    if (night == null) {
        SummaryLine("Night vitals", "no reading")
        return
    }
    val axis = overnightAxis(night, sleep?.nightOn(chosen), sleep?.stepMin ?: 5)
    val overnight = night.overnight
    if (axis == null || overnight == null) {
        VitalChips(night)
        return
    }
    val offset = axis.offsetOf(overnight.start)
    val plotHeight = OuraLabChart.MiniHeight * 1.5f
    Well(Modifier.fillMaxWidth().testTag("overnight-curves")) {
        Column {
            overnight.hrv?.let { series ->
                OvernightCurve(
                    series, offset, overnight.stepS, axis.spanS, axis.origin, VitalMetric.Hrv,
                    "Overnight HRV in 5 minute steps.",
                    Modifier.height(plotHeight + if (overnight.hr == null) OuraLabSpace.S2xl else OuraLabSpace.S0),
                    axis = overnight.hr == null,
                )
            }
            overnight.hr?.let { series ->
                OvernightCurve(
                    series, offset, overnight.stepS, axis.spanS, axis.origin, VitalMetric.NightHr,
                    "Overnight heart rate in 5 minute steps.",
                    Modifier.height(plotHeight + OuraLabSpace.S2xl),
                    markLowest = true,
                )
            }
            ChartLegend(OvernightLegend)
        }
    }
    BasicText(nightLine(night), style = type.caption.copy(color = palette.ink2))
}
