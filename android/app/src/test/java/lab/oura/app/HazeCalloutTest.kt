package lab.oura.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.text.TextStyle
import dev.chrisbanes.haze.hazeSource
import dev.chrisbanes.haze.rememberHazeState
import lab.oura.app.ui.GlassCallout
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabLightColors
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class HazeCalloutTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    @Config(qualifiers = "w393dp-h200dp-mdpi")
    fun calloutComposesUnderRobolectric() {
        compose.setContent {
            val haze = rememberHazeState()
            Box(Modifier.size(200.trayDp()).hazeSource(haze)) {
                GlassCallout(
                    text = "24 Nov · +0.32",
                    hazeState = haze,
                    fill = OuraLabLightColors.GlassDense,
                    border = OuraLabLightColors.GlassBorder,
                    ink = OuraLabLightColors.Ink,
                    style = TextStyle.Default,
                )
            }
        }
        compose.onNodeWithText("24 Nov · +0.32").assertExists()
    }
}
