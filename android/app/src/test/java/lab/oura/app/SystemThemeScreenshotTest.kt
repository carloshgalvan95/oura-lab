package lab.oura.app

import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.core.view.WindowInsetsControllerCompat
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * The real activity under a night configuration: the app has no toggle, so these goldens prove
 * the system setting reaches the theme, the window, and the bar icons.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class SystemThemeScreenshotTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-night-mdpi")
    fun phoneHomeAndDetailFollowNightMode() {
        compose.waitForIdle()
        val bars = WindowInsetsControllerCompat(compose.activity.window, compose.activity.window.decorView)
        assertFalse("status bar icons must be light on the dark ground", bars.isAppearanceLightStatusBars)
        assertFalse("navigation bar icons must be light on the dark ground", bars.isAppearanceLightNavigationBars)
        compose.onRoot().captureRoboImage("src/test/snapshots/system_dark_home_phone.png", options)

        compose.onNodeWithTag("tile-1").performClick()
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/system_dark_detail_phone.png", options)
    }

    @Test
    @Config(qualifiers = "w841dp-h701dp-night-mdpi")
    fun unfoldedHomeFollowsNightMode() {
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/system_dark_home_unfolded.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-notnight-mdpi")
    fun dayKeepsDarkIconsOnTheLightGround() {
        compose.waitForIdle()
        val bars = WindowInsetsControllerCompat(compose.activity.window, compose.activity.window.decorView)
        assertTrue(bars.isAppearanceLightStatusBars)
        assertTrue(bars.isAppearanceLightNavigationBars)
    }
}
