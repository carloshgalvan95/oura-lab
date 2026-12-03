package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import lab.oura.app.chart.CALIBRATION_NIGHTS
import lab.oura.app.chart.DetailCanvas
import lab.oura.app.chart.DetailPlot
import lab.oura.app.chart.HeaderSignalChip
import lab.oura.app.chart.RakedChart
import lab.oura.app.chart.countZones
import lab.oura.app.chart.detailCanvas
import lab.oura.app.chart.detailMetrics
import lab.oura.app.chart.detailPlotHeight
import lab.oura.app.chart.detailRangeCount
import lab.oura.app.chart.formatMark
import lab.oura.app.chart.zoneName
import lab.oura.app.snapshot.ChartBlock
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun DetailScreen(
    block: ChartBlock,
    verdict: String,
    widthDp: Int,
    stale: Boolean,
    onBack: () -> Unit,
    backLabel: String,
    modifier: Modifier = Modifier,
) {
    val canvas = detailCanvas(widthDp)
    val metrics = detailMetrics(canvas)
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val hero = block.type == "line" && block.id == "fatigue"
    val early = block.early || (block.n in 1 until CALIBRATION_NIGHTS)
    val low = block.n in 1 until 5
    val empty = block.n == 0 || (block.type == "columns" && block.balance.isEmpty()) || (block.type == "line" && block.index.isEmpty())
    var range by rememberSaveable(block.id) { mutableStateOf("1 mo") }
    val source = if (block.type == "columns") block.balance else block.index
    val count = detailRangeCount(range, source.size)
    val shown = if (count == source.size) block else block.copy(
        n = count,
        days = block.days.takeLast(count),
        index = block.index.takeLast(count),
        balance = block.balance.takeLast(count),
    )
    val last = source.lastOrNull { it != null }
    Column(
        modifier
            .fillMaxSize()
            .background(colors.ground)
            .verticalScroll(rememberScrollState())
            .padding(horizontal = metrics.margin.trayDp())
            .testTag("detail"),
    ) {
        if (canvas != DetailCanvas.LANDSCAPE) {
            Spacer(Modifier.height(OuraLabSpace.ScreenTopMa))
        }
        Row(Modifier.fillMaxWidth().height(OuraLabSpace.S4xl), verticalAlignment = Alignment.CenterVertically) {
            BasicText(
                "‹ $backLabel",
                style = type.label.copy(color = colors.ink2),
                modifier = Modifier.clickable(
                    interactionSource = MutableInteractionSource(),
                    indication = null,
                    onClick = onBack,
                ).testTag("detail-back"),
            )
            if (metrics.controlInTopBar && !empty && !early && !low) {
                Spacer(Modifier.weight(1f))
                ControlPill(range, onSelect = { range = it })
            }
        }
        val kicker = detailKicker(block, hero, range, early)
        BasicText(
            if (stale) "$kicker · not updated today" else kicker,
            style = type.micro.copy(color = if (stale) colors.ochre else colors.ink3),
            maxLines = 1,
        )
        Spacer(Modifier.height(OuraLabSpace.Xs))
        val title = if (hero) verdict else labelFor(block.id)
        val titleStyle = (if (hero) type.titleSection else type.titleScreen).copy(color = colors.ink)
        if (early && !empty) {
            BasicText(title, style = titleStyle, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(OuraLabSpace.Xs))
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                HeaderSignalChip()
                Spacer(Modifier.width(OuraLabSpace.S))
                BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
            }
        } else {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                BasicText(title, style = titleStyle, maxLines = 2, modifier = Modifier.weight(1f))
                BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
            }
        }
        if (!empty && !metrics.controlInTopBar) {
            Spacer(Modifier.height(OuraLabSpace.S))
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
                Column(Modifier.weight(1f)) {
                    if (last != null && !low) {
                        BasicText(formatMark(last), style = type.metricXl.copy(color = colors.ink))
                        BasicText(numeralCaption(hero, block, last), style = type.caption.copy(color = colors.ink2))
                    }
                }
                if (!early && !low) ControlPill(range, onSelect = { range = it })
            }
        }
        Spacer(Modifier.height(OuraLabSpace.M))
        val bodyWidth = (metrics.contentWidth - OuraLabSpace.TilePadding.value * 2).coerceAtLeast(80f)
        val plot = detailPlotHeight(bodyWidth, metrics.plotAspect)
        Box(
            Modifier
                .fillMaxWidth()
                .height((plot + OuraLabSpace.TilePadding.value * 2).trayDp())
                .clip(RoundedCornerShape(OuraLabRadius.Tile))
                .background(colors.tile)
                .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
                .padding(OuraLabSpace.TilePadding)
                .testTag("detail-chart"),
        ) {
            if (empty) {
                RakedChart(Modifier.fillMaxSize(), emptySentence(block))
            } else {
                DetailPlot(shown, hero, Modifier.fillMaxSize())
            }
        }
        if (canvas == DetailCanvas.PORTRAIT) {
            Spacer(Modifier.height(OuraLabSpace.CreaseMa))
        }
        if (!empty && !low && hero) {
            Spacer(Modifier.height(OuraLabSpace.Gutter))
            ZoneTile(shown.index)
        }
        if (!empty) {
            Spacer(Modifier.height(OuraLabSpace.Gutter))
            NightsTile(shown.index.ifEmpty { shown.balance })
        }
        Spacer(Modifier.height(OuraLabSpace.M))
        BasicText(
            detailNote(hero, block),
            style = type.annotation.copy(color = colors.ink2, fontStyle = FontStyle.Italic),
        )
        Spacer(Modifier.height(OuraLabSpace.SectionGap))
    }
}

@Composable
private fun ControlPill(selected: String, onSelect: (String) -> Unit) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(
        Modifier
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .background(colors.sunken)
            .padding(OuraLabSpace.Xs)
            .testTag("detail-range"),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs),
    ) {
        listOf("1 wk", "1 mo").forEach { label ->
            val on = label == selected
            BasicText(
                label,
                style = type.label.copy(color = if (on) colors.ink else colors.ink2, fontWeight = if (on) FontWeight.SemiBold else FontWeight.Medium),
                modifier = Modifier
                    .clip(RoundedCornerShape(OuraLabRadius.Full))
                    .background(if (on) colors.tile else colors.sunken)
                    .clickable(
                        interactionSource = MutableInteractionSource(),
                        indication = null,
                        onClick = { onSelect(label) },
                    )
                    .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs),
            )
        }
    }
}

@Composable
private fun NightsTile(values: List<Float?>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-nights"),
    ) {
        BasicText("Nights", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
            values.take(28).forEach { value ->
                val filled = value != null
                Box(
                    Modifier
                        .width(OuraLabStroke.Pebble)
                        .height(OuraLabStroke.Pebble)
                        .background(if (filled) colors.ink2 else colors.tile, CircleShape)
                        .border(OuraLabStroke.Hairline, if (filled) colors.ink2 else colors.stone, CircleShape),
                )
            }
        }
    }
}

@Composable
private fun ZoneTile(values: List<Float?>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val counts = countZones(values)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-zones"),
    ) {
        BasicText("Nights by zone", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        listOf("recover" to counts.recover, "hold" to counts.hold, "push" to counts.push).forEach { (name, count) ->
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                BasicText(name, style = type.micro.copy(color = colors.ink3), modifier = Modifier.width(OuraLabSpace.S5xl))
                Row(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                    repeat(count.coerceAtMost(18)) {
                        val color = when (name) {
                            "recover" -> colors.recover
                            "push" -> colors.push
                            else -> colors.hold
                        }
                        Box(Modifier.width(OuraLabStroke.Pebble).height(OuraLabStroke.Pebble).background(color, CircleShape))
                    }
                }
                BasicText("$count", style = type.micro.copy(color = colors.ink))
            }
            Spacer(Modifier.height(OuraLabSpace.Xs))
        }
    }
}

private fun detailKicker(block: ChartBlock, hero: Boolean, range: String, early: Boolean): String {
    if (hero) return "Today's finding"
    val kind = if (block.type == "columns") "Columns" else "Line"
    if (early) return kind
    val window = if (range == "1 wk") "last 7 days" else "last 28 days"
    return "$kind · $window"
}

private fun numeralCaption(hero: Boolean, block: ChartBlock, last: Float): String {
    if (hero) return "index today, ${zoneName(last)} zone"
    return if (block.type == "columns") "last night" else "last night"
}

private fun emptySentence(block: ChartBlock): String = when (block.type) {
    "columns" -> "No balance yet. Columns start after the first day."
    else -> "No readings yet. The chart starts after the first night."
}

private fun detailNote(hero: Boolean, block: ChartBlock): String = when {
    hero -> "Zones are fixed bands of the index: above 0.75 recover, below -0.5 push."
    block.type == "columns" -> "Above zero: more recovery minutes than stress minutes that day."
    else -> "Dots are single nights. The line is the 7-night mean."
}
