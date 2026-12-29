package lab.oura.app.ui

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Dp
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
class PullToRefreshTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun theSpinnerStaysInTheTitleRowAboveTheStrip() {
        compose.setContent { ShellHarness.Shell(Dp(393f)) }
        compose.onRoot().performTouchInput {
            down(Offset(centerX, 300f))
            moveBy(Offset(0f, 60f))
            moveBy(Offset(0f, 120f))
            moveBy(Offset(0f, 400f))
        }
        compose.waitForIdle()
        val spinner = compose.onNodeWithTag("refresh-indicator").getBoundsInRoot()
        val strip = compose.onNode(hasContentDescription("Tue Jun 25", substring = true)).getBoundsInRoot()
        assertTrue("the spinner reaches the strip: ${spinner.bottom} > ${strip.top}", spinner.bottom <= strip.top)
    }
}
