package lab.oura.app

import java.io.File
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.MarkRect
import lab.oura.app.chart.ONE_BY_ONE_MIN_PLOT
import lab.oura.app.chart.layerRect
import lab.oura.app.chart.layoutScatter
import lab.oura.app.chart.layoutStacked
import lab.oura.app.chart.stackedNightCount
import lab.oura.app.chart.pointRect
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScatterStackedLayoutTest {
    private val days = (1..8).map { "2024-06-${it.toString().padStart(2, '0')}" }

    @Test
    fun stackingSkipsNullsAndSumsTheRest() {
        val layout = layoutStacked(
            series = listOf(
                "band-a" to listOf(1f, null, 0f),
                "band-b" to listOf(2f, 3f, null),
            ),
            days = days.take(3),
            n = 28,
            earlyFlag = false,
            width = 280f,
            height = 120f,
            oneByOne = false,
            labelLine = 16f,
            labelWidth = 40f,
        )
        assertFalse(layout.empty)
        val day0 = layout.layers.filter { it.day == 0 }
        assertEquals(listOf(0, 1), day0.map { it.series })
        assertEquals(1f, day0[0].value, 0.001f)
        assertEquals(2f, day0[1].value, 0.001f)
        assertTrue(day0[0].top > day0[1].top)
        assertTrue(day0[0].top >= day0[1].top + day0[1].height)
        val day1 = layout.layers.filter { it.day == 1 }
        assertEquals(listOf(1), day1.map { it.series })
        assertEquals(3f, day1[0].value, 0.001f)
        val day2 = layout.layers.filter { it.day == 2 }
        assertEquals(listOf(0), day2.map { it.series })
        assertEquals(0f, day2[0].value, 0.001f)
    }

    @Test
    fun oneSeriesAndAllZeroStayPresent() {
        val one = layoutStacked(
            series = listOf("band-a" to listOf(0.4f, 0.2f)),
            days = days.take(2),
            n = 28,
            earlyFlag = false,
            width = 200f,
            height = 100f,
            oneByOne = false,
        )
        assertEquals(2, one.layers.size)
        assertTrue(one.layers.all { it.outlined })
        val zeros = layoutStacked(
            series = listOf("band-a" to listOf(0f, 0f), "band-b" to listOf(0f, 0f)),
            days = days.take(2),
            n = 28,
            earlyFlag = false,
            width = 200f,
            height = 100f,
            oneByOne = false,
        )
        assertFalse(zeros.empty)
        assertEquals(4, zeros.layers.size)
        assertTrue(zeros.layers.all { it.value == 0f })
    }

    @Test
    fun stackedLabelsDropWhenTheyCollide() {
        val layout = layoutStacked(
            series = listOf(
                "band-a" to listOf(0.05f),
                "band-b" to listOf(0.05f),
                "band-c" to listOf(0.05f),
                "band-d" to listOf(0.05f),
            ),
            days = listOf("2024-06-03"),
            n = 28,
            earlyFlag = false,
            width = 280f,
            height = 80f,
            oneByOne = false,
            labelLine = 18f,
            labelWidth = 48f,
        )
        val boxes = layout.labels.map { it.box }
        for (i in boxes.indices) {
            for (j in i + 1 until boxes.size) {
                assertFalse(boxes[i].intersects(boxes[j]))
            }
        }
        assertTrue(layout.labels.size < 4)
    }

    @Test
    fun scatterScalePadsAndSkipsGaps() {
        val layout = layoutScatter(
            values = listOf(1f, null, 1.4f, 1.2f),
            days = days.take(4),
            n = 28,
            earlyFlag = false,
            weeklySlope = 0.7f,
            slopeLow = 0f,
            slopeHigh = 1.4f,
            width = 160f,
            height = 120f,
            oneByOne = true,
        )
        assertEquals(listOf(0, 2, 3), layout.points.map { it.index })
        val plot = layout.plot
        layout.points.forEach { point ->
            val rect = pointRect(point)
            assertTrue(rect.top >= plot.top)
            assertTrue(rect.bottom <= plot.bottom)
        }
        val ys = layout.points.map { it.y }
        assertTrue(ys.maxOrNull()!! - ys.minOrNull()!! > 4f)
        assertTrue(layout.trend != null)
        assertTrue(layout.bandLow != null)
        assertNull(layout.annotation)
    }

    @Test
    fun trendPassesThroughTheMeanOfThePoints() {
        val values = listOf(1f, 2f, 3f)
        val layout = layoutScatter(
            values = values,
            days = days.take(3),
            n = 28,
            earlyFlag = false,
            weeklySlope = 0f,
            slopeLow = -7f,
            slopeHigh = 7f,
            width = 180f,
            height = 140f,
            oneByOne = false,
            labelLine = 14f,
            lastLabelWidth = 24f,
            annotationWidth = 24f,
        )
        val trend = checkNotNull(layout.trend)
        val midX = (trend.x1 + trend.x2) / 2f
        val midY = (trend.y1 + trend.y2) / 2f
        val meanPoint = layout.points[1]
        assertEquals(meanPoint.x, midX, 0.6f)
        assertEquals(meanPoint.y, midY, 0.6f)
    }

    @Test
    fun shortAndEmptySeries() {
        val short = layoutScatter(
            values = listOf(1f, 1.1f, 0.9f, 1f),
            days = days.take(4),
            n = 4,
            earlyFlag = true,
            weeklySlope = 0f,
            slopeLow = 0f,
            slopeHigh = 0f,
            width = 140f,
            height = 90f,
            oneByOne = true,
        )
        assertTrue(short.hollow)
        assertTrue(short.early)
        val empty = layoutScatter(
            values = emptyList(),
            days = emptyList(),
            n = 0,
            earlyFlag = false,
            weeklySlope = null,
            slopeLow = null,
            slopeHigh = null,
            width = 140f,
            height = 90f,
            oneByOne = true,
        )
        assertTrue(empty.empty)
        assertTrue(empty.points.isEmpty())
        assertTrue(empty.ticks.isEmpty())
        val stackedEmpty = layoutStacked(
            series = emptyList(),
            days = emptyList(),
            n = 0,
            earlyFlag = false,
            width = 140f,
            height = 90f,
            oneByOne = true,
        )
        assertTrue(stackedEmpty.empty)
        assertTrue(stackedEmpty.layers.isEmpty())
    }

    @Test
    fun wideBandsUseTheLastSevenPresentNights() {
        val days = (1..10).map { "2024-06-${it.toString().padStart(2, '0')}" }
        val values = (0 until 10).map { index -> if (index == 3 || index == 8) null else 0.2f }
        val layout = layoutStacked(
            series = listOf("band-a" to values, "band-b" to values),
            days = days,
            n = 28,
            earlyFlag = false,
            width = 280f,
            height = 86f,
            oneByOne = false,
            labelLine = 16f,
            labelWidth = 48f,
        )
        assertEquals(listOf(1, 2, 4, 5, 6, 7, 9), layout.layers.map { it.day }.distinct())
        assertTrue(layout.layers.first { it.day == 1 }.weekend)
        assertFalse(layout.layers.first { it.day == 2 }.weekend)
        assertFalse(layout.layers.first { it.day == 6 }.weekend)
        assertTrue(layout.layers.first { it.day == 7 }.weekend)
        assertTrue(layout.layers.minOf { it.width } >= 10f)
        val night = checkNotNull(layout.lastNight)
        val lastColumn = layout.layers.last { it.day == 9 }
        val columnMid = lastColumn.x + lastColumn.width / 2f
        assertTrue(night.box.left <= columnMid && columnMid <= night.box.right)
        val detailWide = stackedNightCount(ColumnsFootprint.DETAIL, 28, 360f)
        val detailNarrow = stackedNightCount(ColumnsFootprint.DETAIL, 28, 100f)
        assertTrue(detailWide > 7)
        assertEquals(7, detailNarrow)
        assertEquals(7, stackedNightCount(ColumnsFootprint.WIDE, 28, 400f))
    }

    @Test
    fun stackedRowsStayApartOnPortraitAndPhone() {
        val days = (1..28).map { "2024-06-${(it).toString().padStart(2, '0')}" }
        val normal = loadSeries("normal_day.json")
        val early = loadSeries("early_signal.json")
        val tiles = listOf(
            BandTile("portrait normal", 280f, 86f, 18f, false, normal, days, 28, false),
            BandTile("portrait early", 280f, 64f, 40f, false, early, days.take(9), 9, true),
            BandTile("phone normal", 112f, 74f, 30f, true, normal, days, 28, false),
            BandTile("phone early", 112f, 54f, 50f, true, early, days.take(9), 9, true),
        )
        val extras = listOf(
            "nulls" to (0 until 12).map { if (it % 4 == 3) null else 0.3f },
            "one" to listOf(0.4f, 0.2f, 0.5f, 0.1f),
            "zero" to List(8) { 0f },
            "empty" to emptyList<Float?>(),
        )
        tiles.forEach { tile ->
            assertBandTile(tile, tile.series, tile.days, tile.n, tile.early, tile.name)
            extras.forEach { (label, values) ->
                val count = values.size
                assertBandTile(
                    tile,
                    if (label == "one") listOf("band-a" to values) else listOf("band-a" to values, "band-b" to values),
                    List(count) { "2024-06-${(it + 1).toString().padStart(2, '0')}" },
                    if (label == "empty") 0 else 28,
                    label == "nulls" && tile.early,
                    "${tile.name} $label",
                )
            }
        }
    }

    @Test
    fun rowsStayInsideTheMeasuredBodies() {
        val bodies = listOf(
            "cover" to (169f to 145f),
            "portrait" to (112f to 71f),
            "landscape" to (161f to 134f),
            "phone" to (112f to 54f),
        )
        val cases = listOf(
            "normal" to SeriesSample(loadKg("normal_day.json"), 28, false),
            "early" to SeriesSample(loadKg("early_signal.json"), 9, true),
            "short" to SeriesSample(loadKg("chart_short.json"), 4, true),
            "gaps" to SeriesSample(listOf(1f, null, 1.2f, null, 0.8f), 28, false),
            "equal" to SeriesSample(List(6) { 1f }, 28, false),
            "empty" to SeriesSample(emptyList(), 0, false),
        )
        bodies.forEach { (size, box) ->
            cases.forEach { (name, sample) ->
                val scatter = layoutScatter(
                    values = sample.values,
                    days = List(sample.values.size) { "2024-06-${(it + 1).toString().padStart(2, '0')}" },
                    n = sample.n,
                    earlyFlag = sample.early,
                    weeklySlope = if (sample.n == 0) null else 0.02f,
                    slopeLow = if (sample.n == 0) null else 0f,
                    slopeHigh = if (sample.n == 0) null else 0.04f,
                    width = box.first,
                    height = box.second,
                    oneByOne = true,
                    labelLine = 16f,
                    lastLabelWidth = 36f,
                )
                assertInside(scatter, box.first, box.second, "$size scatter $name")
                val stacked = layoutStacked(
                    series = listOf(
                        "band-a" to sample.values,
                        "band-b" to sample.values.map { it?.times(0.5f) },
                    ),
                    days = List(sample.values.size) { "2024-06-${(it + 1).toString().padStart(2, '0')}" },
                    n = sample.n,
                    earlyFlag = sample.early,
                    width = if (size == "portrait") 280f else box.first,
                    height = if (size == "portrait") 90f else box.second,
                    oneByOne = size != "portrait",
                    labelLine = 16f,
                    labelWidth = 40f,
                )
                assertStackedInside(stacked, if (size == "portrait") 280f else box.first, if (size == "portrait") 90f else box.second, "$size stacked $name")
            }
        }
        val wide = layoutScatter(
            values = List(8) { 1f + it * 0.1f },
            days = days,
            n = 28,
            earlyFlag = false,
            weeklySlope = 0.7f,
            slopeLow = 0f,
            slopeHigh = 1.4f,
            width = 280f,
            height = 120f,
            oneByOne = false,
            labelLine = 16f,
            lastLabelWidth = 28f,
            annotationWidth = 28f,
        )
        assertTrue(wide.plot.bottom - wide.plot.top >= ONE_BY_ONE_MIN_PLOT)
        wide.lastLabel?.let { label ->
            wide.points.forEach { point -> assertFalse(label.box.intersects(pointRect(point))) }
        }
    }

    private fun loadSeries(name: String): List<Pair<String, List<Float?>>> {
        val block = parseSnapshot(File("../../tests/fixtures/api/$name").readText()).blocks.first { it.type == "stacked" }
        return block.series.map { it.name to it.values }
    }

    private fun assertBandTile(
        tile: BandTile,
        series: List<Pair<String, List<Float?>>>,
        days: List<String>,
        n: Int,
        early: Boolean,
        where: String,
    ) {
        val layout = layoutStacked(
            series = series,
            days = days,
            n = n,
            earlyFlag = early,
            width = tile.chartW,
            height = tile.chartH,
            oneByOne = tile.oneByOne,
            labelLine = 16f,
            labelWidth = 48f,
        )
        val shift = tile.headerH + 8f
        val tileW = tile.chartW
        val tileH = shift + tile.chartH
        val title = MarkRect(0f, 0f, 48f, minOf(18f, tile.headerH))
        val count = MarkRect(tileW - 40f, 0f, tileW, minOf(18f, tile.headerH))
        val header = mutableListOf(title, count)
        if (tile.headerH > 24f) {
            header.add(MarkRect(0f, 22f, 110f, tile.headerH))
        }
        for (i in header.indices) {
            for (j in i + 1 until header.size) {
                assertFalse("$where header", header[i].intersects(header[j]))
            }
            assertTrue("$where header inside", header[i].right <= tileW + 0.05f && header[i].bottom <= tile.headerH + 0.05f)
        }
        if (layout.empty) return
        val marks = mutableListOf<MarkRect>()
        layout.layers.forEach { layer ->
            val rect = layerRect(layer).let { MarkRect(it.left, it.top + shift, it.right, it.bottom + shift) }
            marks.add(rect)
        }
        layout.labels.forEach { marks.add(it.box.let { box -> MarkRect(box.left, box.top + shift, box.right, box.bottom + shift) }) }
        layout.ticks.filter { it.kept }.forEach { tick ->
            marks.add(tick.box.let { box -> MarkRect(box.left, box.top + shift, box.right, box.bottom + shift) })
        }
        marks.forEach { rect ->
            assertTrue("$where inside $rect", rect.left >= -0.05f && rect.top >= shift - 0.05f)
            assertTrue("$where inside $rect", rect.right <= tileW + 0.05f && rect.bottom <= tileH + 0.05f)
            header.forEach { piece -> assertFalse("$where hits header", rect.intersects(piece)) }
        }
        for (i in marks.indices) {
            for (j in i + 1 until marks.size) {
                assertFalse("$where overlap ${marks[i]} ${marks[j]}", marks[i].intersects(marks[j]))
            }
        }
    }

    private fun loadKg(name: String): List<Float?> {
        val block = parseSnapshot(File("../../tests/fixtures/api/$name").readText()).blocks.first { it.type == "scatter" }
        return block.kg
    }

    private fun assertInside(layout: lab.oura.app.chart.ScatterLayout, width: Float, height: Float, where: String) {
        if (layout.empty) {
            assertTrue(layout.points.isEmpty())
            assertTrue(layout.ticks.isEmpty())
            return
        }
        assertTrue("$where plot", layout.plot.left >= 0f && layout.plot.top >= 0f)
        assertTrue("$where plot", layout.plot.right <= width && layout.plot.bottom <= height)
        assertTrue("$where band", layout.plot.bottom - layout.plot.top + 0.05f >= ONE_BY_ONE_MIN_PLOT || layout.lastLabel == null)
        layout.points.forEach { point ->
            val rect = pointRect(point)
            assertTrue("$where point", rect.left >= -0.05f && rect.top >= -0.05f)
            assertTrue("$where point", rect.right <= width + 0.05f && rect.bottom <= height + 0.05f)
        }
        listOfNotNull(layout.lastLabel, layout.annotation).forEach { mark ->
            assertTrue("$where label", mark.box.right <= width + 0.05f && mark.box.bottom <= height + 0.05f)
            assertFalse("$where label hits plot", mark.box.intersects(layout.plot))
        }
        layout.ticks.filter { it.kept }.forEach { tick ->
            assertTrue("$where tick inside", tick.box.left >= -0.05f && tick.box.right <= width + 0.05f)
            assertFalse("$where tick hits plot", tick.box.intersects(layout.plot))
        }
    }

    private fun assertStackedInside(layout: lab.oura.app.chart.StackedLayout, width: Float, height: Float, where: String) {
        if (layout.empty) {
            assertTrue(layout.layers.isEmpty())
            return
        }
        assertTrue(layout.plot.right <= width && layout.plot.bottom <= height)
        layout.layers.forEach { layer ->
            val rect = layerRect(layer)
            assertTrue("$where layer", rect.left >= -0.05f && rect.top >= -0.05f)
            assertTrue("$where layer", rect.right <= width + 0.05f && rect.bottom <= height + 0.05f)
        }
        val rects = layout.labels.map { it.box } + listOfNotNull(layout.lastNight?.box)
        for (i in rects.indices) {
            for (j in i + 1 until rects.size) {
                assertFalse("$where labels", rects[i].intersects(rects[j]))
            }
        }
        rects.forEach { rect ->
            layout.layers.forEach { layer ->
                assertFalse("$where label hits layer", rect.intersects(layerRect(layer)))
            }
        }
    }
}

private data class SeriesSample(val values: List<Float?>, val n: Int, val early: Boolean)

private data class BandTile(
    val name: String,
    val chartW: Float,
    val chartH: Float,
    val headerH: Float,
    val oneByOne: Boolean,
    val series: List<Pair<String, List<Float?>>>,
    val days: List<String>,
    val n: Int,
    val early: Boolean,
)
