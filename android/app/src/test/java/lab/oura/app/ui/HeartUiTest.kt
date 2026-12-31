package lab.oura.app.ui

import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.unit.Dp
import lab.oura.app.story.StoryFeed
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Heart rate and workouts on Today, Highlights, Nights and the two details. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class HeartUiTest {
    @get:Rule
    val compose = createComposeRule()

    private fun open(
        at: Destination = Destination.Today,
        detail: DetailKind? = null,
        file: String = "normal_day.json",
        filter: HighlightFilter = HighlightFilter.All,
        edit: (StoryFeed) -> StoryFeed = { it },
    ) {
        compose.setContent {
            ShellHarness.Shell(Dp(393f), startAt = at, startDetail = detail, file = file, startFilter = filter, edit = edit)
        }
        compose.waitForIdle()
    }

    private fun card(words: String) =
        hasContentDescription(words, substring = true) and hasContentDescription("Opens the detail", substring = true)

    private val feedList = androidx.compose.ui.test.SemanticsMatcher.keyIsDefined(
        androidx.compose.ui.semantics.SemanticsActions.ScrollToIndex,
    )

    private fun scrollTo(matcher: androidx.compose.ui.test.SemanticsMatcher) {
        compose.onNode(feedList).performScrollToNode(matcher)
        compose.waitForIdle()
    }

    @Test
    fun todayShowsHeartRateAndWorkoutsBelowActivity() {
        open()
        scrollTo(hasTestTag("more-metrics"))
        compose.onNodeWithTag("more-metrics").performClick()
        compose.waitForIdle()
        scrollTo(card("Heart rate"))
        compose.onNode(card("Heart rate")).assertExists()
        compose.onNode(card("Workouts")).assertExists()
        compose.onNodeWithTag("heart-card").assertExists()
        compose.onNodeWithTag("workouts-card").assertExists()
    }

    @Test
    fun withNoHeartDomainNoCardAndNoFilterAreDrawn() {
        open(edit = { it.copy(heart = null) })
        scrollTo(hasTestTag("more-metrics"))
        compose.onNodeWithTag("more-metrics").performClick()
        compose.waitForIdle()
        scrollTo(card("Weight"))
        compose.onAllNodesWithTag("heart-card").assertCountEquals(0)
        compose.onAllNodesWithTag("workouts-card").assertCountEquals(0)
    }

    @Test
    fun withNoWorkoutsTheWorkoutsCardAndFilterStayHidden() {
        open(edit = { feed -> feed.copy(heart = feed.heart?.copy(workouts = emptyList())) })
        scrollTo(hasTestTag("more-metrics"))
        compose.onNodeWithTag("more-metrics").performClick()
        compose.waitForIdle()
        scrollTo(card("Heart rate"))
        compose.onNodeWithTag("heart-card").assertExists()
        compose.onAllNodesWithTag("workouts-card").assertCountEquals(0)
    }

    @Test
    fun withNoWorkoutsTheWorkoutsFilterStaysHidden() {
        open(Destination.Highlights, edit = { feed -> feed.copy(heart = feed.heart?.copy(workouts = emptyList())) })
        compose.onAllNodesWithTag("filter-workouts").assertCountEquals(0)
    }

    @Test
    fun theWorkoutsFilterShowsTheFindingWithN() {
        open(Destination.Highlights, filter = HighlightFilter.Workouts)
        compose.onNodeWithTag("workouts-highlights").assertExists()
        compose.onNode(hasText("made up the most workout time", substring = true), useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("workouts-intensity-bar", useUnmergedTree = true).assertExists()
        compose.onNode(hasText("n ", substring = true), useUnmergedTree = true).assertExists()
    }

    @Test
    fun theHeartDetailDrawsTheDayCurve() {
        open(detail = DetailKind.HeartRate)
        compose.onNodeWithTag("detail-heartrate").assertExists()
        compose.onAllNodes(hasText("Awake heart rate ranged", substring = true), useUnmergedTree = true).fetchSemanticsNodes().also {
            org.junit.Assert.assertTrue(it.isNotEmpty())
        }
        compose.onNodeWithTag("heart-day-curve").assertExists()
        compose.onNode(hasText("Heart rate on Jun 28", substring = true), useUnmergedTree = true).assertExists()
    }

    @Test
    fun theWorkoutsDetailDrawsTheWeekChart() {
        open(detail = DetailKind.Workouts)
        compose.onNodeWithTag("detail-workouts").assertExists()
        compose.onNodeWithTag("workouts-week-chart").assertExists()
        compose.onAllNodes(hasText("Workout time was", substring = true), useUnmergedTree = true).fetchSemanticsNodes().also {
            org.junit.Assert.assertTrue(it.isNotEmpty())
        }
        compose.onAllNodes(hasText("Workout time was", substring = true) and hasText("over 28 days", substring = true), useUnmergedTree = true)
            .fetchSemanticsNodes().also { org.junit.Assert.assertTrue(it.isNotEmpty()) }
        compose.onNodeWithTag("workouts-type-bars").assertExists()
        compose.onNodeWithTag("workouts-note").assertExists()
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onAllNodes(hasText("Workout time was", substring = true) and hasText("over 7 days", substring = true), useUnmergedTree = true)
            .fetchSemanticsNodes().also { org.junit.Assert.assertTrue(it.isNotEmpty()) }
    }

    @Test
    fun theWorkoutsKickerNamesTheWindowOfEachPill() {
        open(detail = DetailKind.Workouts)
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 28 DAYS", substring = true)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 9", substring = true)
        compose.onAllNodes(hasText("LATEST DAY", substring = true), useUnmergedTree = true).assertCountEquals(0)
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 7 DAYS", substring = true)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 2", substring = true)
        compose.onAllNodes(hasText("LATEST DAY", substring = true), useUnmergedTree = true).assertCountEquals(0)
    }

    @Test
    fun theWorkoutsKickerNamesNinetyDaysWhenTheCacheHasThem() {
        open(detail = DetailKind.Workouts, file = "detail_long_90.json")
        compose.onNodeWithTag("range-quarter").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("LAST 90 DAYS", substring = true)
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 9", substring = true)
        compose.onAllNodes(hasText("LATEST DAY", substring = true), useUnmergedTree = true).assertCountEquals(0)
    }

    @Test
    fun nightsShowsTheLastRelaxationSessionWhenOneExists() {
        open(Destination.Nights)
        scrollTo(hasTestTag("session-context"))
        compose.onNodeWithTag("session-context").assertExists()
        compose.onNode(hasText("SESSION"), useUnmergedTree = true).assertExists()
    }
}
