package lab.oura.app

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import lab.oura.app.chart.ChartBody
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.LagInput
import lab.oura.app.chart.LagVariant
import lab.oura.app.chart.lagBodyHeight
import lab.oura.app.chart.layoutLagMap
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.ChartTileFrame
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabSizeClass
import java.io.File
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ChartFocusTest {
    @get:Rule
    val compose = createComposeRule()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    @Test
    @Config(qualifiers = "w900dp-h700dp-mdpi")
    fun focusedCharts() {
        var request by mutableStateOf<Shot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            OuraTheme(dark = shot.dark, typeBase = shot.typeBase, reducedMotion = true) {
                Box(
                    Modifier
                        .testTag("chart")
                        .width(shot.box.first.trayDp())
                        .height(shot.box.second.trayDp()),
                ) {
                    ChartBody(
                        shot.block,
                        Modifier.fillMaxSize(),
                        hero = shot.hero,
                        sparkline = shot.sparkline,
                        footprint = shot.footprint,
                    )
                }
            }
        }
        val normal = load("normal_day.json")
        val early = load("early_signal.json")
        val empty = load("empty_block.json")
        val line = listOf(
            "phone" to (280 to 200),
            "cover" to (390 to 120),
            "portrait" to (400 to 180),
            "landscape" to (380 to 220),
        )
        val columns = listOf(
            "phone" to (140 to 110),
            "cover" to (170 to 140),
            "portrait" to (140 to 110),
            "landscape" to (160 to 140),
        )
        listOf(false, true).forEach { dark ->
            val theme = if (dark) "dark" else "light"
            line.forEach { (size, box) ->
                val base = baseFor(size)
                grab("chart_line_${size}_normal_$theme", box, dark, base, normal.blocks.first(), hero = size != "landscape", sparkline = false) { request = it }
                grab("chart_line_${size}_early_$theme", box, dark, base, early.blocks.first(), hero = true, sparkline = false) { request = it }
                grab("chart_line_${size}_empty_$theme", box, dark, base, empty.blocks.first(), hero = true, sparkline = false) { request = it }
            }
            columns.forEach { (size, box) ->
                val source = if (size == "phone") early else normal
                val state = if (size == "phone") "early" else "normal"
                grab(
                    "chart_columns_${size}_${state}_$theme",
                    box,
                    dark,
                    baseFor(size),
                    source.blocks.first { it.type == "columns" },
                    hero = false,
                    sparkline = false,
                    footprint = ColumnsFootprint.ONE_BY_ONE,
                ) { request = it }
                if (size != "phone") {
                    grab(
                        "chart_columns_${size}_early_$theme",
                        box,
                        dark,
                        baseFor(size),
                        early.blocks.first { it.type == "columns" },
                        hero = false,
                        sparkline = false,
                        footprint = ColumnsFootprint.ONE_BY_ONE,
                    ) { request = it }
                }
            }
            grab("chart_sparkline_normal_$theme", 140 to 56, dark, 16f, normal.blocks.first(), hero = false, sparkline = true) { request = it }
            grab("chart_sparkline_early_$theme", 140 to 56, dark, 16f, early.blocks.first(), hero = false, sparkline = true) { request = it }
        }
    }

    @Test
    @Config(qualifiers = "w900dp-h700dp-mdpi")
    fun focusedScatterAndStacked() {
        var request by mutableStateOf<Shot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            OuraTheme(dark = shot.dark, typeBase = shot.typeBase, reducedMotion = true) {
                Box(
                    Modifier
                        .testTag("chart")
                        .width(shot.box.first.trayDp())
                        .height(shot.box.second.trayDp()),
                ) {
                    ChartBody(
                        shot.block,
                        Modifier.fillMaxSize(),
                        hero = shot.hero,
                        sparkline = shot.sparkline,
                        footprint = shot.footprint,
                    )
                }
            }
        }
        val normal = load("normal_day.json")
        val early = load("early_signal.json")
        val empty = load("chart_empty_series.json")
        val sizes = listOf(
            "phone" to (112 to 54),
            "cover" to (169 to 145),
            "portrait" to (112 to 71),
            "wide" to (280 to 90),
        )
        listOf(false, true).forEach { dark ->
            val theme = if (dark) "dark" else "light"
            sizes.forEach { (size, box) ->
                val base = baseFor(if (size == "portrait" || size == "wide") "portrait" else size)
                val oneByOne = size != "wide"
                val footprint = if (oneByOne) ColumnsFootprint.ONE_BY_ONE else ColumnsFootprint.WIDE
                grab("chart_scatter_${size}_normal_$theme", box, dark, base, normal.blocks.first { it.type == "scatter" }, false, false, footprint) { request = it }
                grab("chart_scatter_${size}_early_$theme", box, dark, base, early.blocks.first { it.type == "scatter" }, false, false, footprint) { request = it }
                grab("chart_scatter_${size}_empty_$theme", box, dark, base, empty.blocks.first { it.type == "scatter" }, false, false, footprint) { request = it }
                grab("chart_stacked_${size}_normal_$theme", box, dark, base, normal.blocks.first { it.type == "stacked" }, false, false, footprint) { request = it }
                grab("chart_stacked_${size}_early_$theme", box, dark, base, early.blocks.first { it.type == "stacked" }, false, false, footprint) { request = it }
                grab("chart_stacked_${size}_empty_$theme", box, dark, base, empty.blocks.first { it.type == "stacked" }, false, false, footprint) { request = it }
            }
        }
    }

    @Test
    @Config(qualifiers = "w900dp-h700dp-mdpi")
    fun focusedForestAndLagMap() {
        var request by mutableStateOf<Shot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            OuraTheme(dark = shot.dark, typeBase = shot.typeBase, reducedMotion = true) {
                if (shot.framed) {
                    val pad = (OuraLabSpace.TilePadding.value * 2).toInt()
                    ChartTileFrame(
                        shot.block,
                        Modifier.width((shot.box.first + pad).trayDp()).testTag("chart"),
                        stacked = false,
                        selected = false,
                        headerChip = true,
                    ) {
                        ChartBody(
                            shot.block,
                            Modifier.fillMaxWidth().height(shot.box.second.trayDp()),
                            hero = false,
                            sparkline = false,
                            footprint = shot.footprint,
                        )
                    }
                } else {
                    Box(
                        Modifier.testTag("chart").width(shot.box.first.trayDp()).height(shot.box.second.trayDp()),
                    ) {
                        ChartBody(shot.block, Modifier.fillMaxSize(), hero = false, sparkline = false, footprint = shot.footprint)
                    }
                }
            }
        }
        val normal = load("normal_day.json")
        val early = load("early_signal.json")
        val empty = load("chart_forest_empty.json")
        val one = load("chart_forest_one.json")
        val rich = load("chart_lag_matrix.json").blocks.first()
        val matrixHeight = lagBodyHeight(
            layoutLagMap(
                rich.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
                616f,
                800f,
                LagVariant.MATRIX,
                fontSize = 12f,
                labelLine = 18f,
            ),
        ).toInt()
        val sizes = listOf(
            "phone" to (112 to 54),
            "portrait" to (112 to 71),
            "wide" to (280 to 90),
            "large" to (280 to 272),
            "matrix" to (616 to matrixHeight),
        )
        listOf(false, true).forEach { dark ->
            val theme = if (dark) "dark" else "light"
            sizes.forEach { (size, box) ->
                val footprint = when (size) {
                    "phone", "portrait" -> ColumnsFootprint.ONE_BY_ONE
                    "matrix" -> ColumnsFootprint.DETAIL
                    else -> ColumnsFootprint.WIDE
                }
                val base = baseFor(if (size == "matrix" || size == "large") "portrait" else "phone")
                val framed = size == "wide" || size == "large" || size == "matrix"
                val lagNormal = if (size == "large" || size == "matrix") rich else normal.blocks.first { it.type == "heatmap" }
                val lagEarly = if (size == "large" || size == "matrix") rich.copy(n = 9) else early.blocks.first { it.type == "heatmap" }
                grab("chart_forest_${size}_normal_$theme", box, dark, base, normal.blocks.first { it.type == "bars" }, false, false, footprint, framed) { request = it }
                grab("chart_forest_${size}_early_$theme", box, dark, base, early.blocks.first { it.type == "bars" }, false, false, footprint, framed) { request = it }
                grab("chart_forest_${size}_empty_$theme", box, dark, base, empty.blocks.first { it.type == "bars" }, false, false, footprint, framed) { request = it }
                grab("chart_lagmap_${size}_normal_$theme", box, dark, base, lagNormal, false, false, footprint, framed) { request = it }
                grab("chart_lagmap_${size}_early_$theme", box, dark, base, lagEarly, false, false, footprint, framed) { request = it }
                grab("chart_lagmap_${size}_empty_$theme", box, dark, base, empty.blocks.first { it.type == "heatmap" }, false, false, footprint, framed) { request = it }
            }
            grab("chart_forest_one_$theme", 160 to 80, dark, 16f, one.blocks.first(), false, false, ColumnsFootprint.ONE_BY_ONE) { request = it }
            grab("chart_lagmap_one_$theme", 130 to 71, dark, 16f, load("chart_lag_one.json").blocks.first(), false, false, ColumnsFootprint.ONE_BY_ONE) { request = it }
        }
    }

    private fun grab(
        name: String,
        box: Pair<Int, Int>,
        dark: Boolean,
        typeBase: Float,
        block: lab.oura.app.snapshot.ChartBlock,
        hero: Boolean,
        sparkline: Boolean,
        footprint: ColumnsFootprint = ColumnsFootprint.WIDE,
        framed: Boolean = false,
        assign: (Shot) -> Unit,
    ) {
        assign(Shot(box, dark, typeBase, block, hero, sparkline, footprint, framed))
        compose.waitForIdle()
        compose.onNodeWithTag("chart").captureRoboImage("src/test/snapshots/$name.png", options)
    }

    private fun baseFor(size: String): Float = OuraLabSizeClass.fromWidth(
        when (size) {
            "portrait" -> 704f
            "landscape" -> 933f
            else -> 400f
        },
    ).typeBase

    private fun load(name: String): Snapshot {
        return parseSnapshot(File("../../tests/fixtures/api/$name").readText())
    }
}

private data class Shot(
    val box: Pair<Int, Int>,
    val dark: Boolean,
    val typeBase: Float,
    val block: lab.oura.app.snapshot.ChartBlock,
    val hero: Boolean,
    val sparkline: Boolean,
    val footprint: ColumnsFootprint = ColumnsFootprint.WIDE,
    val framed: Boolean = false,
)
