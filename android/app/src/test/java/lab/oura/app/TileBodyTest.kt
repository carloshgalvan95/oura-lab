package lab.oura.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import java.io.File
import lab.oura.app.chart.ChartBody
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSizeClass
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * The golden is a picture of the rows. It stays green if a later change records
 * an overlap, so [ChartLayoutTest.oneByOneRowsStayApartAtEveryTile] is the gate.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class TileBodyTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    @Config(qualifiers = "w933dp-h933dp-mdpi")
    fun chartBodyMatchesTheTile() {
        var screen by mutableStateOf<Live?>(null)
        compose.setContent {
            val item = screen ?: return@setContent
            BriefScreenThemed(
                snapshot = load(item.fixture),
                widthDp = item.widthDp,
                dark = false,
                reducedMotion = true,
            )
        }
        lives().forEach { item ->
            screen = item
            compose.waitForIdle()
            val bounds = compose.onNodeWithTag("chart-2").getUnclippedBoundsInRoot()
            val body = columnTileBodies().first { it.name == item.name }
            assertEquals(item.name, body.width, bounds.right.value - bounds.left.value, 0.5f)
            assertEquals(item.name, body.height, bounds.bottom.value - bounds.top.value, 0.5f)
        }
    }

    @Test
    @Config(qualifiers = "w933dp-h1400dp-mdpi")
    fun headerChipIsNotRepeatedInTheChart() {
        var width by mutableStateOf(393)
        compose.setContent {
            BriefScreenThemed(
                snapshot = load("early_signal.json"),
                widthDp = width,
                dark = false,
                reducedMotion = true,
            )
        }
        listOf(393, 704).forEach { size ->
            width = size
            compose.waitForIdle()
            assertTrue(compose.onAllNodesWithTag("header-chip").fetchSemanticsNodes().isNotEmpty())
            assertEquals(0, compose.onAllNodesWithTag("chart-early-chip").fetchSemanticsNodes().size)
        }
    }

    @Test
    @Config(qualifiers = "w933dp-h933dp-mdpi")
    fun balanceBodyPictures() {
        var shot by mutableStateOf<Live?>(null)
        compose.setContent {
            val item = shot ?: return@setContent
            val block = load(item.fixture).blocks.first { it.type == "columns" }
            val body = columnTileBodies().first { it.name == item.name }
            val base = OuraLabSizeClass.fromWidth(item.widthDp.toFloat()).typeBase
            OuraTheme(dark = false, typeBase = base, reducedMotion = true) {
                Box(Modifier.width(body.width.trayDp()).height(body.height.trayDp())) {
                    ChartBody(
                        block,
                        Modifier.fillMaxSize().testTag("balance"),
                        hero = false,
                        sparkline = false,
                        footprint = ColumnsFootprint.ONE_BY_ONE,
                    )
                }
            }
        }
        val options = RoborazziOptions(
            compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
        )
        lives().filter { it.picture }.forEach { item ->
            shot = item
            compose.waitForIdle()
            compose.onNodeWithTag("balance").captureRoboImage(
                "src/test/snapshots/balance_body_${item.name}_light.png",
                options,
            )
        }
    }

    private fun lives(): List<Live> = listOf(
        Live("phone_early", 393, "early_signal.json", picture = true),
        Live("cover_normal", 475, "normal_day.json", picture = true),
        Live("cover_early", 475, "early_signal.json", picture = false),
        Live("portrait_normal", 704, "normal_day.json", picture = true),
        Live("portrait_early", 704, "early_signal.json", picture = false),
        Live("landscape_normal", 933, "normal_day.json", picture = true),
        Live("landscape_early", 933, "early_signal.json", picture = false),
    )

    private fun load(name: String) = parseSnapshot(File("../../tests/fixtures/api/$name").readText())
}

private data class Live(
    val name: String,
    val widthDp: Int,
    val fixture: String,
    val picture: Boolean,
)
