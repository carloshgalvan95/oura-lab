package lab.oura.app.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import lab.oura.design.OuraLabSpace
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class ScreenChromeTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun aPhoneFeedClearsTheBarAndTheSystemNavigationInset() {
        assertEquals(OuraLabSpace.NavClearance + 48.dp, feedBottomPadding(inPane = false, navInset = 48.dp))
        assertEquals(OuraLabSpace.NavClearance, feedBottomPadding(inPane = false, navInset = 0.dp))
    }

    @Test
    fun aPaneKeepsAtLeastThirtyTwoDpAboveTheGestureBar() {
        assertTrue(feedBottomPadding(inPane = true, navInset = 0.dp) >= 32.dp)
        assertEquals(32.dp + 24.dp, feedBottomPadding(inPane = true, navInset = 24.dp))
        assertTrue(ScreenBottomFloor >= 32.dp)
    }

    @Test
    fun everyFeedAndEveryDetailMountsTheStatusBarScrim() {
        var screen by mutableStateOf<Pair<Destination, DetailKind?>>(Destination.Today to null)
        compose.setContent {
            key(screen) { ShellHarness.Shell(Dp(393f), startAt = screen.first, startDetail = screen.second) }
        }
        val screens = Destination.entries.map { it to null } + DetailKind.entries.map { Destination.Today to it }
        screens.forEach { target ->
            screen = target
            compose.waitForIdle()
            val mounted = compose.onAllNodes(hasTestTag("status-scrim")).fetchSemanticsNodes()
            assertTrue("no status bar scrim on $target", mounted.isNotEmpty())
        }
    }
}
