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
import androidx.compose.ui.test.onChild
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Dp
import java.time.LocalDate
import lab.oura.app.story.VitalFormat
import lab.oura.app.story.VitalMetric
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The vitals cards of Today, the Heart & recovery filter, the overnight curves on Nights, and the detail. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class VitalsUiTest {
    @get:Rule
    val compose = createComposeRule()

    private val vitals = ShellHarness.feed().second.vitals!!

    private fun open(
        at: Destination = Destination.Today,
        detail: DetailKind? = null,
        file: String = "normal_day.json",
        filter: HighlightFilter = HighlightFilter.All,
        vital: VitalMetric = VitalMetric.Hrv,
    ) {
        compose.setContent { ShellHarness.Shell(Dp(393f), startAt = at, startDetail = detail, file = file, startFilter = filter, startVital = vital) }
        compose.waitForIdle()
    }

    private fun card(words: String) =
        hasContentDescription(words, substring = true) and hasContentDescription("Opens the detail", substring = true)

    private val feedList = SemanticsMatcher.keyIsDefined(SemanticsProperties.VerticalScrollAxisRange)

    private fun scrollTo(matcher: SemanticsMatcher) {
        compose.onNode(feedList).performScrollToNode(matcher)
        compose.waitForIdle()
    }

    @Test
    fun todayCardsStartOnTheLatestNight() {
        open()
        val latest = vitals.latest!!
        compose.onNode(card("Night vitals, Fri 28, ${VitalFormat.value(VitalMetric.Hrv, latest.hrv!!)}")).assertExists()
        compose.onNode(card("Night HR ${VitalFormat.value(VitalMetric.NightHr, latest.lowestHr!!)}")).assertExists()
        compose.onNode(card("Temp ${VitalFormat.value(VitalMetric.Temperature, latest.temp!!)}")).assertExists()
    }

    @Test
    fun pickingADayInTheStripMovesTheVitalsCards() {
        open()
        compose.onNode(hasContentDescription("Mon Jun 24", substring = true)).performClick()
        compose.waitForIdle()
        val monday = vitals.nightOn(LocalDate.of(2024, 6, 24))!!
        compose.onNode(card("Night vitals, Mon 24, ${VitalFormat.value(VitalMetric.Hrv, monday.hrv!!)}")).assertExists()
        compose.onAllNodes(card("Night vitals, Fri 28")).assertCountEquals(0)
    }

    @Test
    fun aDayWithoutANightSaysNoReading() {
        compose.setContent {
            OuraTheme(dark = false, sizeClass = lab.oura.design.OuraLabSizeClass.COMPACT, reducedMotion = true) {
                VitalMiniCard(VitalMetric.Hrv, vitals, LocalDate.of(2024, 5, 1), onOpen = {})
            }
        }
        compose.waitForIdle()
        compose.onNode(hasText("No reading")).assertExists()
        compose.onNode(hasContentDescription("no reading", substring = true)).assertExists()
    }

    @Test
    fun openingAVitalsCardOpensTheDetailOnThatMetric() {
        open()
        scrollTo(card("Night vitals"))
        compose.onNode(card("Night vitals")).performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("detail-nightvitals").assertExists()
        compose.onNodeWithTag("vital-hrv").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("vital-nighthr").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("vital-nighthr").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, true))
        compose.onNodeWithTag("vital-hrv").assert(SemanticsMatcher.expectValue(SemanticsProperties.Selected, false))
    }

    @Test
    fun theFilterRowCarriesTheHeartChipAndItShowsOnlyTheVitalsFinding() {
        open(Destination.Highlights)
        compose.onNodeWithTag("filter-row").assertExists()
        compose.onNodeWithTag("filter-row").performScrollToNode(hasTestTag("filter-heart"))
        compose.onNodeWithTag("filter-heart").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("vitals-highlights").assertExists()
        compose.onAllNodes(hasContentDescription("Associations", substring = true)).assertCountEquals(0)
        compose.onAllNodes(hasContentDescription("Sleep. Opens the detail", substring = true)).assertCountEquals(0)
    }

    @Test
    fun theHeartFindingGivesBothTrendsWithTheirNForEveryCarriedMetric() {
        open(Destination.Highlights, filter = HighlightFilter.Heart)
        VitalMetric.entries.forEach { metric ->
            compose.onNodeWithTag("vital-trend-${metric.name.lowercase()}", useUnmergedTree = true).assertExists()
        }
        compose.onAllNodes(hasText("Last 7 nights:", substring = true), useUnmergedTree = true).assertCountEquals(4)
        compose.onAllNodes(hasText("n 7", substring = true), useUnmergedTree = true).assertCountEquals(4)
        compose.onAllNodes(hasText("An association, not a cause."), useUnmergedTree = true).assertCountEquals(0)
    }

    private fun hasTestTagOf(tag: String) = androidx.compose.ui.test.hasTestTag(tag)

    @Test
    fun aSnapshotWithFewNightsSaysEarlySignalOnTheHeartFinding() {
        open(Destination.Highlights, filter = HighlightFilter.Heart, file = "early_signal.json")
        compose.onNodeWithTag("vitals-highlights").assertExists()
        compose.onAllNodes(hasContentDescription("early signal"), useUnmergedTree = true).assertCountEquals(2)
        compose.onAllNodes(hasText("early signal \u00B7 n ", substring = true), useUnmergedTree = true).assertCountEquals(2)
        compose.onAllNodes(hasText("A personal range needs 14 nights."), useUnmergedTree = true).assertCountEquals(2)
    }

    @Test
    fun nightsDrawsBothOvernightCurvesUnderTheHypnogram() {
        open(Destination.Nights)
        compose.onNodeWithTag("hypnogram").assertExists()
        compose.onNodeWithTag("overnight-curves").assertExists()
        compose.onNode(hasContentDescription("Overnight HRV", substring = true)).assertExists()
        compose.onNode(hasContentDescription("Overnight heart rate", substring = true)).assertExists()
        compose.onAllNodes(hasTestTagOf("vital-chips")).assertCountEquals(0)
    }

    @Test
    fun aNightWithoutASeriesShowsTheFourChipsInstead() {
        open(Destination.Nights, file = "detail_sparse.json")
        compose.onNodeWithTag("vital-chips").assertExists()
        compose.onAllNodes(hasTestTagOf("overnight-curves")).assertCountEquals(0)
    }

    @Test
    fun theDetailOffersTheFourMetricsAndTheRangePills() {
        open(detail = DetailKind.NightVitals)
        VitalMetric.entries.forEach { compose.onNodeWithTag("vital-${it.name.lowercase()}").assertExists() }
        compose.onNodeWithTag("vital-pills").assertExists()
        compose.onNode(hasText("Temp")).assertExists()
        compose.onNodeWithTag("hero-kicker").assertTextContains("N ${vitals.values(VitalMetric.Hrv).count { it != null }}", substring = true)
        compose.onNodeWithTag("range-quarter").assertIsNotEnabled()
        compose.onNodeWithTag("range-week").assertIsEnabled()
    }

    @Test
    fun theKickerCountFollowsTheRange() {
        open(detail = DetailKind.NightVitals)
        compose.onNodeWithTag("range-week").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-kicker").assertTextContains("N 7", substring = true)
    }

    @Test
    fun threeMonthsIsOpenOnNinetyNights() {
        open(detail = DetailKind.NightVitals, file = "detail_long_90.json")
        compose.onNodeWithTag("range-quarter").assertIsEnabled()
    }

    @Test
    fun theMetricPillsSwitchTheTrendAndTheHeroUnit() {
        open(detail = DetailKind.NightVitals)
        compose.onNodeWithTag("hero-numeral").assertTextContains("ms", substring = true)
        compose.onNodeWithTag("vital-breathing").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-numeral").assertTextContains("br/min", substring = true)
        compose.onNode(hasContentDescription("Breathing chart", substring = true)).assertExists()
        compose.onNodeWithTag("vital-temperature").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("hero-numeral").assertTextContains("\u00B0C", substring = true)
    }

    @Test
    fun theNightHeartRateIsLabelledAsTheLowestDuringSleepWithItsNote() {
        open(detail = DetailKind.NightVitals, vital = VitalMetric.NightHr)
        compose.onNodeWithTag("lowest-hr-note").assertExists()
        compose.onNode(hasText("Lowest during sleep", substring = true)).assertExists()
        compose.onNode(hasText("Calculation may differ slightly from the Oura app.")).assertExists()
    }

    @Test
    fun theNoteIsOnlyOnTheNightHeartRate() {
        open(detail = DetailKind.NightVitals, vital = VitalMetric.Hrv)
        compose.onAllNodes(hasText("Calculation may differ", substring = true)).assertCountEquals(0)
    }

    @Test
    fun scrubbingTheTrendReadsTheNightAndItsValue() {
        open(detail = DetailKind.NightVitals)
        compose.onNode(hasContentDescription("HRV chart", substring = true)).performTouchInput { down(Offset(width * 0.5f, height * 0.5f)); up() }
        compose.waitForIdle()
        val text = compose.onNodeWithTag("callout", useUnmergedTree = true).onChild().fetchSemanticsNode()
            .config[SemanticsProperties.Text].joinToString { it.text }
        assertTrue("callout was '$text'", Regex("""[A-Z][a-z]{2} \d+ . \d+ ms""").containsMatchIn(text))
    }

    @Test
    fun theContextCardComparesTheWeekAndDrawsTheOvernightCurve() {
        open(detail = DetailKind.NightVitals)
        compose.onNode(hasText("What changed this week", substring = true, ignoreCase = true)).assertExists()
        scrollTo(hasText("Last 7 nights:", substring = true))
        compose.onNode(hasText("Last 7 nights:", substring = true)).assertExists()
        compose.onNodeWithTag("overnight-context").assertExists()
    }
}
