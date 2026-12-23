package lab.oura.app

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.assertCountEquals
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipe
import androidx.compose.ui.test.swipeUp
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import java.io.File
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.rememberPaneSelection
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

private const val BAR_PX = 40

/**
 * Scrolled content must stop at the status bar. The window reports a 40 px status bar inset, and
 * the strip in the ground color has to cover exactly that height on every screen that scrolls.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class StatusBarInsetTest {
    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    private fun load(name: String): Snapshot = parseSnapshot(File("../../tests/fixtures/api/$name").readText())

    private fun reportStatusBar() {
        val activity: Activity = compose.activity
        val root = activity.findViewById<ViewGroup>(android.R.id.content).getChildAt(0)
        val insets = WindowInsetsCompat.Builder()
            .setInsets(WindowInsetsCompat.Type.statusBars(), Insets.of(0, BAR_PX, 0, 0))
            .setVisible(WindowInsetsCompat.Type.statusBars(), true)
            .build()
        compose.runOnUiThread { dispatch(root, insets) }
        compose.waitForIdle()
    }

    private fun dispatch(view: View, insets: WindowInsetsCompat) {
        ViewCompat.dispatchApplyWindowInsets(view, insets)
    }

    private fun assertStripCoversTheBar(count: Int = 1) {
        compose.onAllNodesWithTag("status-scrim").assertCountEquals(count)
        val strip = compose.onAllNodesWithTag("status-scrim")[0].fetchSemanticsNode().boundsInRoot
        assertEquals(0f, strip.top, 0.5f)
        assertEquals(BAR_PX.toFloat(), strip.bottom, 0.5f)
        assertTrue(strip.width > 300f)
    }

    private fun detail(snapshot: Snapshot, id: String, width: Int, pane: Boolean = false) {
        compose.setContent {
            OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
                Box(Modifier.fillMaxSize()) {
                    DetailScreen(
                        block = snapshot.blocks.first { it.id == id },
                        verdict = snapshot.verdict.line,
                        widthDp = width,
                        stale = false,
                        onBack = {},
                        backLabel = "Today",
                        pane = pane,
                    )
                }
            }
        }
        reportStatusBar()
    }

    @Test
    @Config(qualifiers = "w475dp-h640dp-mdpi")
    fun scrolledDetailOnCoverStopsAtTheBar() {
        detail(load("associations_long.json"), "forest", 475)
        assertStripCoversTheBar()
        compose.onNodeWithTag("detail").performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertStripCoversTheBar()
        compose.onRoot().captureRoboImage("src/test/snapshots/polish_statusbar_detail_cover_scrolled_light.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailOnPhoneKeepsTheTopMarginAtRest() {
        detail(load("associations_long.json"), "forest", 393)
        assertStripCoversTheBar()
        val back = compose.onNodeWithTag("detail-back").fetchSemanticsNode().boundsInRoot
        assertTrue("back link starts under the bar: ${back.top}", back.top >= BAR_PX)
    }

    @Test
    @Config(qualifiers = "w841dp-h520dp-mdpi")
    fun paneDetailHasNoStripOfItsOwn() {
        detail(load("associations_long.json"), "forest", 841, pane = true)
        compose.onAllNodesWithTag("status-scrim").assertCountEquals(0)
    }

    @Test
    @Config(qualifiers = "w841dp-h520dp-mdpi")
    fun unfoldedTrayStopsAtTheBar() {
        val snapshot = load("associations_long.json")
        compose.setContent {
            BriefScreenThemed(
                snapshot,
                841,
                dark = false,
                reducedMotion = true,
                selection = rememberPaneSelection("forest"),
            )
        }
        reportStatusBar()
        assertStripCoversTheBar()
        compose.onNodeWithTag("tile-1").performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertStripCoversTheBar()
        compose.onRoot().captureRoboImage("src/test/snapshots/polish_statusbar_unfolded_scrolled_light.png", options)
    }

    @Test
    @Config(qualifiers = "w915dp-h412dp-mdpi")
    fun landscapePhoneTrayStopsAtTheBar() {
        compose.setContent {
            BriefScreenThemed(load("normal_day.json"), 915, dark = false, reducedMotion = true)
        }
        reportStatusBar()
        assertStripCoversTheBar()
        compose.onNodeWithTag("tray").performTouchInput { swipe(Offset(200f, 380f), Offset(200f, 180f), durationMillis = 4000) }
        compose.waitForIdle()
        assertStripCoversTheBar()
        compose.onRoot().captureRoboImage("src/test/snapshots/polish_statusbar_landscape_scrolled_light.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun briefOnPhoneHasTheStrip() {
        compose.setContent { BriefScreenThemed(load("normal_day.json"), 393, dark = false, reducedMotion = true) }
        reportStatusBar()
        assertStripCoversTheBar()
    }
}
