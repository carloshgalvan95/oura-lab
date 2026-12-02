package lab.oura.app

import lab.oura.app.chart.CALIBRATION_NIGHTS
import lab.oura.app.chart.LabelBox
import lab.oura.app.chart.formatMark
import lab.oura.app.chart.keepLabels
import lab.oura.app.chart.layoutColumns
import lab.oura.app.chart.layoutLine
import lab.oura.app.chart.rollingMean
import lab.oura.app.chart.ticksFor
import lab.oura.app.chart.weekendIndices
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ChartLayoutTest {
    @Test
    fun tickCountsFollowTheWidthRule() {
        assertEquals(2, ticksFor(199f))
        assertEquals(3, ticksFor(200f))
        assertEquals(3, ticksFor(339f))
        assertEquals(5, ticksFor(340f))
        assertEquals(5, ticksFor(519f))
        assertEquals(7, ticksFor(520f))
    }

    @Test
    fun sevenNightMeanUsesOnlyPresentNights() {
        val values = listOf(1f, 2f, 3f, 4f, 5f, 6f, 7f, 8f)
        val mean = rollingMean(values)
        assertEquals(1f, mean[0]!!, 0.001f)
        assertEquals(4f, mean[6]!!, 0.001f)
        assertEquals(5f, mean[7]!!, 0.001f)
    }

    @Test
    fun aGapSplitsTheMeanPath() {
        val layout = layoutLine(
            values = listOf(1f, null, 3f, 4f),
            days = listOf("2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06"),
            n = 4,
            earlyFlag = false,
            width = 300f,
            height = 160f,
            sparkline = false,
        )
        assertEquals(2, layout.meanRuns.size)
        assertTrue(layout.curves.all { it.isNotEmpty() || layout.meanRuns[layout.curves.indexOf(it)].size < 2 })
        assertTrue(layout.early)
        assertTrue(layout.hollow)
    }

    @Test
    fun onePointHasNoCurveAndAnEmptySeriesDrawsNothing() {
        val one = layoutLine(listOf(0.2f), listOf("2024-06-03"), 1, false, 280f, 160f, false)
        assertTrue(one.curves.all { it.isEmpty() })
        assertEquals(1, one.raw.size)
        assertFalse(one.empty)
        val none = layoutLine(emptyList(), emptyList(), 0, false, 280f, 160f, false)
        assertTrue(none.empty)
        assertTrue(none.ticks.isEmpty())
        assertTrue(none.gridY.isEmpty())
        assertNull(none.endLabel)
    }

    @Test
    fun lowerPriorityLabelDropsOnOverlap() {
        val kept = keepLabels(
            listOf(
                LabelBox("today", 10f, 30f, 3),
                LabelBox("tick", 20f, 30f, 1),
            ),
        )
        assertEquals(setOf("today"), kept)
    }

    @Test
    fun weekendsAreSaturdayAndSunday() {
        val days = listOf("2024-06-01", "2024-06-02", "2024-06-03")
        assertEquals(listOf(0, 1), weekendIndices(days))
    }

    @Test
    fun columnsKeepSignWeekendAndASingleLastLabel() {
        val layout = layoutColumns(
            values = listOf(-0.4f, 0.8f, 0.2f),
            days = listOf("2024-06-01", "2024-06-02", "2024-06-03"),
            n = 28,
            earlyFlag = false,
            width = 240f,
            height = 120f,
        )
        assertFalse(layout.empty)
        assertFalse(layout.early)
        assertEquals(3, layout.columns.size)
        assertFalse(layout.columns[0].above)
        assertTrue(layout.columns[1].above)
        assertTrue(layout.columns[0].weekend)
        assertFalse(layout.columns[2].weekend)
        assertTrue(layout.columns[0].top + layout.columns[0].height > layout.zeroY)
        assertTrue(layout.columns[1].top < layout.zeroY)
        assertEquals(formatMark(0.2f), layout.lastLabel?.text)
        assertTrue(layout.gridY.size <= 3)
        assertEquals(CALIBRATION_NIGHTS, 14)
    }

    @Test
    fun sparklineDropsAxes() {
        val layout = layoutLine(
            values = List(14) { it.toFloat() },
            days = List(14) { "2024-06-03" },
            n = 28,
            earlyFlag = false,
            width = 112f,
            height = 40f,
            sparkline = true,
        )
        assertTrue(layout.ticks.isEmpty())
        assertTrue(layout.gridY.isEmpty())
        assertNull(layout.endLabel)
        assertFalse(layout.early)
    }
}
