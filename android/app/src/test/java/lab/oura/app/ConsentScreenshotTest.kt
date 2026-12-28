package lab.oura.app

import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import lab.oura.app.live.LiveState
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.LiveStatusScreen
import lab.oura.app.ui.OuraTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Goldens for the consent screen in both palettes. The text is the bundled consent copy. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class ConsentScreenshotTest {
    @get:Rule
    val compose = createComposeRule()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    private val actions = LiveActions({}, {}, {}, {}, {}, {}, {})

    private fun shot(dark: Boolean, name: String) {
        compose.setContent {
            OuraTheme(dark = dark, typeBase = 16f, reducedMotion = true) {
                LiveStatusScreen(LiveState.ConsentNeeded(), busy = false, actions = actions)
            }
        }
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/$name.png", options)
    }

    @Test
    fun consentLight() = shot(dark = false, name = "consent_phone_light")

    @Test
    fun consentDark() = shot(dark = true, name = "consent_phone_dark")
}
