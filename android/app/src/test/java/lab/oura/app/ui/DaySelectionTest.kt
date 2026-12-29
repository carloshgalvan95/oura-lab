package lab.oura.app.ui

import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.Dp
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The fixture ends on Friday Jun 28, a push night. Monday Jun 24 is a hold night inside the 7 day strip. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class DaySelectionTest {
    @get:Rule
    val compose = createComposeRule()

    private fun open(startDetail: DetailKind? = null) {
        compose.setContent { ShellHarness.Shell(Dp(393f), startDetail = startDetail) }
        compose.waitForIdle()
    }

    private fun cardMatcher(words: String) =
        hasContentDescription(words, substring = true) and hasContentDescription("Opens the detail", substring = true)

    private fun recoveryCard(words: String) = compose.onNode(cardMatcher(words))

    @Test
    fun todayStartsOnTheLatestNight() {
        open()
        recoveryCard("Recovery, Fri 28").assertExists()
    }

    @Test
    fun pickingADayInTheStripMovesTheRecoveryCardToThatDay() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.waitForIdle()
        recoveryCard("Recovery, Mon 24").assertExists()
        compose.onAllNodes(cardMatcher("Recovery, Fri 28")).assertCountEquals(0)
        compose.onNode(hasText("RECOVERY", substring = true) and hasText("MON 24", substring = true)).assertExists()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).assertIsSelected()
    }

    @Test
    fun aNightPickedInNightsNeverMovesToday() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.onNodeWithTag("nav-nights").performClick()
        compose.waitForIdle()
        compose.onNode(hasContentDescription("Fri Jun 21", substring = true)).performClick()
        compose.waitForIdle()
        compose.onNode(hasText("FRI JUN 21", substring = true)).assertExists()
        compose.onNodeWithTag("nav-today").performClick()
        compose.waitForIdle()
        recoveryCard("Recovery, Mon 24").assertExists()
    }

    @Test
    fun aDayPickedInTodayNeverMovesNights() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.onNodeWithTag("nav-nights").performClick()
        compose.waitForIdle()
        compose.onNode(hasText("JUN 28", substring = true) and hasTestTag("nights-summary-kicker")).assertExists()
    }

    @Test
    fun recoveryDetailOpensOnTheSelectedDay() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.waitForIdle()
        recoveryCard("Recovery, Mon 24").performClick()
        compose.waitForIdle()
        compose.onNode(hasText("MON JUN 24", substring = true)).assertExists()
    }

    @Test
    fun theNightsStripNamesDaysWithTwoLettersAndGivesItsScale() {
        open()
        compose.onNodeWithTag("nav-nights").performClick()
        compose.waitForIdle()
        for (day in listOf("Th", "Fr", "Sa", "Su", "Mo", "Tu", "We")) {
            compose.onNode(hasText(day) and !hasTestTag("nights-summary-kicker")).assertExists()
        }
        compose.onNodeWithTag("balance-scale").assertExists()
    }

    @Test
    fun aPhoneFadesTheFeedIntoTheBarAndShowsNoHardCut() {
        open()
        compose.onNodeWithTag("bar-fade").assertExists()
    }
}
