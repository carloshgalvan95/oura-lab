package lab.oura.app.ui

import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.unit.Dp
import lab.oura.app.story.VitalMetric
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The unfolded Fold8: a list pane and a detail pane around the crease, or one centered column. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w933dp-h704dp-mdpi")
class FoldPanesTest {
    @get:Rule
    val compose = createComposeRule()

    private val unfolded = Posture.Flat(Dp(466.5f), Dp(0f))

    private fun open(at: Destination) {
        compose.setContent { ShellHarness.Shell(Dp(933f), unfolded, startAt = at) }
        compose.waitForIdle()
    }

    @Test
    fun nightsShowsTheChosenNightInTheRightPane() {
        open(Destination.Nights)
        compose.onNodeWithTag("night-pane").assertExists()
        compose.onNode(hasText("JUN 28", substring = true) and hasTestTag("nights-summary-kicker")).assertExists()
        compose.onNode(hasContentDescription("Fri Jun 21", substring = true)).performClick()
        compose.waitForIdle()
        compose.onNode(hasText("FRI JUN 21", substring = true) and hasTestTag("nights-summary-kicker")).assertExists()
        compose.onAllNodes(hasTestTag("nights-summary-kicker")).assertCountEquals(1)
    }

    @Test
    fun nightsPaneSitsRightOfTheCalendar() {
        open(Destination.Nights)
        val list = compose.onNodeWithTag("nights").getBoundsInRoot()
        val pane = compose.onNodeWithTag("night-pane").getBoundsInRoot()
        assertTrue("the pane starts at ${pane.left}, the calendar ends at ${list.right}", pane.left >= list.right)
    }

    @Test
    fun accountIsOneCenteredColumnNoWiderThanTheMaximum() {
        open(Destination.Account)
        compose.onAllNodes(hasTestTag("list-detail")).assertCountEquals(0)
        val column = compose.onNodeWithTag("account").getBoundsInRoot()
        assertEquals(AccountColumnMax.value, (column.right - column.left).value, 0.5f)
        val rail = compose.onNodeWithTag("nav-rail").getBoundsInRoot()
        val freeLeft = column.left.value - rail.right.value
        val freeRight = 933f - column.right.value
        assertEquals("the column is off center", freeLeft, freeRight, 1f)
    }

    private val markedCards = hasContentDescription("Opens the detail", substring = true) and
        SemanticsMatcher.expectValue(SemanticsProperties.Selected, true)

    @Test
    fun theOpenDetailMarksItsCardInTheListPane() {
        open(Destination.Today)
        compose.onAllNodes(markedCards).assertCountEquals(1)
        compose.onAllNodes(markedCards)[0].assert(hasContentDescription("Recovery", substring = true))
        compose.onNode(hasContentDescription("Sleep, ", substring = true) and hasContentDescription("Opens the detail", substring = true)).performClick()
        compose.waitForIdle()
        compose.onAllNodes(markedCards).assertCountEquals(1)
        compose.onAllNodes(markedCards)[0].assert(hasContentDescription("Sleep", substring = true))
    }

    @Test
    fun theSleepDetailOpensInTheRightPaneWithItsCardMarkedOnTheLeft() {
        compose.setContent { ShellHarness.Shell(Dp(933f), unfolded, startDetail = DetailKind.Sleep) }
        compose.waitForIdle()
        compose.onNodeWithTag("detail-sleep").assertExists()
        compose.onNodeWithTag("hypnogram").assertExists()
        compose.onAllNodes(markedCards).assertCountEquals(1)
        compose.onAllNodes(markedCards)[0].assert(hasContentDescription("Sleep", substring = true))
    }

    @Test
    fun theDetailPaneDoesNotRepeatTheHeroNumeral() {
        open(Destination.Today)
        compose.onAllNodes(hasTestTag("hero-numeral")).assertCountEquals(0)
        compose.onNodeWithTag("hero-kicker").assertExists()
    }

    @Test
    fun theRailHasNoBarFade() {
        open(Destination.Today)
        compose.onAllNodes(hasTestTag("bar-fade")).assertCountEquals(0)
    }

    private fun scrollTodayTo(tag: String) {
        val list = SemanticsMatcher.keyIsDefined(SemanticsActions.ScrollToIndex) and hasAnyAncestor(hasTestTag("today"))
        compose.onNode(list).performScrollToNode(hasTestTag(tag))
        compose.waitForIdle()
    }

    @Test
    fun theVitalsDetailOpensInTheRightPaneAndMarksOnlyItsOwnCard() {
        compose.setContent {
            ShellHarness.Shell(Dp(933f), unfolded, startDetail = DetailKind.NightVitals, startVital = VitalMetric.NightHr)
        }
        compose.waitForIdle()
        compose.onNodeWithTag("detail-nightvitals").assertExists()
        val list = compose.onNodeWithTag("today").getBoundsInRoot()
        val pane = compose.onNodeWithTag("detail-nightvitals").getBoundsInRoot()
        assertTrue("the detail starts at ${pane.left}, the list ends at ${list.right}", pane.left >= list.right)
        val selected = SemanticsProperties.Selected
        scrollTodayTo("vital-card-nightvitals")
        compose.onNodeWithTag("vital-card-nightvitals").assert(SemanticsMatcher.expectValue(selected, true))
        compose.onNodeWithTag("sleep-card").assert(SemanticsMatcher.keyNotDefined(selected))
    }

    @Test
    fun theActivityDetailOpensInTheRightPaneAndMarksOnlyItsOwnCard() {
        compose.setContent { ShellHarness.Shell(Dp(933f), unfolded, startDetail = DetailKind.Activity) }
        compose.waitForIdle()
        compose.onNodeWithTag("detail-activity").assertExists()
        compose.onNodeWithTag("steps-chart").assertExists()
        val list = compose.onNodeWithTag("today").getBoundsInRoot()
        val pane = compose.onNodeWithTag("detail-activity").getBoundsInRoot()
        assertTrue("the detail starts at ${pane.left}, the list ends at ${list.right}", pane.left >= list.right)
        scrollTodayTo("activity-card")
        compose.onNodeWithTag("activity-card").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("stress-card").assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.Selected))
        compose.onAllNodes(hasTestTag("hero-numeral")).assertCountEquals(0)
    }

    @Test
    fun theStressDetailOpensInTheRightPaneAndPickingTheStepsCardSwitchesIt() {
        compose.setContent { ShellHarness.Shell(Dp(933f), unfolded, startDetail = DetailKind.Stress) }
        compose.waitForIdle()
        compose.onNodeWithTag("detail-stress").assertExists()
        scrollTodayTo("stress-card")
        compose.onNodeWithTag("stress-card").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("activity-card").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("detail-activity").assertExists()
        compose.onNodeWithTag("activity-card").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("stress-card").assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.Selected))
    }

    @Test
    fun pickingAnotherVitalsCardSwitchesTheMetricOfThePane() {
        compose.setContent {
            ShellHarness.Shell(Dp(933f), unfolded, startDetail = DetailKind.NightVitals, startVital = VitalMetric.NightHr)
        }
        compose.waitForIdle()
        compose.onNodeWithTag("vital-nighthr").performClick()
        compose.waitForIdle()
        scrollTodayTo("vital-card-nightvitals")
        compose.onNodeWithTag("vital-nighthr").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("vital-card-nightvitals").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("vital-hrv").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, false))
    }

    @Test
    fun nightsPaneDrawsTheOvernightCurvesBelowTheHypnogram() {
        open(Destination.Nights)
        compose.onNodeWithTag("overnight-curves").assertExists()
        val pane = compose.onNodeWithTag("night-pane").getBoundsInRoot()
        val curves = compose.onNodeWithTag("overnight-curves").getBoundsInRoot()
        assertTrue(curves.left >= pane.left && curves.right <= pane.right)
    }
}
