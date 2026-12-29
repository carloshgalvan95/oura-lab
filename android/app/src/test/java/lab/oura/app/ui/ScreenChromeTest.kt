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
        assertEquals(OuraLabSpace.NavClearance + OuraLabSpace.S4xl, feedBottomPadding(inPane = false, navInset = OuraLabSpace.S4xl))
        assertEquals(OuraLabSpace.NavClearance, feedBottomPadding(inPane = false, navInset = OuraLabSpace.S0))
    }

    @Test
    fun aPaneKeepsAtLeastThirtyTwoDpAboveTheGestureBar() {
        assertTrue(feedBottomPadding(inPane = true, navInset = OuraLabSpace.S0) >= OuraLabSpace.S3xl)
        assertEquals(OuraLabSpace.S3xl + OuraLabSpace.S2xl, feedBottomPadding(inPane = true, navInset = OuraLabSpace.S2xl))
        assertTrue(ScreenBottomFloor >= OuraLabSpace.S3xl)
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
