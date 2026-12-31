package lab.oura.app.ui

import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.unit.Dp
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class AssociationsTest {
    @get:Rule
    val compose = createComposeRule()

    private val feedList = SemanticsMatcher.keyIsDefined(SemanticsProperties.VerticalScrollAxisRange)

    @Test
    fun eachRowReadsItsEstimateAndTheWithAndWithoutCounts() {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = Destination.Highlights) }
        compose.onNode(feedList).performScrollToNode(hasText("+0.90 \u00B7 n 6\u00B77"))
        compose.onNode(hasText("+0.90 \u00B7 n 6\u00B77")).assertIsDisplayed()
        compose.onNode(hasContentDescription("habit-c, association +0.90, n 6\u00B77, early signal")).assertExists()
    }

    @Test
    fun theFooterNamesTheIntervalLevelAndTheUnits() {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = Destination.Highlights, file = "detail_derived_early.json") }
        compose.onNode(feedList).performScrollToNode(hasText("90% interval bars", substring = true))
        compose.onNode(hasText("90% interval bars \u00B7 effect in index units")).assertIsDisplayed()
    }

    @Test
    fun aSnapshotWithoutALevelNeverInventsOne() {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = Destination.Highlights) }
        compose.onNode(feedList).performScrollToNode(hasText("Interval bars", substring = true))
        compose.onNode(hasText("Interval bars \u00B7 effect in index units")).assertIsDisplayed()
    }
}
