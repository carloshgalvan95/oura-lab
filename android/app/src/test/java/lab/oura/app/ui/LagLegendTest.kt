package lab.oura.app.ui

import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.unit.Dp
import lab.oura.design.OuraLabPalettes
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class LagLegendTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun theLegendExplainsEveryEncodingOfTheMatrix() {
        assertEquals(
            "Circle: together \u00B7 Oval: opposite \u00B7 Size: strength \u00B7 Hatched: early signal \u00B7 Dash: too few nights",
            LagLegendWords,
        )
    }

    @Test
    fun anOppositeStoneIsClayInBothThemesAndATogetherStoneIsMoss() {
        assertEquals(OuraLabPalettes.Light.clay, lagStoneColor(-0.4f, OuraLabPalettes.Light))
        assertEquals(OuraLabPalettes.Dark.clay, lagStoneColor(-0.4f, OuraLabPalettes.Dark))
        assertEquals(OuraLabPalettes.Light.moss, lagStoneColor(0.4f, OuraLabPalettes.Light))
        assertEquals(OuraLabPalettes.Dark.moss, lagStoneColor(0f, OuraLabPalettes.Dark))
    }

    @Test
    fun theLagCardCarriesItsLegend() {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = Destination.Highlights) }
        val feedList = SemanticsMatcher.keyIsDefined(SemanticsProperties.VerticalScrollAxisRange)
        compose.onNode(feedList).performScrollToNode(hasTestTag("lag-legend"))
        compose.onNodeWithTag("lag-legend").assertContentDescriptionEquals(LagLegendWords)
    }
}
