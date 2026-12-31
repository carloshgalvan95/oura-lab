package lab.oura.app.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.click
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.test.swipeUp
import androidx.compose.ui.unit.Dp
import lab.oura.app.live.LiveState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

class ChartGestureMathTest {
    @Test
    fun aSmallMoveIsNotYetAnIntent() {
        assertEquals(ScrubIntent.Pending, scrubIntent(4f, 5f, 8f))
        assertEquals(ScrubIntent.Pending, scrubIntent(-8f, 8f, 8f))
    }

    @Test
    fun aMostlyVerticalDragIsLeftToTheParentScroll() {
        assertEquals(ScrubIntent.Scroll, scrubIntent(3f, 20f, 8f))
        assertEquals(ScrubIntent.Scroll, scrubIntent(-10f, -11f, 8f))
    }

    @Test
    fun aMostlyHorizontalDragIsAScrub() {
        assertEquals(ScrubIntent.Scrub, scrubIntent(20f, 3f, 8f))
        assertEquals(ScrubIntent.Scrub, scrubIntent(-12f, 12f, 8f))
    }

    @Test
    fun theAxisMarginKeepsAtLeastTheBaseAndGrowsWithTheLabel() {
        assertEquals(Dp(24f), axisBottomMargin(Dp(24f), Dp(12f)))
        assertEquals(Dp(32f), axisBottomMargin(Dp(24f), Dp(24f)))
    }

    @Test
    fun theZoneBarKeepsAtLeastTheBaseAndGrowsWithTheText() {
        assertEquals(Dp(18f), zoneBarHeight(Dp(18f), Dp(14f)))
        assertEquals(Dp(24f), zoneBarHeight(Dp(18f), Dp(24f)))
    }

    @Test
    fun aFeedEntranceIsClaimedOncePerKey() {
        val ledger = EntranceLedger()
        assertTrue(ledger.claim("a"))
        assertFalse(ledger.claim("a"))
        assertTrue(ledger.claim("b"))
        assertTrue(EntranceLedger().claim("a"))
    }

    @Test
    fun theShellSaysOfflineBeforeAnyOtherNote() {
        val snapshot = ShellHarness.feed().first
        assertEquals(OfflineNotice, shellNotice(LiveState.Ready(snapshot, offline = true, notice = "Oura is disconnected.")))
        assertEquals("Oura is disconnected.", shellNotice(LiveState.Ready(snapshot, notice = "Oura is disconnected.")))
        assertNull(shellNotice(LiveState.Ready(snapshot)))
    }
}

/** A chart inside a scrolling parent: a vertical swipe scrolls it, a horizontal one reads nights. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class ChartScrubGestureTest {
    @get:Rule
    val compose = createComposeRule()

    private val reads = ArrayList<Int>()
    private var scrollAt: () -> Int = { 0 }

    private fun open() {
        reads.clear()
        compose.setContent {
            val scroll = rememberScrollState()
            scrollAt = { scroll.value }
            Column(Modifier.height(Dp(300f)).verticalScroll(scroll)) {
                Box(Modifier.fillMaxWidth().height(Dp(240f)).testTag("chart").scrub(8, Dp(0f), { reads += it }))
                Box(Modifier.fillMaxWidth().height(Dp(900f)))
            }
        }
        compose.waitForIdle()
    }

    @Test
    fun aVerticalSwipeScrollsTheParentAndReadsNoNight() {
        open()
        compose.onNodeWithTag("chart").performTouchInput { swipeUp() }
        compose.waitForIdle()
        assertTrue("the parent scrolled", scrollAt() > 0)
        assertTrue("no night was read: $reads", reads.isEmpty())
    }

    @Test
    fun aHorizontalDragReadsNightsAndKeepsTheParentStill() {
        open()
        compose.onNodeWithTag("chart").performTouchInput { swipeRight() }
        compose.waitForIdle()
        assertEquals(0, scrollAt())
        assertTrue("nights were read", reads.size >= 2)
        assertTrue("the drag moved forward in time", reads.last() > reads.first())
    }

    @Test
    fun aTapReadsTheNightUnderTheFingerOnce() {
        open()
        compose.onNodeWithTag("chart").performTouchInput { click(centerRight.copy(x = right - 1f)) }
        compose.waitForIdle()
        assertEquals(listOf(7), reads)
    }
}

/** Chips, pills and the strip say which one is chosen to a screen reader. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class SelectionSemanticsTest {
    @get:Rule
    val compose = createComposeRule()

    private fun open(at: Destination = Destination.Today, detail: DetailKind? = null) {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = at, startDetail = detail) }
        compose.waitForIdle()
    }

    @Test
    fun theHighlightFilterMarksTheChosenChip() {
        open(Destination.Highlights)
        compose.onNodeWithTag("filter-all").assertIsSelected()
        compose.onNodeWithTag("filter-balance").assertIsNotSelected()
        compose.onNodeWithTag("filter-balance").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("filter-balance").assertIsSelected()
        compose.onNodeWithTag("filter-row").performScrollToNode(hasTestTag("filter-all"))
        compose.onNodeWithTag("filter-all").assertIsNotSelected()
    }

    @Test
    fun theDetailRangeMarksTheChosenPill() {
        open(detail = DetailKind.Recovery)
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("range-week").assertIsSelected()
        compose.onNodeWithTag("range-month").assertIsNotSelected()
    }

    @Test
    fun theThemeSelectorMarksTheChosenTheme() {
        open(Destination.Account)
        compose.onNodeWithTag("theme-system").assertIsSelected()
        compose.onNodeWithTag("theme-dark").assertIsNotSelected()
    }

    @Test
    fun theStripAndTheCalendarMarkTheChosenDay() {
        open()
        compose.onNode(hasContentDescription("Fri Jun 28", substring = true)).assertIsSelected()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).assertIsNotSelected()
        compose.onNodeWithTag("nav-nights").performClick()
        compose.waitForIdle()
        compose.onNode(hasContentDescription("Fri Jun 28", substring = true)).assertIsSelected()
    }

    @Test
    fun theTodayCardsCarryTheZoneChipAndTheTrendPill() {
        open()
        compose.onNodeWithTag("zone-chip", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("brand-mark", useUnmergedTree = true).assertExists()
        compose.onNode(SemanticsMatcher.keyIsDefined(SemanticsActions.ScrollToIndex))
            .performScrollToNode(hasTestTag("more-metrics"))
        compose.onNodeWithTag("more-metrics").performClick()
        compose.waitForIdle()
        compose.onNode(SemanticsMatcher.keyIsDefined(SemanticsActions.ScrollToIndex))
            .performScrollToNode(hasContentDescription("Weight. Opens the detail."))
        compose.waitForIdle()
        compose.onNode(hasTestTag("trend-pill") or hasText("Trend needs more nights"), useUnmergedTree = true).assertExists()
    }
}

/** The notice that follows the user off Account: raised, polite for a screen reader, and dismissible. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class ShellNoticeTest {
    @get:Rule
    val compose = createComposeRule()

    @Composable
    private fun Host(onDismiss: () -> Unit) {
        OuraTheme(dark = false, sizeClass = lab.oura.design.OuraLabSizeClass.COMPACT, reducedMotion = true) {
            ShellNotice(OfflineNotice, warn = true, onDismiss = onDismiss)
        }
    }

    @Test
    fun theNoticeShowsItsTextAndDismisses() {
        var dismissed = 0
        compose.setContent { Host { dismissed += 1 } }
        compose.onNode(hasText(OfflineNotice)).assertExists()
        compose.onNodeWithTag("shell-notice-dismiss").performClick()
        assertEquals(1, dismissed)
    }
}
