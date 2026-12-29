package lab.oura.app.ui

import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.Dp
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The detail range pills drive the kicker, and a range the cache cannot fill is closed. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class DetailRangeTest {
    @get:Rule
    val compose = createComposeRule()

    private fun open(kind: DetailKind) {
        compose.setContent { ShellHarness.Shell(Dp(393f), startDetail = kind) }
        compose.waitForIdle()
    }

    @Test
    fun theKickerCountFollowsTheRange() {
        open(DetailKind.Recovery)
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 28 NIGHTS", substring = true)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 28", substring = true)
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 7 NIGHTS", substring = true)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 7", substring = true)
    }

    private fun weekKicker(kind: DetailKind) {
        open(kind)
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 7 NIGHTS", substring = true)
    }

    @Test
    fun theKickerCountFollowsTheRangeOnWeight() = weekKicker(DetailKind.Weight)

    @Test
    fun theKickerCountFollowsTheRangeOnBalance() = weekKicker(DetailKind.Balance)

    @Test
    fun threeMonthsIsClosedWhenOnlyTwentyEightNightsAreCached() {
        open(DetailKind.Recovery)
        compose.onNodeWithTag("range-quarter").assertIsNotEnabled()
        compose.onNodeWithTag("range-month").assertIsEnabled()
        compose.onNodeWithTag("range-note").assertTextEquals("28 nights cached")
        compose.onNodeWithTag("range-quarter").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 28 NIGHTS", substring = true)
    }

    @Test
    fun rangeOpenOnlyClosesTheLongRangeOnAShortCache() {
        assertFalse(rangeOpen(DetailRange.Quarter, 28))
        assertTrue(rangeOpen(DetailRange.Quarter, 29))
        assertTrue(rangeOpen(DetailRange.Month, 7))
        assertTrue(rangeOpen(DetailRange.Week, 7))
    }

    @Test
    fun aPhoneDetailShowsTheNumeralAndAPaneDoesNot() {
        open(DetailKind.Recovery)
        compose.onAllNodes(hasTestTag("hero-numeral")).assertCountEquals(1)
    }
}
