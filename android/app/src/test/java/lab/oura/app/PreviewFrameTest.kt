package lab.oura.app

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import java.io.File
import lab.oura.app.chart.ChartBody
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.ForestLayout
import lab.oura.app.chart.ForestRowMark
import lab.oura.app.chart.LagInput
import lab.oura.app.chart.LagMapLayout
import lab.oura.app.chart.MarkRect
import lab.oura.app.chart.layoutForest
import lab.oura.app.chart.layoutLagMap
import lab.oura.app.chart.lagBodyHeight
import lab.oura.app.chart.lagVariant
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.ChartTileFrame
import lab.oura.app.ui.oneByOneTile
import lab.oura.app.ui.LocalOuraType
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Focused 2x1, 2x2 and matrix previews use the tray tile, so every label
 * sits at least [OuraLabSpace.TilePadding] inside the tile and the measured
 * text fits the rect it is drawn in.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PreviewFrameTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun cellFootprintsAreOneByOne() {
        assertTrue(oneByOneTile("cell", 152))
        assertTrue(oneByOneTile("cell", 201))
        assertTrue(oneByOneTile("cell", 209))
        assertFalse(oneByOneTile("cell", 418))
        assertFalse(oneByOneTile("hero", 320))
        assertFalse(oneByOneTile("wide", 320))
    }

    @Test
    @Config(qualifiers = "w900dp-h800dp-mdpi")
    fun framedPreviewsKeepPaddingAndFitText() {
        var shot by mutableStateOf<FrameShot?>(null)
        var report by mutableStateOf("")
        var chipText by mutableStateOf(0f)
        var strongerText by mutableStateOf(0f)
        compose.setContent {
            val item = shot ?: return@setContent
            OuraTheme(dark = false, typeBase = item.base, reducedMotion = true) {
                val measurer = rememberTextMeasurer()
                val density = LocalDensity.current.density
                val pad = OuraLabSpace.TilePadding
                ChartTileFrame(
                    item.block,
                    Modifier.width((item.chartW + pad.value * 2).trayDp()).testTag("tile"),
                    stacked = false,
                    selected = false,
                    headerChip = true,
                ) {
                    ChartBody(
                        item.block,
                        Modifier.fillMaxWidth().height(item.chartH.trayDp()).testTag("chart-body"),
                        hero = false,
                        sparkline = false,
                        footprint = item.footprint,
                    )
                }
                val micro = LocalOuraType.current.micro
                report = fitReport(item, measurer, micro, density)
                chipText = measurer.measure(
                    "early signal",
                    micro.copy(fontWeight = FontWeight.SemiBold, lineHeight = micro.fontSize),
                ).size.width / density
                strongerText = measurer.measure(
                    "stronger",
                    micro.copy(lineHeight = micro.fontSize),
                ).size.width / density
            }
        }
        frames().forEach { item ->
            shot = item
            compose.waitForIdle()
            val tile = compose.onNodeWithTag("tile").getUnclippedBoundsInRoot()
            val chart = compose.onNodeWithTag("chart-body").getUnclippedBoundsInRoot()
            val pad = OuraLabSpace.TilePadding.value
            assertTrue("${item.name} left", chart.left.value - tile.left.value + 0.05f >= pad)
            assertTrue("${item.name} right", tile.right.value - chart.right.value + 0.05f >= pad)
            assertTrue("${item.name} top", chart.top.value - tile.top.value + 0.05f >= pad)
            assertTrue("${item.name} bottom", tile.bottom.value - chart.bottom.value + 0.05f >= pad)
            val chip = compose.onNodeWithTag("header-chip").getUnclippedBoundsInRoot()
            val title = compose.onNodeWithTag("header-title").getUnclippedBoundsInRoot()
            val count = compose.onNodeWithTag("header-n").getUnclippedBoundsInRoot()
            assertTrue("${item.name} chip left", chip.left.value - tile.left.value + 0.05f >= pad)
            assertTrue("${item.name} chip right", tile.right.value - chip.right.value + 0.05f >= pad)
            assertTrue("${item.name} chip vs title", chip.left.value + 0.5f >= title.right.value)
            assertTrue("${item.name} chip vs n", count.left.value + 0.5f >= chip.right.value)
            assertTrue("${item.name} n inside", tile.right.value - count.right.value + 0.05f >= pad)
            assertTrue("${item.name} chip text", chip.right.value - chip.left.value + 0.5f >= chipText)
            val swatch = compose.onNodeWithTag("header-swatch").getUnclippedBoundsInRoot()
            val swatchW = swatch.right.value - swatch.left.value
            val swatchH = swatch.bottom.value - swatch.top.value
            assertEquals("${item.name} swatch width", OuraLabSpace.S.value, swatchW, 0.6f)
            assertEquals("${item.name} swatch height", OuraLabSpace.S.value, swatchH, 0.6f)
            assertTrue(
                "${item.name} swatch gap",
                chip.right.value - swatch.right.value > OuraLabSpace.Xs.value + chipText * 0.4f,
            )
            assertEquals(item.name, "", report)
            if (item.name == "lag matrix") {
                val content = lagBodyHeight(
                    layoutLagMap(
                        item.block.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
                        item.chartW,
                        800f,
                        lab.oura.app.chart.LagVariant.MATRIX,
                        fontSize = 12f,
                        labelLine = 18f,
                    ),
                )
                val slack = item.chartH - content
                assertTrue("${item.name} hugs, slack $slack", slack in 0f..8f)
                val strongerEnd = 8f + 78f + 78f + 40f + strongerText
                assertTrue("${item.name} stronger fits", strongerEnd < item.chartW)
                val wellBottom = layoutLagMap(
                    item.block.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
                    item.chartW,
                    800f,
                    lab.oura.app.chart.LagVariant.MATRIX,
                    fontSize = 12f,
                    labelLine = 18f,
                ).wells.maxOf { it.box.bottom }
                assertTrue("${item.name} stronger line", wellBottom + 22f + 10f < content)
            }
        }
    }

    @Test
    @Config(qualifiers = "w400dp-h400dp-mdpi")
    fun oneByOneHeaderDoesNotTakeTheChip() {
        val block = load("normal_day.json").blocks.first { it.type == "bars" }
        compose.setContent {
            OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
                ChartTileFrame(
                    block,
                    Modifier.width(152.trayDp()).height(152.trayDp()),
                    stacked = true,
                    selected = false,
                    headerChip = true,
                ) {
                    ChartBody(block, Modifier.fillMaxWidth().height(40.trayDp()), hero = false, sparkline = false, footprint = ColumnsFootprint.ONE_BY_ONE)
                }
            }
        }
        assertEquals(0, compose.onAllNodesWithTag("header-chip").fetchSemanticsNodes().size)
    }

    @Test
    @Config(qualifiers = "w1000dp-h800dp-mdpi")
    fun coverAndLandscapeCellsDoNotTakeTheChip() {
        val block = load("normal_day.json").blocks.first { it.type == "bars" }.copy(early = true)
        var width by mutableStateOf(209)
        compose.setContent {
            OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
                ChartTileFrame(
                    block,
                    Modifier.width(width.trayDp()).height(width.trayDp()).testTag("cell"),
                    stacked = false,
                    selected = false,
                    headerChip = true,
                    oneByOne = true,
                ) {
                    ChartBody(
                        block,
                        Modifier.fillMaxWidth().height(40.trayDp()),
                        hero = false,
                        sparkline = false,
                        footprint = ColumnsFootprint.ONE_BY_ONE,
                    )
                }
            }
        }
        listOf(209, 201, 152).forEach { cell ->
            width = cell
            compose.waitForIdle()
            assertEquals("cell $cell", 0, compose.onAllNodesWithTag("header-chip").fetchSemanticsNodes().size)
        }
    }

    private fun frames(): List<FrameShot> {
        val forest = load("normal_day.json").blocks.first { it.type == "bars" }
        val lag = load("chart_lag_matrix.json").blocks.first()
        val wide = OuraLabSizeClass.fromWidth(400f).typeBase
        val medium = OuraLabSizeClass.fromWidth(704f).typeBase
        val matrix = layoutLagMap(
            lag.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
            616f,
            800f,
            lab.oura.app.chart.LagVariant.MATRIX,
            fontSize = 12f,
            labelLine = 18f,
        )
        val matrixH = lagBodyHeight(matrix)
        return listOf(
            FrameShot("forest wide", forest, 280f, 90f, wide, ColumnsFootprint.WIDE),
            FrameShot("forest large", forest, 280f, 272f, medium, ColumnsFootprint.WIDE),
            FrameShot("forest matrix", forest, 616f, matrixH, medium, ColumnsFootprint.DETAIL),
            FrameShot("lag wide", lag, 280f, 90f, wide, ColumnsFootprint.WIDE),
            FrameShot("lag large", lag, 280f, 272f, medium, ColumnsFootprint.WIDE),
            FrameShot("lag matrix", lag, 616f, matrixH, medium, ColumnsFootprint.DETAIL),
        )
    }

    private fun fitReport(item: FrameShot, measurer: TextMeasurer, micro: TextStyle, density: Float): String {
        val problems = mutableListOf<String>()
        if (item.block.type == "heatmap") {
            val cells = item.block.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) }
            val variant = lagVariant(item.footprint, item.chartW, item.chartH)
            val model = layoutLagMap(
                cells,
                item.chartW,
                item.chartH,
                variant,
                fontSize = micro.fontSize.value,
                labelLine = micro.lineHeight.value,
                well = OuraLabSpace.S2xl.value,
                gap = OuraLabSpace.Xs.value,
                pebble = OuraLabStroke.Pebble.value,
                inset = OuraLabSpace.S2xs.value,
                floorDiameter = OuraLabSpace.S.value,
            )
            checkLag(item, model, measurer, micro, density, problems)
        } else {
            val model = layoutForest(
                rows = item.block.tests.map {
                    lab.oura.app.chart.ForestInput(it.exposure, it.g, it.ciLow, it.ciHigh, it.n, it.nWith, it.nWithout)
                },
                n = item.block.n,
                earlyFlag = item.block.early,
                width = item.chartW,
                height = item.chartH,
                labelLine = micro.lineHeight.value,
            )
            checkForest(item, model, measurer, micro, density, problems)
        }
        return problems.joinToString("\n")
    }

    private fun checkLag(
        item: FrameShot,
        model: LagMapLayout,
        measurer: TextMeasurer,
        micro: TextStyle,
        density: Float,
        problems: MutableList<String>,
    ) {
        model.labels.forEach { label ->
            val style = micro.copy(
                fontWeight = if (label.strong) FontWeight.SemiBold else FontWeight.Normal,
                lineHeight = micro.fontSize,
            )
            fits(item.name, label.text, label.box, item.chartW, item.chartH, style, measurer, density, problems)
        }
        model.wells.forEach { well ->
            inside(item.name, "well", well.box, item.chartW, item.chartH, problems)
            val text = well.nText ?: return@forEach
            val style = micro.copy(lineHeight = micro.fontSize)
            fits(item.name, text, well.box, item.chartW, item.chartH, style, measurer, density, problems)
        }
        if (model.key) {
            val style = micro.copy(lineHeight = micro.fontSize)
            listOf("together", "opposite", "stronger").forEach { word ->
                val width = measurer.measure(word, style).size.width / density
                if (item.chartW < 360f && word == "stronger") return@forEach
                if (width > item.chartW) problems.add("${item.name} key '$word' is wider than the chart")
            }
        }
    }

    private fun checkForest(
        item: FrameShot,
        model: ForestLayout,
        measurer: TextMeasurer,
        micro: TextStyle,
        density: Float,
        problems: MutableList<String>,
    ) {
        val strong = micro.copy(fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
        model.rows.forEach { row ->
            fits(item.name, row.exposure, row.label, item.chartW, item.chartH, micro, measurer, density, problems)
            if (row.count.right > row.count.left) {
                fits(item.name, row.nText, row.count, item.chartW, item.chartH, strong, measurer, density, problems)
            }
            insideDot(item.name, row, item.chartW, item.chartH, problems)
        }
        listOfNotNull(model.less, model.more).forEach { end ->
            fits(item.name, end.text, end.box, item.chartW, item.chartH, micro, measurer, density, problems)
        }
    }

    private fun fits(
        name: String,
        text: String,
        box: MarkRect,
        chartW: Float,
        chartH: Float,
        style: TextStyle,
        measurer: TextMeasurer,
        density: Float,
        problems: MutableList<String>,
    ) {
        inside(name, text, box, chartW, chartH, problems)
        val laid = measurer.measure(text, style)
        val width = laid.size.width / density
        val height = laid.size.height / density
        val boxW = box.right - box.left
        val boxH = box.bottom - box.top
        if (width > boxW + 0.5f) problems.add("$name '$text' is $width dp in a $boxW dp rect")
        if (height > boxH + 1f) problems.add("$name '$text' is $height dp tall in a $boxH dp rect")
    }

    private fun inside(
        name: String,
        text: String,
        box: MarkRect,
        chartW: Float,
        chartH: Float,
        problems: MutableList<String>,
    ) {
        if (box.left < -0.5f || box.top < -0.5f || box.right > chartW + 0.5f || box.bottom > chartH + 0.5f) {
            problems.add("$name '$text' sits outside the chart at ${box.left},${box.top},${box.right},${box.bottom}")
        }
    }

    private fun insideDot(name: String, row: ForestRowMark, chartW: Float, chartH: Float, problems: MutableList<String>) {
        if (row.xDot < 0f || row.xDot > chartW || row.y < 0f || row.y > chartH) {
            problems.add("$name dot for ${row.exposure} sits outside the chart")
        }
    }

    private fun load(name: String): lab.oura.app.snapshot.Snapshot {
        return parseSnapshot(File("../../tests/fixtures/api/$name").readText())
    }
}

private data class FrameShot(
    val name: String,
    val block: ChartBlock,
    val chartW: Float,
    val chartH: Float,
    val base: Float,
    val footprint: ColumnsFootprint,
)
