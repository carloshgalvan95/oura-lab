package lab.oura.app.chart

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.ui.LocalOuraPalette
import lab.oura.app.ui.LocalOuraType
import lab.oura.app.ui.OuraPalette
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun ForestChart(block: ChartBlock, modifier: Modifier, footprint: ColumnsFootprint) {
    val early = block.early || block.n in 1 until CALIBRATION_NIGHTS
    val oneByOne = footprint == ColumnsFootprint.ONE_BY_ONE
    BoxWithConstraints(modifier) {
        val room = !oneByOne && maxHeight >= 120.trayDp()
        Column(Modifier.fillMaxSize()) {
            if (early && room) {
                EarlyChip()
                Spacer(Modifier.height(OuraLabSpace.Xs))
                PebbleRow(block.n)
            }
            val colors = LocalOuraPalette.current
            val type = LocalOuraType.current
            val measurer = rememberTextMeasurer()
            BoxWithConstraints(Modifier.fillMaxWidth().weight(1f)) {
                val model = layoutForest(
                    rows = block.tests.map {
                        ForestInput(it.exposure, it.g, it.ciLow, it.ciHigh, it.n, it.nWith, it.nWithout)
                    },
                    n = block.n,
                    earlyFlag = block.early,
                    width = maxWidth.value,
                    height = maxHeight.value,
                    labelLine = type.micro.lineHeight.value,
                )
                Canvas(Modifier.fillMaxSize()) {
                    drawForest(model, colors, measurer, type.micro, early)
                }
            }
        }
    }
}

private fun DrawScope.drawForest(
    model: ForestLayout,
    colors: OuraPalette,
    measurer: TextMeasurer,
    micro: TextStyle,
    early: Boolean,
) {
    if (model.empty) return
    val label = micro.copy(color = colors.ink2)
    val strong = micro.copy(color = colors.ink, fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
    val quiet = micro.copy(color = colors.ink3)
    if (early && model.rows.isNotEmpty()) {
        val top = model.rows.first().y - FOREST_DOT_RADIUS - 4f
        val bottom = model.rows.last().y + FOREST_DOT_RADIUS + 4f
        clipRect(model.plotLeft * density, top * density, model.plotRight * density, bottom * density) {
            hatch(colors, OuraLabStroke.HatchGap.toPx(), OuraLabStroke.HatchWidth.toPx(), 0.28f)
        }
    }
    drawLine(
        colors.stone,
        Offset(model.zeroX * density, 2f * density),
        Offset(model.zeroX * density, (model.rows.last().y + FOREST_DOT_RADIUS + 6f) * density),
        strokeWidth = OuraLabStroke.Hairline.toPx(),
    )
    val dash = PathEffect.dashPathEffect(
        floatArrayOf(OuraLabStroke.RefDashOn.toPx(), OuraLabStroke.RefDashOff.toPx()),
    )
    model.rows.forEach { row ->
        val y = row.y * density
        val stroke = Stroke(
            width = OuraLabStroke.DataSecondary.toPx(),
            pathEffect = if (row.hollow) dash else null,
            cap = androidx.compose.ui.graphics.StrokeCap.Round,
        )
        drawLine(colors.ink, Offset(row.xLow * density, y), Offset(row.xHigh * density, y), strokeWidth = stroke.width, pathEffect = stroke.pathEffect, cap = stroke.cap)
        val center = Offset(row.xDot * density, y)
        val radius = OuraLabSpace.S.toPx() / 2f
        if (row.hollow) {
            drawCircle(colors.tile, radius, center)
            drawCircle(colors.moss, radius, center, style = Stroke(OuraLabStroke.DataSecondary.toPx(), pathEffect = dash))
        } else {
            drawCircle(colors.moss, radius, center)
        }
        paintForest(measurer, row.exposure, row.label, label)
        if (row.count.right > row.count.left) paintForest(measurer, row.nText, row.count, strong)
    }
    model.less?.let { paintForest(measurer, it.text, it.box, quiet) }
    model.more?.let { paintForest(measurer, it.text, it.box, quiet) }
}

private fun DrawScope.paintForest(
    measurer: TextMeasurer,
    text: String,
    box: MarkRect,
    style: TextStyle,
) {
    clipRect(box.left * density, box.top * density, box.right * density, box.bottom * density) {
        drawText(measurer.measure(text, style), topLeft = androidx.compose.ui.geometry.Offset(box.left * density, box.top * density))
    }
}
