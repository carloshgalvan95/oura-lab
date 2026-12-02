package lab.oura.app

import java.io.File
import lab.oura.app.chart.CALIBRATION_NIGHTS
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.ColumnsLayout
import lab.oura.app.chart.LabelBox
import lab.oura.app.chart.MarkRect
import lab.oura.app.chart.formatMark
import lab.oura.app.chart.keepLabels
import lab.oura.app.chart.layoutColumns
import lab.oura.app.chart.layoutLine
import lab.oura.app.chart.rollingMean
import lab.oura.app.chart.ticksFor
import lab.oura.app.chart.weekendIndices
import lab.oura.app.snapshot.parseSnapshot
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
    fun columnValueLabelStaysOutsideTheBarsAndTheAxis() {
        val sizes = listOf(
            "phone" to (140f to 110f),
            "cover" to (170f to 140f),
            "portrait" to (152f to 110f),
            "landscape" to (201f to 140f),
        )
        val fixtures = listOf("normal_day.json", "early_signal.json").map { name ->
            val snapshot = parseSnapshot(File("../../tests/fixtures/api/$name").readText())
            snapshot.blocks.first { it.type == "columns" }
        }
        sizes.forEach { (size, box) ->
            fixtures.forEach { block ->
                val layout = layoutColumns(block.balance, block.days, block.n, block.early, box.first, box.second)
                assertLabelClear(layout, size)
            }
            val days = listOf("2024-06-03", "2024-06-04", "2024-06-05")
            val positive = layoutColumns(listOf(-0.2f, 0.4f, 0.7f), days, 28, false, box.first, box.second)
            val negative = layoutColumns(listOf(0.4f, -0.2f, -0.8f), days, 28, false, box.first, box.second)
            assertLabelClear(positive, size)
            assertLabelClear(negative, size)
        }
    }

    @Test
    fun oneByOneColumnsUseTheLastSevenNights() {
        val values = (0 until 10).map { if (it == 1 || it == 3) null else it.toFloat() }
        val days = (1..10).map { day -> "2024-06-${day.toString().padStart(2, '0')}" }
        val layout = oneByOne(values, days, n = 28, early = false)
        assertEquals(listOf(2, 4, 5, 6, 7, 8, 9), layout.columns.map { it.index })
        assertEquals(7, layout.columns.size)
        assertFalse(layout.early)
        assertTrue(layout.columns.first { it.index == 7 }.weekend)
        assertTrue(layout.columns.first { it.index == 8 }.weekend)
        assertFalse(layout.columns.first { it.index == 2 }.weekend)
        assertTrue(layout.ticks.isEmpty())
        assertNull(layout.lastLabel)
        assertEquals("Last night", layout.caption)
        assertEquals(formatMark(9f), layout.headline)
        val wideValues = (0 until 20).map { it.toFloat() }
        val wideDays = (1..20).map { "2024-06-${it.toString().padStart(2, '0')}" }
        val wide = layoutColumns(wideValues, wideDays, 28, false, 320f, 160f, ColumnsFootprint.WIDE)
        assertEquals((6..19).toList(), wide.columns.map { it.index })
        assertTrue(wide.lastLabel != null)
        assertTrue(wide.ticks.isNotEmpty())
    }

    @Test
    fun oneByOneScaleIgnoresNightsOutsideTheWindow() {
        val values = listOf(40f) + List(7) { 0.2f * (it + 1) }
        val days = (1..8).map { "2024-06-0$it" }
        val layout = oneByOne(values, days, n = 28, early = false)
        val tall = layout.columns.maxBy { it.height }
        val short = layout.columns.minBy { it.height }
        assertEquals(1.4f, tall.value, 0.001f)
        assertTrue(tall.height > short.height * 3f)
    }

    @Test
    fun oneByOneHandlesShortAllZeroAndBothSigns() {
        val days = (1..5).map { "2024-06-0$it" }
        val short = oneByOne(listOf(0.2f, -0.4f, 0.1f), days, n = 3, early = true)
        assertEquals(3, short.columns.size)
        assertTrue(short.early)
        assertTrue(short.hollow)
        val belowCalibration = oneByOne(List(9) { 0.1f }, days, n = 9, early = false)
        assertTrue(belowCalibration.early)
        assertFalse(belowCalibration.hollow)
        assertEquals(7, belowCalibration.columns.size)
        val zeros = oneByOne(List(7) { 0f }, days + listOf("2024-06-06", "2024-06-07"), n = 7, early = false)
        assertEquals(7, zeros.columns.size)
        assertFalse(zeros.empty)
        val positive = oneByOne(listOf(-0.2f, 0.4f, 0.7f), days, n = 28, early = false)
        val negative = oneByOne(listOf(0.4f, -0.2f, -0.8f), days, n = 28, early = false)
        assertTrue(positive.columns.last().above)
        assertFalse(negative.columns.last().above)
        assertEquals(formatMark(0.7f), positive.headline)
        assertFalse(positive.fittedText)
        assertEquals(formatMark(-0.8f), negative.headline)
        val cramped = layoutColumns(
            listOf(-0.2f, 0.4f, 0.7f),
            days,
            9,
            true,
            140f,
            48f,
            ColumnsFootprint.ONE_BY_ONE,
        )
        assertTrue(cramped.fittedText)
        assertTrue(cramped.numberBox!!.bottom - cramped.numberBox.top > cramped.captionBox!!.bottom - cramped.captionBox.top)
        listOf(positive, negative, short, zeros, cramped).forEach { layout ->
            val number = checkNotNull(layout.numberBox)
            val caption = checkNotNull(layout.captionBox)
            val textBottom = maxOf(number.bottom, caption.bottom)
            layout.columns.forEach { column ->
                assertTrue(textBottom <= column.top)
                assertFalse(number.intersects(columnRect(column)))
            }
        }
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

private fun oneByOne(
    values: List<Float?>,
    days: List<String>,
    n: Int,
    early: Boolean,
): ColumnsLayout {
    return layoutColumns(values, days, n, early, 140f, 120f, ColumnsFootprint.ONE_BY_ONE)
}

private fun columnRect(column: lab.oura.app.chart.ColumnMark): MarkRect {
    return MarkRect(column.x, column.top, column.x + column.width, column.top + column.height)
}

private fun assertLabelClear(layout: ColumnsLayout, size: String) {
    val label = layout.lastLabel!!.box
    layout.columns.forEach { column ->
        val bar = MarkRect(column.x, column.top, column.x + column.width, column.top + column.height)
        assertFalse("$size label hits a column", label.intersects(bar))
        assertTrue("$size label is below the columns", label.top >= bar.bottom)
    }
    layout.ticks.filter { it.kept }.forEach { tick ->
        assertFalse("$size label hits an axis label", label.intersects(tick.box))
        assertTrue("$size label is above the axis", label.bottom <= tick.box.top)
    }
}
