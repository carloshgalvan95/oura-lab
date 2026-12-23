package lab.oura.app

import androidx.core.view.WindowInsetsControllerCompat
import androidx.test.core.app.ActivityScenario
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import lab.oura.app.ui.applySystemBars

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class SystemBarsTest {
    @Test
    fun lightGroundGetsDarkStatusAndNavigationIcons() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                val controller = WindowInsetsControllerCompat(activity.window, activity.window.decorView)
                assertTrue("status bar icons must be dark on the cream ground", controller.isAppearanceLightStatusBars)
                assertTrue("navigation bar icons must be dark on the cream ground", controller.isAppearanceLightNavigationBars)
            }
        }
    }

    @Test
    fun darkSurfaceGetsLightIcons() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                activity.applySystemBars(darkSurface = true)
                val controller = WindowInsetsControllerCompat(activity.window, activity.window.decorView)
                assertFalse(controller.isAppearanceLightStatusBars)
                assertFalse(controller.isAppearanceLightNavigationBars)
            }
        }
    }
}
