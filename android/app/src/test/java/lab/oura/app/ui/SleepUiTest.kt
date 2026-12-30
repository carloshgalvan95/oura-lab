package lab.oura.app.ui

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.onChild
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import lab.oura.app.story.durationWords
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The sleep card of Today, the Sleep filter of Highlights, and the sleep detail with its hypnogram. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class SleepUiTest {
    @get:Rule
    val compose = createComposeRule()

    private val sleep = ShellHarness.feed().second.sleep!!

    private fun open(at: Destination = Destination.Today, detail: DetailKind? = null, file: String = "normal_day.json") {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = at, startDetail = detail, file = file) }
        compose.waitForIdle()
    }

    private fun sleepCard(words: String) =
        hasContentDescription(words, substring = true) and hasContentDescription("Opens the detail", substring = true)

    @Test
    fun theSleepCardStartsOnTheLatestNight() {
        open()
        val latest = sleep.latest!!
        compose.onNode(sleepCard("Sleep, Fri 28, ${durationWords(latest.totalMin!!)}")).assertExists()
    }

    @Test
    fun pickingADayInTheStripMovesTheSleepCardWithTheRecoveryCard() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.waitForIdle()
        val monday = sleep.nightOn(LocalDate.of(2024, 6, 24))!!
        compose.onNode(sleepCard("Sleep, Mon 24, ${durationWords(monday.totalMin!!)}")).assertExists()
        compose.onAllNodes(sleepCard("Sleep, Fri 28")).assertCountEquals(0)
        compose.onNode(sleepCard("Recovery, Mon 24")).assertExists()
    }

    @Test
    fun aDayWithoutANightSaysNoReading() {
        compose.setContent {
            OuraTheme(dark = false, sizeClass = lab.oura.design.OuraLabSizeClass.COMPACT, reducedMotion = true) {
                SleepMiniCard(sleep, LocalDate.of(2024, 5, 1), onOpen = {})
            }
        }
        compose.waitForIdle()
        compose.onNode(hasText("No reading")).assertExists()
        compose.onNode(hasContentDescription("no reading", substring = true)).assertExists()
    }

    @Test
    fun theFilterRowScrollsAndCarriesASleepChip() {
        open(Destination.Highlights)
        compose.onNodeWithTag("filter-row").assert(hasScrollAction())
        compose.onNode(hasText("Sleep")).assertExists()
    }

    private val feedList = SemanticsMatcher.keyIsDefined(SemanticsActions.ScrollToIndex)

    private fun scrollTo(matcher: SemanticsMatcher) {
        compose.onNode(feedList).performScrollToNode(matcher)
        compose.waitForIdle()
    }

    @Test
    fun theSleepFilterShowsTheSleepFindingAndHidesTheRest() {
        open(Destination.Highlights)
        compose.onNode(hasContentDescription("Associations", substring = true)).assertExists()
        compose.onNode(hasText("Sleep")).performClick()
        compose.waitForIdle()
        compose.onNode(hasContentDescription("Sleep. Opens the detail", substring = true)).assertExists()
        compose.onAllNodes(hasContentDescription("Associations", substring = true)).assertCountEquals(0)
    }

    @Test
    fun theHighlightsSleepCardNamesItsNights() {
        open(Destination.Highlights)
        scrollTo(hasContentDescription("Sleep. Opens the detail", substring = true))
        compose.onNode(hasText("SLEEP", substring = true) and hasText("N 28", substring = true)).assertExists()
        compose.onNode(hasText("Last 7 nights")).assertExists()
        compose.onNode(hasText("The 7 before")).assertExists()
    }

    @Test
    fun theSleepDetailDrawsTheHypnogramTheStageBarAndTheDurationTrend() {
        open(detail = DetailKind.Sleep)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 28", substring = true)
        compose.onNodeWithTag("hypnogram").assertExists()
        compose.onNodeWithTag("stage-bar").assertExists()
        compose.onNodeWithTag("stage-legend").assertExists()
        compose.onNode(hasContentDescription("Sleep duration", substring = true)).assertExists()
    }

    @Test
    fun scrubbingTheHypnogramReadsTheClockAndTheStage() {
        open(detail = DetailKind.Sleep)
        compose.onNodeWithTag("hypnogram").performTouchInput { down(Offset(width * 0.4f, height * 0.5f)); up() }
        compose.waitForIdle()
        val text = compose.onNodeWithTag("callout", useUnmergedTree = true).onChild().fetchSemanticsNode()
            .config[SemanticsProperties.Text].joinToString { it.text }
        assertTrue("callout was '$text'", Regex("""\d\d:\d\d .* (deep|light|REM|awake)""").containsMatchIn(text))
    }

    @Test
    fun threeMonthsIsClosedOnTwentyEightNights() {
        open(detail = DetailKind.Sleep)
        compose.onNodeWithTag("range-quarter").assertIsNotEnabled()
        compose.onNodeWithTag("range-week").assertIsEnabled()
    }

    @Test
    fun threeMonthsIsOpenOnNinetyNights() {
        open(detail = DetailKind.Sleep, file = "detail_long_90.json")
        compose.onNodeWithTag("range-quarter").assertIsEnabled()
    }

    @Test
    fun theContextCardNamesTheOuraReportedWindow() {
        open(detail = DetailKind.Sleep)
        compose.onNode(hasText("Oura-reported window", substring = true)).assertExists()
    }

    @Test
    fun theNightsScreenDrawsTheHypnogramOfTheChosenNight() {
        open(Destination.Nights)
        compose.onNodeWithTag("hypnogram").assertExists()
    }
}
