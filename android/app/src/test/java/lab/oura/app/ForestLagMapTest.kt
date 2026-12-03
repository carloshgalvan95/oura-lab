package lab.oura.app

import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.ForestInput
import lab.oura.app.chart.LAG_MIN_N
import lab.oura.app.chart.LagInput
import lab.oura.app.chart.LagVariant
import lab.oura.app.chart.layoutForest
import lab.oura.app.chart.layoutLagMap
import lab.oura.app.chart.lagPairs
import lab.oura.app.chart.lagRankKey
import lab.oura.app.chart.lagVariant
import lab.oura.app.chart.stoneRadii
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

class ForestLagMapTest {
    @Test
    fun forestScaleIncludesZeroAndRanksByEffect() {
        val rows = listOf(
            ForestInput("habit-e", 0.05f, -0.05f, 0.15f, 28, 14, 14),
            ForestInput("habit-a", 0.42f, 0.1f, 0.7f, 28, 12, 16),
            ForestInput("habit-b", -0.35f, -0.8f, 0.05f, 18, 8, 10),
            ForestInput("habit-d", -0.15f, -1.2f, 0.9f, 4, 2, 2),
        )
        val layout = layoutForest(rows, 28, false, 280f, 160f, 16f)
        assertFalse(layout.empty)
        assertTrue(layout.zeroX > layout.plotLeft && layout.zeroX < layout.plotRight)
        assertEquals("habit-a", layout.rows.first().exposure)
        assertTrue(layout.rows.first { it.exposure == "habit-b" }.xLow < layout.zeroX)
        assertTrue(layout.rows.first { it.exposure == "habit-b" }.xHigh > layout.zeroX)
        assertTrue(layout.rows.first { it.exposure == "habit-d" }.hollow)
        assertEquals("n 2·2", layout.rows.first { it.exposure == "habit-d" }.nText)
        val wide = layout.rows.first { it.exposure == "habit-d" }
        assertTrue(wide.xHigh - wide.xLow > layout.rows.first().xHigh - layout.rows.first().xLow)
    }

    @Test
    fun forestCapsRowsAndHandlesEmpty() {
        val many = (0 until 8).map { ForestInput("habit-$it", 0.1f * (it + 1), -0.2f, 0.4f, 10, 5, 5) }
        val small = layoutForest(many, 28, true, 112f, 71f, 16f)
        assertTrue(small.rows.size < many.size)
        assertEquals("habit-7", small.rows.first().exposure)
        val one = layoutForest(listOf(many.last()), 10, false, 160f, 80f)
        assertEquals(1, one.rows.size)
        val empty = layoutForest(emptyList(), 0, false, 112f, 71f)
        assertTrue(empty.empty)
        assertTrue(empty.rows.isEmpty())
    }

    @Test
    fun forestMarksStayInsideTheBody() {
        val rows = listOf(
            ForestInput("habit-a", 0.4f, 0.1f, 0.8f, 20, 10, 10),
            ForestInput("habit-b", -0.2f, -0.6f, 0.1f, 4, 2, 2),
        )
        listOf("cover" to (169f to 120f), "portrait" to (112f to 48f), "landscape" to (161f to 100f), "phone" to (112f to 54f)).forEach { (name, box) ->
            val layout = layoutForest(rows, 9, true, box.first, box.second)
            val ends = listOfNotNull(layout.less, layout.more)
            layout.rows.forEach { row ->
                assertTrue("$name label", row.label.left >= 0f && row.label.right <= box.first)
                assertTrue("$name dot", row.xDot >= layout.plotLeft && row.xDot <= layout.plotRight)
                assertTrue("$name y", row.y >= 0f && row.y <= box.second)
                assertTrue("$name interval", row.xLow >= layout.plotLeft - 0.5f && row.xHigh <= layout.plotRight + 0.5f)
                if (row.count.right > row.count.left) {
                    assertFalse("$name count", row.label.intersects(row.count))
                }
                ends.forEach { end -> assertFalse("$name end", end.box.intersects(row.label)) }
            }
            if (ends.size == 2) assertFalse("$name ends", ends[0].box.intersects(ends[1].box))
        }
    }

    @Test
    fun lagRankPrefersDefinedRhoThenStrength() {
        val strong = LagInput("steps", "hrv", 1, 16, 0.6f, false)
        val weak = LagInput("bed_min", "lat_min", 0, 20, 0.2f, false)
        val lowN = LagInput("nap_h", "night_h", 1, 4, 0.9f, true)
        val missing = LagInput("stress_bal", "hrv", 1, 8, null, false)
        val ordered = listOf(missing, lowN, weak, strong).sortedWith { a, b ->
            compare(lagRankKey(a), lagRankKey(b))
        }
        assertEquals(strong, ordered[0])
        assertEquals(weak, ordered[1])
        assertEquals(lowN, ordered[2])
        assertEquals(missing, ordered[3])
        assertEquals(listOf("steps" to "hrv"), lagPairs(listOf(strong, weak), 1))
    }

    @Test
    fun stoneRadiusStaysInsideTheWell() {
        val (rx, ry) = stoneRadii(1f, 20, 20f, 4f, 8f)
        assertTrue(rx <= 20f / 2f && ry <= 20f / 2f)
        val tiny = stoneRadii(0.01f, 20, 20f, 4f, 8f)
        assertEquals(2f, tiny.first, 0.01f)
        val hollow = stoneRadii(0.01f, 3, 20f, 4f, 8f)
        assertTrue(hollow.first >= 4f)
        val flat = stoneRadii(-0.5f, 12, 20f, 4f, 8f)
        assertTrue(abs(flat.first * flat.second - stoneRadii(0.5f, 12, 20f, 4f, 8f).first.let { it * it }) < 0.2f)
    }

    @Test
    fun lagMapVariantsAndEmpty() {
        val cells = listOf(
            LagInput("steps", "hrv", 1, 16, 0.6f, false),
            LagInput("steps", "hrv", 0, 14, 0.2f, false),
            LagInput("bed_min", "lat_min", 0, 12, -0.4f, true),
            LagInput("stress_bal", "hrv", 1, 6, null, false),
        )
        val one = layoutLagMap(cells, 112f, 71f, LagVariant.ONE_BY_ONE)
        assertEquals(3, one.wells.size)
        assertFalse(one.key)
        assertTrue(one.swatch != null)
        val two = layoutLagMap(cells, 280f, 71f, LagVariant.TWO_BY_ONE)
        assertTrue(two.wells.size >= 3)
        assertTrue(two.key)
        assertTrue(two.labels.any { it.text == "d" })
        val wide = layoutLagMap(cells, 280f, 236f, LagVariant.TWO_BY_TWO)
        val heading = wide.labels.first { it.text == "days later" }
        assertTrue(heading.box.right - heading.box.left > 40f)
        wide.wells.forEach { well ->
            assertTrue(well.box.left >= 0f && well.box.right <= 280f)
            assertTrue(well.box.top >= 0f && well.box.bottom <= 236f)
            wide.labels.filter { !it.ink3 || it.text != "0" && it.text != "1" && it.text != "2" }.forEach { label ->
                if (label.box.bottom > well.box.top && label.box.top < well.box.bottom) {
                    assertFalse(label.box.intersects(well.box))
                }
            }
        }
        val phone = layoutLagMap(cells, 112f, 54f, LagVariant.ONE_BY_ONE)
        phone.labels.forEach { label -> assertTrue(label.box.bottom <= 54f) }
        phone.wells.forEach { well -> assertTrue(well.box.bottom <= 54f && well.box.right <= 112f) }
        val empty = layoutLagMap(emptyList(), 130f, 71f, LagVariant.ONE_BY_ONE)
        assertTrue(empty.empty)
        val matrix = layoutLagMap(cells, 616f, 500f, LagVariant.MATRIX)
        assertEquals(1, matrix.selectedLag)
        assertTrue(matrix.wells.any { it.stone == null && it.nText == "n 6" })
        assertEquals(LagVariant.MATRIX, lagVariant(ColumnsFootprint.DETAIL, 616f, 500f))
    }

    private fun compare(left: List<Comparable<*>>, right: List<Comparable<*>>): Int {
        for (index in left.indices) {
            @Suppress("UNCHECKED_CAST")
            val order = (left[index] as Comparable<Any>).compareTo(right[index] as Any)
            if (order != 0) return order
        }
        return 0
    }
}
