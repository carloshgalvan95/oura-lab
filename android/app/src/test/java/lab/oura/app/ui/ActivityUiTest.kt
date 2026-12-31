package lab.oura.app.ui

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onChild
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import lab.oura.app.story.ActivityDay
import lab.oura.app.story.ActivityFormat
import lab.oura.app.story.ResilienceLevel
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.durationWords
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * The activity and stress cards of Today, the Activity and Stress filters of Highlights, the context
 * strip of Nights, and the two details. Every sub-block is optional, so each test also shows what is
 * left out when the block is not in the snapshot.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class ActivityUiTest {
    @get:Rule
    val compose = createComposeRule()

    private val activity = ShellHarness.feed().second.activity!!

    private fun open(
        at: Destination = Destination.Today,
        detail: DetailKind? = null,
        file: String = "normal_day.json",
        filter: HighlightFilter = HighlightFilter.All,
        edit: (StoryFeed) -> StoryFeed = { it },
    ) {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = at, startDetail = detail, file = file, startFilter = filter, edit = edit) }
        compose.waitForIdle()
    }

    private fun card(words: String) =
        hasContentDescription(words, substring = true) and hasContentDescription("Opens the detail", substring = true)

    private val feedList = SemanticsMatcher.keyIsDefined(SemanticsProperties.VerticalScrollAxisRange)

    private fun scrollTo(matcher: SemanticsMatcher) {
        compose.onNode(feedList).performScrollToNode(matcher)
        compose.waitForIdle()
    }

    private fun withoutStress(feed: StoryFeed): StoryFeed = feed.copy(
        activity = feed.activity?.let { story ->
            story.copy(days = story.days.map { it.copy(stressMin = null, recoveryMin = null, stress = null) })
        },
    )

    private fun editLatest(feed: StoryFeed, edit: (ActivityDay) -> ActivityDay): StoryFeed =
        feed.copy(
            activity = feed.activity?.let { story ->
                val last = story.days.last()
                story.copy(days = story.days.map { if (it.date == last.date) edit(it) else it })
            },
        )

    private fun withLevelOnTheLatestStressDay(feed: StoryFeed): StoryFeed = feed.copy(
        activity = feed.activity?.let { story ->
            story.copy(days = story.days.map { if (it.date == LocalDate.of(2024, 6, 27)) it.copy(resilience = ResilienceLevel.Solid) else it })
        },
    )

    private fun withoutLabelOnTheLatestStressDay(feed: StoryFeed): StoryFeed = feed.copy(
        activity = feed.activity?.let { story ->
            story.copy(days = story.days.map { if (it.date == LocalDate.of(2024, 6, 27)) it.copy(stress = null) else it })
        },
    )

    private fun withoutCaloriesOnTheLatestDay(feed: StoryFeed): StoryFeed =
        editLatest(feed) { it.copy(activeKcal = null, totalKcal = null) }

    private fun withoutRest(feed: StoryFeed): StoryFeed = feed.copy(activity = feed.activity?.copy(rest = emptyList()))

    private fun calloutText(): String =
        compose.onAllNodesWithTag("callout", useUnmergedTree = true)[0].onChild().fetchSemanticsNode()
            .config[SemanticsProperties.Text].joinToString { it.text }

    @Test
    fun todayReadsStepsSoFarOnTheDayInProgressAndTheLatestStressSummary() {
        open()
        scrollTo(card("Activity, Fri 28, 2,300 steps so far"))
        compose.onNode(card("Activity, Fri 28, 2,300 steps so far")).assertExists()
        compose.onNode(card("Stress, Thu 27, stress 2h 30m, Oura says Normal")).assertExists()
        compose.onNode(hasText("steps so far"), useUnmergedTree = true).assertExists()
        compose.onNode(hasText("Oura: Normal"), useUnmergedTree = true).assertExists()
        compose.onNode(hasText("Jun 27", substring = true), useUnmergedTree = true).assertExists()
    }

    @Test
    fun pickingAFinishedDayMovesBothCards() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.waitForIdle()
        val monday = activity.dayOn(LocalDate.of(2024, 6, 24))!!
        scrollTo(card("Activity, Mon 24"))
        compose.onNode(card("Activity, Mon 24, ${ActivityFormat.stepsWithUnit(monday.steps!!)}")).assertExists()
        compose.onNode(card("Stress, Mon 24, stress ${durationWords(monday.stressMin!!)}, Oura says Stressful")).assertExists()
        compose.onAllNodes(card("Activity, Fri 28")).assertCountEquals(0)
    }

    @Test
    fun aFinishedDayWithoutASummarySaysNoReadingOnTheStressCard() {
        open()
        compose.onNode(hasContentDescription("Wed Jun 26", substring = true)).performClick()
        compose.waitForIdle()
        scrollTo(card("Stress, Wed 26"))
        compose.onNode(card("Stress, Wed 26, no reading")).assertExists()
        compose.onNode(hasText("no summary on Wed 26"), useUnmergedTree = true).assertExists()
        compose.onNode(card("Activity, Wed 26, ${ActivityFormat.stepsWithUnit(activity.dayOn(LocalDate.of(2024, 6, 26))!!.steps!!)}")).assertExists()
    }

    @Test
    fun anActivityOnlySnapshotKeepsTheStepsCardAndLeavesTheStressCardOut() {
        open(file = "detail_sparse.json")
        scrollTo(hasTestTag("activity-card"))
        compose.onNodeWithTag("activity-card").assertExists()
        compose.onAllNodes(hasTestTag("stress-card")).assertCountEquals(0)
    }

    @Test
    fun withNoStressSummaryTheStressCardIsHidden() {
        open(edit = ::withoutStress)
        scrollTo(hasTestTag("activity-card"))
        compose.onAllNodes(hasTestTag("stress-card")).assertCountEquals(0)
    }

    @Test
    fun withNoStressSummaryTheStressFilterIsHiddenAndTheActivityFilterStays() {
        open(Destination.Highlights, file = "detail_sparse.json")
        compose.onNodeWithTag("filter-row").performScrollToNode(hasTestTag("filter-activity"))
        compose.onNodeWithTag("filter-activity").assertExists()
        compose.onAllNodes(hasTestTag("filter-stress")).assertCountEquals(0)
    }

    @Test
    fun withNoActivityDomainNoCardAndNoFilterAreDrawn() {
        open(edit = { it.copy(activity = null) })
        scrollTo(hasTestTag("more-metrics"))
        compose.onNodeWithTag("more-metrics").performClick()
        compose.waitForIdle()
        scrollTo(card("Weight"))
        compose.onAllNodes(hasTestTag("activity-card")).assertCountEquals(0)
        compose.onAllNodes(hasTestTag("stress-card")).assertCountEquals(0)
    }

    @Test
    fun withNoActivityDomainTheFiltersAreHidden() {
        open(Destination.Highlights, edit = { it.copy(activity = null) })
        compose.onNodeWithTag("filter-row").performScrollToNode(hasTestTag("filter-heart"))
        compose.onNodeWithTag("filter-heart").assertExists()
        compose.onAllNodes(hasTestTag("filter-activity")).assertCountEquals(0)
        compose.onAllNodes(hasTestTag("filter-stress")).assertCountEquals(0)
    }

    @Test
    fun theActivityFilterShowsOnlyTheActivityFindingWithItsWeekdayPatternAndN() {
        open(Destination.Highlights)
        compose.onNodeWithTag("filter-row").performScrollToNode(hasTestTag("filter-activity"))
        compose.onNodeWithTag("filter-activity").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("activity-highlights").assertExists()
        compose.onAllNodes(hasTestTag("stress-highlights")).assertCountEquals(0)
        compose.onAllNodes(hasContentDescription("Associations", substring = true)).assertCountEquals(0)
        compose.onNode(hasText("ACTIVITY", substring = true) and hasText("N 28", substring = true)).assertExists()
        compose.onNode(hasContentDescription("Mean steps by weekday over the last 27 days", substring = true)).assertExists()
        compose.onNode(hasText("Last 7 days averaged", substring = true)).assertExists()
        assertTrue(compose.onAllNodes(hasText("n 7", substring = true), useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty())
    }

    @Test
    fun theStressFilterShowsOurasSummaryCountsAndTheDailyNote() {
        open(Destination.Highlights, filter = HighlightFilter.Stress)
        compose.onNodeWithTag("stress-highlights").assertExists()
        compose.onAllNodes(hasTestTag("activity-highlights")).assertCountEquals(0)
        compose.onNodeWithTag("stress-label-bar", useUnmergedTree = true).assertExists()
        compose.onNode(hasText("DAY SUMMARY", substring = true), useUnmergedTree = true).assertExists()
        compose.onNode(hasText("Restored", substring = true), useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("stress-note", useUnmergedTree = true).assertTextContains(StressNote)
        compose.onNode(hasContentDescription("Mean stress minutes by weekday", substring = true)).assertExists()
    }

    @Test
    fun theAllFilterListsBothFindingsAfterTheVitals() {
        open(Destination.Highlights)
        scrollTo(hasTestTag("stress-highlights"))
        compose.onNodeWithTag("activity-highlights").assertExists()
        compose.onNodeWithTag("stress-highlights").assertExists()
    }

    @Test
    fun restModeIsNamedInTheLegendWhenTheSnapshotCarriesPeriods() {
        open(Destination.Highlights, filter = HighlightFilter.Activity)
        compose.onNode(hasText("Shaded: rest mode", substring = true), useUnmergedTree = true).assertExists()
    }

    @Test
    fun withZeroRestModePeriodsTheChartsDrawWithoutAShadeOrAWord() {
        open(Destination.Highlights, filter = HighlightFilter.Activity, edit = ::withoutRest)
        compose.onAllNodes(hasText("rest mode", substring = true), useUnmergedTree = true).assertCountEquals(0)
        compose.onNodeWithTag("steps-chart", useUnmergedTree = true).assertExists()
    }

    @Test
    fun nightsShowsTheDayBeforeAsContextOnly() {
        open(Destination.Nights)
        scrollTo(hasTestTag("activity-context"))
        compose.onNode(hasText("context only", substring = true), useUnmergedTree = true).assertExists()
        compose.onNode(hasText("Day before", substring = true), useUnmergedTree = true).assertExists()
        listOf("8,682", "2h 30m", "Normal").forEach { text ->
            val found = compose.onAllNodes(hasText(text), useUnmergedTree = true).fetchSemanticsNodes()
            assertTrue("$text is on the strip", found.isNotEmpty())
        }
    }

    @Test
    fun nightsLeavesTheStripOutWithoutAnActivityDomain() {
        open(Destination.Nights, edit = { it.copy(activity = null) })
        scrollTo(hasContentDescription("Summary of", substring = true))
        compose.onAllNodes(hasTestTag("activity-context")).assertCountEquals(0)
    }

    @Test
    fun theActivityDetailDrawsStepsIntensityTheFactsAndTheDayCurve() {
        open(detail = DetailKind.Activity)
        compose.onNodeWithTag("detail-activity").assertExists()
        compose.onNodeWithTag("hero-kicker").assertTextContains("IN PROGRESS", substring = true)
        compose.onNodeWithTag("hero-numeral").assertTextContains("2,300")
        compose.onNodeWithTag("steps-chart").assertExists()
        compose.onNodeWithTag("intensity-chart").assertExists()
        compose.onNodeWithTag("day-curve").assertExists()
        compose.onNodeWithTag("walking-note").assertTextContains(WalkingEquivalentNote)
        compose.onNode(hasText("Active calories", substring = true)).assertExists()
        compose.onNode(hasText("Time not worn", substring = true)).assertExists()
        compose.onNode(hasText("Energy-equivalent distance", substring = true) and hasText("Active calories", substring = true)).assertExists()
    }

    @Test
    fun theActivityDetailWithOnlyStepsLeavesOutTheCurveButKeepsTheCharts() {
        open(detail = DetailKind.Activity, file = "detail_sparse.json")
        compose.onNodeWithTag("steps-chart").assertExists()
        compose.onAllNodes(hasTestTag("day-curve")).assertCountEquals(0)
    }

    @Test
    fun scrubbingTheStepsChartReadsOneDayInTheCallout() {
        open(detail = DetailKind.Activity)
        compose.onNodeWithTag("steps-chart").performTouchInput { down(Offset(width * 0.5f, height * 0.5f)); up() }
        compose.waitForIdle()
        val text = calloutText()
        assertTrue("callout was '$text'", Regex("""Jun \d+ . [\d,]+ steps""").containsMatchIn(text))
    }

    @Test
    fun scrubbingTheDayCurveReadsTheClockAndTheClass() {
        open(detail = DetailKind.Activity)
        compose.onNodeWithTag("day-curve").performScrollTo().performTouchInput { down(Offset(width * 0.3f, height * 0.5f)); up() }
        compose.waitForIdle()
        val text = calloutText()
        assertTrue("callout was '$text'", Regex("""\d\d:\d\d . (not worn|resting|inactive|low|medium|high)""").containsMatchIn(text))
    }

    @Test
    fun threeMonthsIsClosedOnTwentyEightDays() {
        open(detail = DetailKind.Activity)
        compose.onNodeWithTag("range-quarter").assertIsNotEnabled()
        compose.onAllNodesWithTag("range-note").assertCountEquals(0)
    }

    @Test
    fun threeMonthsIsOpenOnNinetyDays() {
        open(detail = DetailKind.Activity, file = "detail_long_90.json")
        compose.onNodeWithTag("range-quarter").assertIsEnabled()
    }

    @Test
    fun theStressDetailCarriesTheDailySummaryNoteAndTheOuraWords() {
        open(detail = DetailKind.Stress)
        compose.onNodeWithTag("detail-stress").assertExists()
        compose.onNodeWithTag("stress-chart").assertExists()
        compose.onAllNodes(hasTestTag("stress-note"), useUnmergedTree = true).assertCountEquals(1)
        compose.onNodeWithTag("stress-note", useUnmergedTree = true).assertTextContains(StressNote)
        compose.onNodeWithTag("hero-numeral").assertTextContains("2h 30m")
        compose.onNode(hasText("Oura day summary", substring = true)).assertExists()
        compose.onAllNodes(hasTestTag("day-curve")).assertCountEquals(0)
    }

    @Test
    fun theStressDetailHasNoResilienceRowWhenTheDayHasNoLevel() {
        open(detail = DetailKind.Stress)
        compose.onNode(hasText("Oura day summary", substring = true)).assertExists()
        compose.onAllNodes(hasText("Oura resilience level", substring = true)).assertCountEquals(0)
        compose.onAllNodes(hasText("no level", substring = true)).assertCountEquals(0)
    }

    @Test
    fun theStressDetailShowsTheResilienceRowWhenTheDayHasALevel() {
        open(detail = DetailKind.Stress, edit = ::withLevelOnTheLatestStressDay)
        compose.onNode(hasText("Oura resilience level", substring = true)).assertExists()
        compose.onNode(hasText("Solid", substring = true)).assertExists()
    }

    @Test
    fun theStressDetailHasNoDaySummaryRowWhenTheDayHasNoLabel() {
        open(detail = DetailKind.Stress, edit = ::withoutLabelOnTheLatestStressDay)
        compose.onNode(hasText("Stress minutes 2h", substring = true)).assertExists()
        compose.onAllNodes(hasText("Oura day summary", substring = true)).assertCountEquals(0)
        compose.onAllNodes(hasText("no label", substring = true)).assertCountEquals(0)
    }

    @Test
    fun anOptionalActivityRowIsLeftOutWhenTheDayHasNoValue() {
        open(detail = DetailKind.Activity, edit = ::withoutCaloriesOnTheLatestDay)
        compose.onAllNodes(hasText("Active calories", substring = true)).assertCountEquals(0)
        compose.onAllNodes(hasText("Total calories", substring = true)).assertCountEquals(0)
        compose.onNode(hasText("Sedentary time", substring = true)).assertExists()
        compose.onAllNodes(hasText("no reading", substring = true), useUnmergedTree = true).assertCountEquals(0)
    }

    @Test
    fun scrubbingTheStressChartReadsStressAndRecoveryMinutes() {
        open(detail = DetailKind.Stress)
        compose.onNodeWithTag("stress-chart").performTouchInput { down(Offset(width * 0.5f, height * 0.5f)); up() }
        compose.waitForIdle()
        val text = calloutText()
        assertTrue("callout was '$text'", Regex("""Jun \d+ . (stress \d+h \d\dm|stress \d+m|no reading)""").containsMatchIn(text))
    }

    @Test
    fun theStressDetailOfASnapshotWithoutStressSaysNoReadingYet() {
        open(detail = DetailKind.Stress, file = "detail_sparse.json")
        compose.onNode(hasText("No reading yet")).assertExists()
        compose.onAllNodes(hasTestTag("stress-chart")).assertCountEquals(0)
    }
}
