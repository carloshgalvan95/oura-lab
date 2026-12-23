package lab.oura.app

import androidx.compose.runtime.saveable.SaverScope
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.TextUnitType
import androidx.compose.ui.unit.sp
import androidx.compose.ui.test.junit4.v2.createComposeRule
import lab.oura.app.chart.ForestInput
import lab.oura.app.chart.defaultForestLabelWidth
import lab.oura.app.chart.featureLabel
import lab.oura.app.chart.fitForestLabels
import lab.oura.app.chart.forestLabelCap
import lab.oura.app.chart.forestOutcomeLabel
import lab.oura.app.chart.forestOutcomeOptions
import lab.oura.app.chart.forestRowExtra
import lab.oura.app.chart.layoutForest
import lab.oura.app.chart.showsOutcomePill
import lab.oura.app.snapshot.ForestTest
import lab.oura.app.ui.BriefGeometry
import lab.oura.app.ui.PaneSelection
import lab.oura.app.ui.fitVerdict
import lab.oura.app.ui.labelFor
import lab.oura.app.ui.paneBackLabel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PolishLogicTest {
    @get:Rule
    val compose = createComposeRule()

    private fun row(exposure: String, outcome: String, label: String = "", outcomeLabel: String = "") = ForestTest(
        exposure = exposure,
        outcome = outcome,
        exposureLabel = label,
        outcomeLabel = outcomeLabel,
        nWith = 9,
        nWithout = 12,
        n = 21,
        g = 0.3f,
        ciLow = 0f,
        ciHigh = 0.6f,
    )

    @Test
    fun featureKeysNeverShowAsSnakeCase() {
        val keys = listOf(
            "hrv", "rhr_min", "temp", "readiness", "lat_min", "night_h", "stress_high_min",
            "steps", "active_min", "sed_min", "recovery_high_min", "stress_bal", "nap_h", "bed_min",
            "some_future_metric", "x_y_z_9",
        )
        keys.forEach { key ->
            val label = featureLabel(key)
            assertFalse("$key -> $label", label.contains('_'))
            assertTrue("$key -> $label", label.first().isUpperCase() || label.first().isDigit())
        }
    }

    @Test
    fun featureLabelsUseOneTable() {
        assertEquals("Sleep latency", featureLabel("lat_min"))
        assertEquals("High stress minutes", featureLabel("stress_high_min"))
        assertEquals("Resting heart rate", featureLabel("rhr_min"))
        assertEquals("Some Future Metric", featureLabel("some_future_metric"))
        assertEquals("Late or long nap", featureLabel("Late or long nap"))
        assertEquals("habit-a", featureLabel("habit-a"))
        assertEquals("", featureLabel("  "))
        assertEquals("Series", labelFor("series"))
        assertEquals("Balance", labelFor("stress_balance"))
    }

    @Test
    fun outcomeHeadingUsesTheSnapshotLabelThenTheTable() {
        assertEquals("Sleep latency", forestOutcomeLabel(listOf(row("a", "lat_min")), "lat_min"))
        assertEquals(
            "Time to fall asleep",
            forestOutcomeLabel(listOf(row("a", "lat_min", outcomeLabel = "Time to fall asleep")), "lat_min"),
        )
        assertEquals("", forestOutcomeLabel(listOf(row("a", "")), ""))
    }

    @Test
    fun outcomePillOnlyExistsWithSomethingToChoose() {
        val none = forestOutcomeOptions(listOf("" to listOf(row("a", ""))))
        assertTrue(none.isEmpty())
        assertFalse(showsOutcomePill(none))

        val one = forestOutcomeOptions(listOf("lat_min" to listOf(row("a", "lat_min"))))
        assertEquals(listOf("lat_min" to "Sleep latency"), one)
        assertFalse(showsOutcomePill(one))

        val blankAndOne = forestOutcomeOptions(
            listOf("" to listOf(row("a", "")), "lat_min" to listOf(row("b", "lat_min"))),
        )
        assertFalse(showsOutcomePill(blankAndOne))

        val two = forestOutcomeOptions(
            listOf("lat_min" to listOf(row("a", "lat_min")), "hrv" to listOf(row("b", "hrv"))),
        )
        assertTrue(showsOutcomePill(two))
        assertEquals(listOf("Sleep latency", "HRV"), two.map { it.second })
    }

    @Test
    fun wrappedForestLabelsGrowTheRowAndKeepTheLabelInsideItsColumn() {
        val one = layoutForest(
            listOf(ForestInput("habit-a", 0.4f, 0.1f, 0.7f, 28, 12, 16)),
            28, false, 280f, 200f, 16f,
        )
        val wrapped = layoutForest(
            listOf(ForestInput("habit-a", 0.4f, 0.1f, 0.7f, 28, 12, 16, labelLines = 2)),
            28, false, 280f, 200f, 16f, labelWidth = 120f,
        )
        val single = one.rows.single().label
        val double = wrapped.rows.single().label
        assertEquals(16f, single.bottom - single.top, 0.01f)
        assertEquals(32f, double.bottom - double.top, 0.01f)
        assertEquals(120f, double.right, 0.01f)
        assertTrue(wrapped.plotLeft > one.plotLeft)
        assertTrue(wrapped.rows.single().y > one.rows.single().y)
    }

    @Test
    fun wrappedRowsStillRespectTheBodyHeight() {
        val rows = (0 until 6).map { ForestInput("habit-$it", 0.1f * (it + 1), -0.2f, 0.4f, 10, 5, 5, labelLines = 2) }
        val layout = layoutForest(rows, 28, false, 280f, 120f, 16f, labelWidth = 100f)
        assertTrue(layout.rows.size < rows.size)
        assertTrue(layout.rows.last().label.bottom <= 120f)
    }

    @Test
    fun rowsGainHeightOnlyWhenTheLabelNeedsMoreThanTheRow() {
        assertEquals(0f, forestRowExtra(1, 19f), 0.01f)
        assertEquals(14f, forestRowExtra(2, 19f), 0.01f)
    }

    @Test
    fun paneSelectionKeepsAHistoryBackCanNameAndSurvivesSaving() {
        val pane = PaneSelection("fatigue")
        assertNull(pane.backTarget)
        assertFalse(pane.back())
        pane.select("stress_balance")
        pane.select("bands")
        assertEquals("bands", pane.selectedId)
        assertEquals("stress_balance", pane.backTarget)
        pane.select("bands")
        assertEquals("stress_balance", pane.backTarget)

        val scope = SaverScope { true }
        val saved = with(PaneSelection.Saver) { scope.save(pane) }!!
        val restored = PaneSelection.Saver.restore(saved)!!
        assertEquals("bands", restored.selectedId)
        assertEquals("stress_balance", restored.backTarget)

        assertTrue(restored.back())
        assertEquals("stress_balance", restored.selectedId)
        assertEquals("fatigue", restored.backTarget)
        assertTrue(restored.back())
        assertNull(restored.backTarget)
        restored.select("forest")
        restored.reset("fatigue")
        assertEquals("fatigue", restored.selectedId)
        assertNull(restored.backTarget)
    }

    @Test
    fun backNamesThePreviousScreen() {
        assertEquals("Today", paneBackLabel("fatigue", "fatigue"))
        assertEquals("Balance", paneBackLabel("stress_balance", "fatigue"))
        assertEquals("Associations", paneBackLabel("forest", "fatigue"))
        assertEquals("Bands", paneBackLabel("bands", "fatigue"))
    }

    @Test
    fun paneStaysInsideTheWindow() {
        val drawn = BriefGeometry.landscapePane(933f, 704f)
        assertEquals(419, drawn.w)
        assertEquals(616, drawn.h)

        val fold = BriefGeometry.landscapePane(841f, 701f)
        assertTrue(fold.x + fold.w <= 841 - 24)
        assertEquals(327, fold.w)

        val short = BriefGeometry.landscapePane(915f, 412f)
        assertTrue(short.y + short.h <= 412 - 24 + 1)
        assertEquals(401, short.w)

        val tiny = BriefGeometry.landscapePane(600f, 300f)
        assertEquals(280, tiny.w)
        assertEquals(240, tiny.h)
    }

    @Test
    fun forestLabelColumnGrowsWithTheLongestLabelUpToItsCap() {
        var short: lab.oura.app.chart.ForestLabelFit? = null
        var long: lab.oura.app.chart.ForestLabelFit? = null
        var capped: lab.oura.app.chart.ForestLabelFit? = null
        val style = TextStyle(fontSize = TextUnit(12f, TextUnitType.Sp))
        compose.setContent {
            val measurer = rememberTextMeasurer()
            val min = defaultForestLabelWidth(320f)
            val cap = forestLabelCap(320f, min)
            short = fitForestLabels(measurer, listOf("Habit B", "Any nap"), style, 1f, min, cap)
            long = fitForestLabels(measurer, listOf("Habit B", "Steps above your median"), style, 1f, min, cap)
            capped = fitForestLabels(
                measurer,
                listOf("Habit A late in the day with an unusually long description"),
                style, 1f, min, cap,
            )
        }
        compose.waitForIdle()
        assertEquals(defaultForestLabelWidth(320f), short!!.width, 0.01f)
        assertEquals(listOf(1, 1), short.lines)
        assertTrue(long!!.width > short.width)
        assertEquals(listOf(1, 2), long.lines)
        assertEquals(forestLabelCap(320f, defaultForestLabelWidth(320f)), capped!!.width, 0.01f)
        assertEquals(listOf(2), capped.lines)
    }

    @Test
    fun verdictStepsDownBeforeItLosesWords() {
        var short: lab.oura.app.ui.VerdictFit? = null
        var long: lab.oura.app.ui.VerdictFit? = null
        var absurd: lab.oura.app.ui.VerdictFit? = null
        val styles = listOf(32f, 26f, 20f, 16f).map { TextStyle(fontSize = it.sp, lineHeight = (it * 1.3f).sp) }
        compose.setContent {
            val measurer = rememberTextMeasurer()
            short = fitVerdict(measurer, "Synthetic index moved with the band.", styles, 320, 88)
            long = fitVerdict(
                measurer,
                "Synthetic index moved with the band this week, and the weekly pattern held steady across most nights.",
                styles, 320, 88,
            )
            absurd = fitVerdict(measurer, "word ".repeat(200), styles, 320, 88)
        }
        compose.waitForIdle()
        assertEquals(styles[0], short!!.style)
        assertEquals(Int.MAX_VALUE, short.maxLines)
        assertTrue(long!!.style.fontSize < short.style.fontSize)
        assertEquals(Int.MAX_VALUE, long.maxLines)
        assertEquals(styles.last(), absurd!!.style)
        assertTrue(absurd.maxLines in 1..4)
    }
}
