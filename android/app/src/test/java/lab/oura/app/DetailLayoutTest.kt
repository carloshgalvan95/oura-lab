package lab.oura.app

import lab.oura.app.chart.DetailCanvas
import lab.oura.app.chart.columnsNeedWeeklyFold
import lab.oura.app.chart.countZones
import lab.oura.app.chart.detailCanvas
import lab.oura.app.chart.detailMetrics
import lab.oura.app.chart.detailPlotHeight
import lab.oura.app.chart.detailRangeCount
import lab.oura.app.chart.detailReady
import lab.oura.app.chart.detailTicks
import lab.oura.app.chart.stackedNeedsWeeklyFold
import lab.oura.app.chart.weeklyMeans
import lab.oura.app.chart.zoneName
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DetailLayoutTest {
    @Test
    fun plotSizeFollowsTheCanvasClass() {
        val phone = detailMetrics(DetailCanvas.PHONE)
        val cover = detailMetrics(DetailCanvas.COVER)
        val portrait = detailMetrics(DetailCanvas.PORTRAIT)
        val landscape = detailMetrics(DetailCanvas.LANDSCAPE)
        assertEquals(1.8f, phone.plotAspect)
        assertEquals(1.8f, cover.plotAspect)
        assertEquals(2.2f, portrait.plotAspect)
        assertEquals(2.0f, landscape.plotAspect)
        assertEquals(3, phone.tickCount)
        assertEquals(5, portrait.tickCount)
        assertEquals(5, landscape.tickCount)
        assertTrue(portrait.controlInTopBar)
        assertFalse(phone.controlInTopBar)
        val phoneBody = phone.contentWidth - 40f
        assertEquals(phoneBody / 1.8f + 32f + 20f, detailPlotHeight(phoneBody, phone.plotAspect), 0.01f)
    }

    @Test
    fun canvasClassFollowsWidth() {
        assertEquals(DetailCanvas.PHONE, detailCanvas(393))
        assertEquals(DetailCanvas.COVER, detailCanvas(475))
        assertEquals(DetailCanvas.PORTRAIT, detailCanvas(704))
        assertEquals(DetailCanvas.LANDSCAPE, detailCanvas(933))
    }

    @Test
    fun ticksKeepTheLastWordAndDropACollision() {
        val ticks = detailTicks(28, 5, 0f, 200f, "today")
        assertEquals("today", ticks.last().label)
        assertTrue(ticks.size <= 5)
        val xs = ticks.map { it.x }
        xs.zipWithNext().forEach { (left, right) -> assertTrue(right - left >= 8f) }
    }

    @Test
    fun columnsFoldBelowFourDpAndStackedBelowTen() {
        assertTrue(columnsNeedWeeklyFold(90, 300f))
        assertFalse(columnsNeedWeeklyFold(28, 300f))
        assertTrue(stackedNeedsWeeklyFold(28, 200f))
        assertFalse(stackedNeedsWeeklyFold(7, 200f))
        val folded = weeklyMeans(List(14) { index -> if (index == 3) null else 1f })
        assertEquals(2, folded.size)
        assertEquals(1f, folded[0]!!, 0.001f)
    }

    @Test
    fun zonesUseTheDocumentedBand() {
        assertEquals("push", zoneName(-0.6f))
        assertEquals("hold", zoneName(0f))
        assertEquals("recover", zoneName(0.8f))
        val counts = countZones(listOf(-0.6f, 0f, 0.8f, null))
        assertEquals(1, counts.push)
        assertEquals(1, counts.hold)
        assertEquals(1, counts.recover)
    }

    @Test
    fun onlyLineAndColumnsOpen() {
        assertTrue(detailReady("line"))
        assertTrue(detailReady("columns"))
        assertFalse(detailReady("scatter"))
        assertFalse(detailReady("stacked"))
        assertFalse(detailReady("bars"))
        assertFalse(detailReady("heatmap"))
    }

    @Test
    fun rangeHidesTheThirdMonth() {
        assertEquals(7, detailRangeCount("1 wk", 28))
        assertEquals(28, detailRangeCount("1 mo", 28))
        assertEquals(4, detailRangeCount("1 mo", 4))
    }
}
