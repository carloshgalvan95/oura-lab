package lab.oura.app.chart

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Density
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.ui.LocalOuraPalette
import lab.oura.app.ui.LocalOuraType
import lab.oura.app.ui.OuraPalette
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun ChartBody(
    block: ChartBlock?,
    modifier: Modifier,
    hero: Boolean,
    sparkline: Boolean,
    footprint: ColumnsFootprint = ColumnsFootprint.WIDE,
    selected: Int? = null,
    suppressEarlyChip: Boolean = false,
) {
    when {
        block == null -> EmptyBody(modifier)
        block.type == "line" && block.n == 0 -> RakedChart(modifier)
        block.type == "line" && sparkline && (block.early || block.n < CALIBRATION_NIGHTS) ->
            EarlyMini(block, modifier)
        block.type == "line" -> LineChart(block, modifier, hero, sparkline, suppressEarlyChip)
        block.type == "columns" && block.n == 0 -> RakedChart(modifier)
        block.type == "columns" -> ColumnsChart(block, modifier, footprint, suppressEarlyChip)
        block.type == "scatter" && block.n == 0 -> RakedChart(modifier)
        block.type == "scatter" -> ScatterChart(block, modifier, hero, footprint, selected, suppressEarlyChip)
        block.type == "stacked" && block.n == 0 -> RakedChart(modifier)
        block.type == "stacked" -> StackedChart(block, modifier, footprint, selected, suppressEarlyChip)
        block.type == "bars" && (block.n == 0 || block.tests.isEmpty()) -> RakedChart(modifier)
        block.type == "bars" -> ForestChart(block, modifier, footprint)
        block.type == "heatmap" && (block.n == 0 || block.cells.isEmpty() || block.cells.none { it.rho != null }) ->
            RakedChart(modifier, "No lag readings yet.", sentenceFirst = true)
        block.type == "heatmap" -> LagMapChart(block, modifier, footprint)
        else -> EmptyBody(modifier)
    }
}

@Composable
fun LineChart(
    block: ChartBlock,
    modifier: Modifier,
    hero: Boolean,
    sparkline: Boolean,
    suppressEarlyChip: Boolean = false,
) {
    val early = block.early || block.n in 1 until CALIBRATION_NIGHTS
    Column(modifier) {
        if (early && !sparkline) {
            if (!suppressEarlyChip) {
                EarlyChip()
                Spacer(Modifier.height(OuraLabSpace.Xs))
            }
            PebbleRow(block.n)
            Spacer(Modifier.height(OuraLabSpace.Xs))
        }
        val colors = LocalOuraPalette.current
        val type = LocalOuraType.current
        val measurer = rememberTextMeasurer()
        BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
            val model = layoutLine(
                values = block.index,
                days = block.days,
                n = block.n,
                earlyFlag = block.early,
                width = maxWidth.value,
                height = maxHeight.value,
                sparkline = sparkline,
            )
            Canvas(Modifier.fillMaxSize()) {
                drawLineChart(model, colors, measurer, type.label, hero, sparkline)
            }
        }
    }
}

@Composable
fun ColumnsChart(
    block: ChartBlock,
    modifier: Modifier,
    footprint: ColumnsFootprint = ColumnsFootprint.WIDE,
    suppressEarlyChip: Boolean = false,
) {
    val early = block.early || block.n in 1 until CALIBRATION_NIGHTS
    BoxWithConstraints(modifier) {
        val roomForChip = footprint != ColumnsFootprint.ONE_BY_ONE && maxHeight >= 120.trayDp()
        Column(Modifier.fillMaxSize()) {
            if (early && roomForChip && !suppressEarlyChip) {
                EarlyChip()
                Spacer(Modifier.height(OuraLabSpace.Xs))
                PebbleRow(block.n)
            }
            val colors = LocalOuraPalette.current
            val type = LocalOuraType.current
            val measurer = rememberTextMeasurer()
            val density = LocalDensity.current
            val faces = listOf(type.metricL, type.metricM, type.micro).map { face ->
                face.copy(fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum", color = colors.ink)
            }
            val captionStyle = type.caption.copy(color = colors.ink2)
            val headline = block.balance.lastOrNull { it != null }?.let { formatMark(it) } ?: ""
            val metrics = oneByOneType(measurer, density, faces, captionStyle, headline, "Last night")
            BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
                val model = layoutColumns(
                    values = block.balance,
                    days = block.days,
                    n = block.n,
                    earlyFlag = block.early,
                    width = maxWidth.value,
                    height = maxHeight.value,
                    footprint = footprint,
                    type = metrics,
                )
                val metric = faces[model.numberStep.coerceIn(0, faces.lastIndex)]
                Canvas(Modifier.fillMaxSize()) {
                    drawColumnsChart(model, colors, measurer, type.label, metric, captionStyle)
                }
            }
        }
    }
}

private fun DrawScope.drawLineChart(
    model: LineLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    label: TextStyle,
    hero: Boolean,
    sparkline: Boolean,
) {
    if (model.empty) return
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.DashOn.toPx(), OuraLabStroke.DashOff.toPx()),
    )
    model.gridY.forEach { y ->
        drawLine(
            colors.hairline,
            Offset(0f, y.let { it * density }),
            Offset(size.width, y.let { it * density }),
            strokeWidth = OuraLabStroke.Hairline.toPx(),
        )
    }
    if (model.early) {
        clipRect {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.earlyRegion.alpha, colors.earlyRegion)
        }
    }
    if (!sparkline) model.raw.forEach { point ->
        val center = Offset(point.x.let { it * density }, point.y.let { it * density })
        val radius = OuraLabSpace.S2xs.toPx()
        if (model.hollow) {
            drawCircle(colors.tile, radius, center)
            drawCircle(
                colors.ink3,
                radius,
                center,
                style = Stroke(width = OuraLabStroke.Hairline.toPx(), pathEffect = dash),
            )
        } else {
            drawCircle(colors.rawPoint, radius, center)
        }
    }
    val stroke = when {
        sparkline -> OuraLabStroke.Sparkline.toPx()
        hero -> OuraLabStroke.Hero.toPx()
        else -> OuraLabStroke.DataPrimary.toPx()
    }
    model.meanRuns.forEachIndexed { runIndex, run ->
        val curves = model.curves.getOrElse(runIndex) { emptyList() }
        if (run.size < 2) return@forEachIndexed
        val path = Path().apply {
            moveTo(run.first().x.let { it * density }, run.first().y.let { it * density })
            curves.forEach { span ->
                cubicTo(
                    span.c1x.let { it * density },
                    span.c1y.let { it * density },
                    span.c2x.let { it * density },
                    span.c2y.let { it * density },
                    span.x.let { it * density },
                    span.y.let { it * density },
                )
            }
        }
        val alpha = if (model.early) 0.25f + 0.75f * (runIndex + 1f) / model.meanRuns.size else 1f
        drawPath(
            path,
            colors.moss.copy(alpha = alpha),
            style = Stroke(
                width = stroke,
                pathEffect = if (model.early || model.hollow) dash else null,
            ),
        )
    }
    model.today?.let { today ->
        val radius = if (sparkline) 3.5f.trayDp().toPx() else (OuraLabStroke.Today / 2).toPx()
        val center = Offset(today.x.let { it * density }, today.y.let { it * density })
        drawCircle(colors.tile, radius + OuraLabStroke.TodayHalo.toPx(), center)
        drawCircle(colors.ink, radius, center)
    }
    val strong = label.copy(color = colors.ink, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
    val quiet = label.copy(color = colors.ink3)
    model.ticks.filter { it.kept }.forEach { tick ->
        paint(
            measurer,
            tick.text,
            tick.x.let { it * density },
            tick.y.let { it * density },
            if (tick.priority >= 3) strong else quiet,
            tick.start,
        )
    }
    model.endLabel?.let { mark ->
        paint(measurer, mark.text, mark.x.let { it * density }, mark.y.let { it * density }, strong)
    }
}

private fun DrawScope.drawColumnsChart(
    model: ColumnsLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    label: TextStyle,
    metric: TextStyle,
    caption: TextStyle,
) {
    if (model.empty) return
    model.numberBox?.let { box ->
        model.headline?.let { text ->
            paintInRow(measurer, text, box, metric)
        }
    }
    model.captionBox?.let { box ->
        model.caption?.let { text ->
            paintInRow(measurer, text, box, caption)
        }
    }
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.DashOn.toPx(), OuraLabStroke.DashOff.toPx()),
    )
    if (!model.oneByOne) model.gridY.take(3).forEach { y ->
        drawLine(
            colors.hairline,
            Offset(0f, y.let { it * density }),
            Offset(model.columnRight.let { it * density }, y.let { it * density }),
            strokeWidth = OuraLabStroke.Hairline.toPx(),
        )
    }
    val radius = OuraLabSpace.S2xs.toPx()
    model.columns.forEach { column ->
        val color = if (column.above) colors.moss else colors.clay
        val top = column.top.let { it * density }
        val left = column.x.let { it * density }
        val width = column.width.let { it * density }
        val height = column.height.let { it * density }
        if (model.hollow) {
            drawRoundRect(
                color = colors.tile,
                topLeft = Offset(left, top),
                size = Size(width, height),
                cornerRadius = CornerRadius(radius, radius),
            )
            drawRoundRect(
                color = color,
                topLeft = Offset(left, top),
                size = Size(width, height),
                cornerRadius = CornerRadius(radius, radius),
                style = Stroke(width = OuraLabStroke.DataSecondary.toPx(), pathEffect = dash),
            )
        } else {
            drawRoundRect(
                color = color,
                topLeft = Offset(left, top),
                size = Size(width, height),
                cornerRadius = CornerRadius(radius, radius),
            )
            squareInnerEnd(column, model.zeroY, color)
        }
        if (column.weekend) {
            clipRect(left, top, left + width, top + height) {
                hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), colors.weekendHatch.alpha, colors.weekendHatch)
            }
        }
    }
    drawLine(
        colors.stone,
        Offset(0f, model.zeroY.let { it * density }),
        Offset(size.width, model.zeroY.let { it * density }),
        strokeWidth = OuraLabStroke.Hairline.toPx(),
    )
    val strong = label.copy(color = colors.ink, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
    val quiet = label.copy(color = colors.ink3)
    if (!model.oneByOne) {
        model.lastLabel?.let { mark ->
            paintTopLeft(
                measurer,
                mark.text,
                mark.box.left.let { it * density },
                mark.box.top.let { it * density },
                strong,
            )
        }
    }
    if (!model.oneByOne) model.ticks.filter { it.kept }.forEach { tick ->
        paint(
            measurer,
            tick.text,
            tick.x.let { it * density },
            tick.y.let { it * density },
            if (tick.priority >= 3) strong else quiet,
            tick.start,
        )
    }
}

private fun DrawScope.squareInnerEnd(column: ColumnMark, zeroY: Float, color: androidx.compose.ui.graphics.Color) {
    val radius = OuraLabSpace.S2xs.toPx()
    val left = column.x.let { it * density }
    val width = column.width.let { it * density }
    val zero = zeroY.let { it * density }
    if (column.above) {
        drawRect(color, Offset(left, zero - radius), Size(width, radius))
    } else {
        drawRect(color, Offset(left, zero), Size(width, radius))
    }
}

internal fun DrawScope.hatch(
    colors: OuraPalette,
    gap: Float,
    width: Float,
    alpha: Float,
    paint: androidx.compose.ui.graphics.Color = colors.ink3,
) {
    val ink = paint.copy(alpha = alpha)
    var x = -size.height
    while (x < size.width + size.height) {
        drawLine(ink, Offset(x, size.height), Offset(x + size.height, 0f), strokeWidth = width)
        x += gap
    }
}

private fun oneByOneType(
    measurer: TextMeasurer,
    density: Density,
    faces: List<TextStyle>,
    caption: TextStyle,
    headline: String,
    captionText: String,
): OneByOneType {
    fun advance(style: TextStyle, text: String): Float {
        if (text.isEmpty()) return 0f
        val width = measurer.measure(text, style).size.width
        return with(density) { width.toDp().value }
    }
    fun line(style: TextStyle): Float = with(density) { style.lineHeight.toDp().value }
    return OneByOneType(
        numberLines = faces.map { line(it) },
        numberWidths = faces.map { advance(it, headline) },
        captionLine = line(caption),
        captionWidth = advance(caption, captionText),
    )
}

private fun DrawScope.paintInRow(
    measurer: TextMeasurer,
    text: String,
    box: MarkRect,
    style: TextStyle,
) {
    val left = box.left * density
    val top = box.top * density
    val right = box.right * density
    val bottom = box.bottom * density
    clipRect(left, top, right, bottom) {
        paintTopLeft(measurer, text, left, top, style)
    }
}

private fun DrawScope.paintTopLeft(
    measurer: TextMeasurer,
    text: String,
    x: Float,
    y: Float,
    style: TextStyle,
) {
    if (text.isEmpty()) return
    drawText(measurer.measure(text, style), topLeft = Offset(x, y))
}

private fun DrawScope.paint(
    measurer: TextMeasurer,
    text: String,
    x: Float,
    y: Float,
    style: TextStyle,
    start: Boolean = false,
) {
    if (text.isEmpty()) return
    val laid = measurer.measure(text, style)
    val left = if (start) x else x - laid.size.width / 2f
    drawText(laid, topLeft = Offset(left, y - laid.size.height))
}

@Composable
internal fun HeaderSignalChip(modifier: Modifier = Modifier) {
    val colors = LocalOuraPalette.current
    Row(
        modifier
            .border(OuraLabStroke.Hairline, colors.ochre, RoundedCornerShape(OuraLabRadius.Xs))
            .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.S2xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier
                .testTag("header-swatch")
                .size(OuraLabSpace.S)
                .clipToBounds(),
        ) {
            Canvas(Modifier.matchParentSize()) {
                hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), 0.55f, colors.moss)
            }
        }
        Spacer(Modifier.width(OuraLabSpace.Xs))
        BasicText(
            "early signal",
            style = LocalOuraType.current.micro.copy(color = colors.ink2, fontWeight = FontWeight.SemiBold),
        )
    }
}

@Composable
internal fun EarlyChip() {
    val colors = LocalOuraPalette.current
    Row(Modifier.testTag("chart-early-chip"), verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier
                .size(OuraLabStroke.Pebble)
                .border(OuraLabStroke.Hairline, colors.ochre, RoundedCornerShape(OuraLabRadius.Xs)),
        )
        Spacer(Modifier.width(OuraLabSpace.Xs))
        BasicText(
            "early signal",
            style = LocalOuraType.current.micro.copy(color = colors.ochre),
            modifier = Modifier
                .border(OuraLabStroke.Hairline, colors.ochre, RoundedCornerShape(OuraLabRadius.Xs))
                .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.Xs),
        )
    }
}

@Composable
internal fun PebbleRow(n: Int) {
    val colors = LocalOuraPalette.current
    val filled = n.coerceIn(0, CALIBRATION_NIGHTS)
    Row(verticalAlignment = Alignment.CenterVertically) {
        repeat(CALIBRATION_NIGHTS) { index ->
            val on = index < filled
            Box(
                Modifier
                    .padding(end = OuraLabSpace.Xs)
                    .size(OuraLabStroke.Pebble)
                    .background(if (on) colors.ink else colors.tile, CircleShape)
                    .border(OuraLabStroke.Hairline, colors.ink3, CircleShape),
            )
        }
        BasicText(
            "$n of $CALIBRATION_NIGHTS",
            style = LocalOuraType.current.micro.copy(color = LocalOuraPalette.current.ink2),
        )
    }
}

@Composable
private fun EarlyMini(block: ChartBlock, modifier: Modifier) {
    Column(modifier) {
        EarlyChip()
        Spacer(Modifier.height(OuraLabSpace.S))
        PebbleRow(block.n)
    }
}

@Composable
fun RakedChart(modifier: Modifier, sentence: String = "Nothing to draw.", sentenceFirst: Boolean = false) {
    val colors = LocalOuraPalette.current
    if (sentenceFirst) {
        Column(modifier.padding(OuraLabSpace.S)) {
            BasicText(sentence, style = LocalOuraType.current.caption.copy(color = colors.ink))
            Spacer(Modifier.height(OuraLabSpace.S))
            Box(Modifier.size(OuraLabSpace.S2xl).background(colors.clay, CircleShape))
            Spacer(Modifier.height(OuraLabSpace.S))
            repeat(3) {
                Box(Modifier.fillMaxWidth().height(OuraLabStroke.Hairline).background(colors.hairline))
                Spacer(Modifier.height(OuraLabSpace.S))
            }
        }
        return
    }
    Column(modifier.padding(OuraLabSpace.S)) {
        repeat(4) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(OuraLabStroke.Hairline)
                    .background(colors.hairline),
            )
            Spacer(Modifier.height(OuraLabSpace.S))
        }
        Box(
            Modifier
                .size(OuraLabSpace.S2xl)
                .background(colors.clay, CircleShape),
        )
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText(
            sentence,
            style = LocalOuraType.current.caption.copy(color = colors.ink),
        )
    }
}

@Composable
private fun EmptyBody(modifier: Modifier) {
    Box(
        modifier
            .background(LocalOuraPalette.current.sunken, RoundedCornerShape(OuraLabRadius.Inner)),
    )
}
