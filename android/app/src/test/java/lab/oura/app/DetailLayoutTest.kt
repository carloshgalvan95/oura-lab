package lab.oura.app

import lab.oura.app.chart.DetailCanvas
import lab.oura.app.chart.InkBox
import lab.oura.app.chart.calloutLeft
import lab.oura.app.chart.columnsCallout
import lab.oura.app.chart.columnsNeedWeeklyFold
import lab.oura.app.chart.lineCallout
import lab.oura.app.chart.referenceReadoutIndex
import lab.oura.app.chart.scatterReadoutIndex
import lab.oura.app.chart.snapToIndex
import lab.oura.app.chart.BandShare
import lab.oura.app.chart.layoutRangeShare
import lab.oura.app.chart.layoutSlope
import lab.oura.app.chart.nudgeClear
import lab.oura.app.chart.placeZoneWord
import lab.oura.app.chart.separation
import lab.oura.app.chart.countZones
import lab.oura.app.chart.detailCanvas
import lab.oura.app.chart.captionRepeatsCount
import lab.oura.app.chart.detailHeading
import lab.oura.app.chart.detailNote
import lab.oura.app.chart.showsBlockCaption
import lab.oura.app.chart.drawsEwma
import lab.oura.app.chart.cumulativeFigure
import lab.oura.app.chart.forestCallout
import lab.oura.app.chart.forestNote
import lab.oura.app.chart.freshnessLabel
import lab.oura.app.chart.lagDisplay
import lab.oura.app.chart.orderSeries
import lab.oura.app.chart.percentLevel
import lab.oura.app.chart.rangeShares
import lab.oura.app.chart.updatedHoursAgo
import lab.oura.app.chart.windowNightCount
import lab.oura.app.snapshot.StackedSeries
import java.time.Instant
import lab.oura.app.chart.detailLabelGap
import lab.oura.app.chart.TileOrigin
import lab.oura.app.chart.bloomClip
import lab.oura.app.chart.forestBodyWidth
import lab.oura.app.chart.paneRise
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.app.chart.forestContentHeight
import lab.oura.app.chart.forestCountLeft
import lab.oura.app.chart.forestSelectionChrome
import lab.oura.app.chart.forestTileHeight
import lab.oura.app.chart.formatWeeklySlope
import lab.oura.app.chart.pebbleRowTop
import lab.oura.app.chart.tileSlack
import lab.oura.app.chart.detailMetrics
import lab.oura.app.chart.detailPlotHeight
import lab.oura.app.chart.detailRangeCount
import lab.oura.app.chart.detailReady
import lab.oura.app.chart.LagInput
import lab.oura.app.chart.LagVariant
import lab.oura.app.chart.lagHitIndex
import lab.oura.app.chart.lagReadout
import lab.oura.app.chart.lagReferenceIndex
import lab.oura.app.chart.lagSlots
import lab.oura.app.chart.layoutLagMap
import lab.oura.app.chart.orderForest
import lab.oura.app.snapshot.LagCell
import lab.oura.app.snapshot.ForestTest
import lab.oura.app.chart.detailTicks
import lab.oura.app.chart.stackedDetailNights
import lab.oura.app.chart.stackedNeedsWeeklyFold
import lab.oura.app.chart.weeklyMeans
import lab.oura.app.chart.zoneName
import lab.oura.app.snapshot.parseSnapshot
import java.io.File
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
        assertEquals("push", zoneName(-0.5f))
        assertEquals("hold", zoneName(-0.49f))
        assertEquals("hold", zoneName(0f))
        assertEquals("hold", zoneName(0.74f))
        assertEquals("recover", zoneName(0.75f))
        assertEquals("recover", zoneName(0.8f))
        val counts = countZones(listOf(-0.6f, 0f, 0.8f, null))
        assertEquals(1, counts.push)
        assertEquals(1, counts.hold)
        assertEquals(1, counts.recover)
        val fromModes = countZones(listOf(0f, 0f, 0f), listOf("push", "hold", null))
        assertEquals(1, fromModes.push)
        assertEquals(1, fromModes.hold)
        assertEquals(0, fromModes.recover)
    }

    @Test
    fun threeMonthPillNeedsSixtyDays() {
        assertEquals(listOf("1 wk", "1 mo"), lab.oura.app.chart.rangeChoices(28))
        assertEquals(listOf("1 wk", "1 mo", "3 mo"), lab.oura.app.chart.rangeChoices(90))
        assertEquals(7, detailRangeCount("1 wk", 90))
        assertEquals(28, detailRangeCount("1 mo", 90))
        assertEquals(90, detailRangeCount("3 mo", 90))
    }

    @Test
    fun trendTilesFollowTheServerKeys() {
        assertEquals(-0.4f to 0.6f, lab.oura.app.chart.holdBand(-0.4f, 0.6f))
        assertEquals(-0.5f to 0.75f, lab.oura.app.chart.holdBand(null, 0.6f))
        assertEquals(-0.2f to 0.4f, lab.oura.app.chart.baseBand(-0.2f, 0.4f))
        assertEquals(null, lab.oura.app.chart.baseBand(null, 0.4f))
        val place = lab.oura.app.chart.lastNightPlace(listOf(1f, null, -2f, 0.5f, 0.25f, 3f))
        assertEquals(-2f, place!!.low)
        assertEquals(3f, place.high)
        assertEquals(3f, place.last)
        assertEquals(null, lab.oura.app.chart.lastNightPlace(listOf(1f, 2f, 3f, 4f)))
        assertTrue(lab.oura.app.chart.showsDerivedWindow(28, 28))
        assertFalse(lab.oura.app.chart.showsDerivedWindow(7, 28))
        assertEquals("hollow", lab.oura.app.chart.weekdayStyle(0, 1))
        assertEquals("hatched", lab.oura.app.chart.weekdayStyle(5, 4))
        assertEquals("filled", lab.oura.app.chart.weekdayStyle(0, 4))
        assertEquals(12f, lab.oura.app.chart.scatterAnchorY(4f, 4f, 12f, 0.7f))
        assertEquals(12.1f, lab.oura.app.chart.scatterAnchorY(5f, 4f, 12f, 0.7f), 0.001f)
    }

    @Test
    fun derivedFixtureKeepsTheServerSeries() {
        val snapshot = parseSnapshot(File("../../tests/fixtures/api/detail_derived.json").readText())
        val hero = snapshot.blocks.first { it.id == "fatigue" }
        assertEquals(hero.days.size, hero.ewma.size)
        assertEquals(hero.days.size, hero.modes.size)
        assertTrue(hero.holdLow != null && hero.holdHigh != null && hero.holdLow < hero.holdHigh)
        val series = snapshot.blocks.first { it.id == "series" }
        val band = lab.oura.app.chart.baseBand(series.baseLow, series.baseHigh)
        assertTrue(band != null && band.first < band.second)
        val columns = snapshot.blocks.first { it.id == "stress_balance" }
        assertEquals(74.1f, columns.stressMin.first()!!, 0.05f)
        assertEquals(96.7f, columns.recoveryMin.first()!!, 0.05f)
        assertEquals(22.6f, columns.balance.first()!!, 0.05f)
        assertEquals(null, columns.balance[3])
        assertEquals(7, columns.weekdayMean.size)
        assertEquals(7, columns.weekdayN.size)
        val weight = snapshot.blocks.first { it.id == "weight" }
        assertTrue(weight.anchorDay != null && weight.anchorKg != null)
        val early = parseSnapshot(File("../../tests/fixtures/api/detail_derived_early.json").readText())
        val earlyLine = early.blocks.first { it.id == "series" }
        assertEquals(null, lab.oura.app.chart.baseBand(earlyLine.baseLow, earlyLine.baseHigh))
    }

    @Test
    fun footnoteMatchesTheDrawnLine() {
        val smoothed = "Dots are single nights. The line is a smoothed average."
        val weekly = "Dots are single nights. The line is the 7-night mean."
        val zones = "Zones are fixed bands of the index: at or above 0.75 recover, at or below -0.5 push."
        listOf("detail_derived.json", "detail_long_90.json").forEach { name ->
            val snapshot = parseSnapshot(File("../../tests/fixtures/api/$name").readText())
            val series = snapshot.blocks.first { it.id == "series" }
            assertFalse(drawsEwma(series.index, series.ewma))
            assertEquals(weekly, detailNote(false, series))
            val hero = snapshot.blocks.first { it.id == "fatigue" }
            assertTrue(drawsEwma(hero.index, hero.ewma))
            assertEquals(zones, detailNote(true, hero))
            assertEquals(smoothed, detailNote(false, hero.copy(id = "series")))
        }
        val plain = parseSnapshot(File("../../tests/fixtures/api/normal_day.json").readText())
            .blocks.first { it.id == "fatigue" }
        assertFalse(drawsEwma(plain.index, plain.ewma))
        assertEquals(weekly, detailNote(false, plain.copy(id = "series")))
        assertEquals(zones, detailNote(true, plain))
    }

    @Test
    fun rangeShareBarFollowsThePercents() {
        val shares = listOf(
            BandShare("Band A", 18),
            BandShare("Band B", 22),
            BandShare("Band C", 28),
            BandShare("Band D", 32),
        )
        val textWidths = listOf(48f, 48f, 56f, 56f)
        val layout = layoutRangeShare(shares, 200f, textWidths)
        assertEquals(listOf("Band A", "Band B", "Band C", "Band D"), layout.map { it.label })
        assertEquals(listOf("Band A 18%", "Band B 22%", "Band C 28%", "Band D 32%"), layout.map { it.text })
        assertEquals(36f, layout[0].width, 0.01f)
        assertEquals(44f, layout[1].width, 0.01f)
        assertEquals(56f, layout[2].width, 0.01f)
        assertEquals(64f, layout[3].width, 0.01f)
        assertEquals(200f, layout.sumOf { it.width.toDouble() }.toFloat(), 0.01f)
        layout.forEachIndexed { index, segment ->
            assertTrue(segment.textLeft >= 0f)
            assertTrue(segment.textLeft + textWidths[index] <= 200.1f)
        }
        assertEquals(0f, layout[0].left, 0.01f)
        assertEquals(layout[0].left + layout[0].width, layout[1].left, 0.01f)
    }

    @Test
    fun heroTitleStaysTheVerdict() {
        val derived = parseSnapshot(File("../../tests/fixtures/api/detail_derived.json").readText())
        val hero = derived.blocks.first { it.id == "fatigue" }
        assertTrue(hero.title.isNotBlank())
        assertEquals(
            derived.verdict.line,
            detailHeading(true, derived.verdict.line, hero.title, "Recovery"),
        )
        assertTrue(captionRepeatsCount(hero.caption, hero.n))
        assertFalse(showsBlockCaption(true, hero.caption, hero.n))
        val series = derived.blocks.first { it.id == "series" }
        assertEquals("Series", detailHeading(false, derived.verdict.line, series.title, "series"))
        assertTrue(showsBlockCaption(false, "n 28 nights in this window.", 28))
    }

    @Test
    fun labelsLevelsAndRunningTotal() {
        assertEquals("90%", percentLevel(0.9f))
        assertEquals("80%", percentLevel(0.8f))
        assertEquals(null, percentLevel(null))
        assertEquals(null, percentLevel(0f))
        val bare = forestCallout(0.4f, 0.1f, 0.7f, 12, 16, null)
        assertFalse(bare.contains("%"))
        assertTrue(forestCallout(0.4f, 0.1f, 0.7f, 12, 16, 0.9f).contains("90%"))
        assertFalse(forestNote(null).contains("80%"))
        assertTrue(forestNote(0.9f).contains("90%"))
        val derived = parseSnapshot(File("../../tests/fixtures/api/detail_derived.json").readText())
        val forest = derived.blocks.first { it.id == "forest" }
        assertEquals(28, windowNightCount(forest.windowStart, forest.windowEnd))
        val lag = derived.blocks.first { it.id == "lagmap" }
        assertEquals("steps", lagDisplay("steps", false, lag.labels))
        assertEquals("Steps", lagDisplay("steps", false, emptyMap()))
        val bands = derived.blocks.first { it.id == "bands" }
        val ordered = orderSeries(bands.series, bands.rampOrder)
        assertEquals(bands.rampOrder, ordered.map { it.name })
        val shares = rangeShares(bands.series, bands.total, bands.rampOrder)
        assertTrue(shares != null && shares.size == 4)
        assertEquals(null, rangeShares(bands.series, emptyList(), bands.rampOrder))
        val shortTotal = List(4) { 1f }
        assertEquals(null, rangeShares(bands.series, shortTotal, bands.rampOrder))
        val columns = derived.blocks.first { it.id == "stress_balance" }
        val figure = cumulativeFigure(columns.cumulative)
        val text = checkNotNull(figure)
        assertTrue(text.endsWith(" min"))
        assertTrue(text.startsWith("+") || text.startsWith("-"))
        val now = Instant.parse("2024-06-28T14:00:00Z")
        assertEquals(6, updatedHoursAgo(derived.generatedAt!!, now))
        assertEquals("updated 6 h ago", freshnessLabel(true, derived.generatedAt, now))
        assertEquals("not updated today", freshnessLabel(true, null, now))
        assertEquals(null, freshnessLabel(false, derived.generatedAt, now))
        assertEquals(1, updatedHoursAgo(derived.generatedAt!!, Instant.parse("2024-06-28T08:10:00Z")))
        val named = StackedSeries(name = "band-a", label = "Band A", values = listOf(1f))
        assertEquals("Band A", lab.oura.app.chart.seriesDisplayName(named))
    }

    @Test
    fun balanceUsesMinuteScale() {
        val domain = lab.oura.app.chart.plotDomain(listOf(22.6f, -40f, 74.1f, null), includeZero = true)
        assertEquals(-40f, domain.first)
        assertEquals(74.1f, domain.second)
        assertTrue(domain.first < 0f && domain.second > 22.6f)
        assertTrue(domain.second != 100f)
        val callout = lab.oura.app.chart.columnsMinuteCallout("Jun 1", 22.6f, 74.1f, 96.7f)
        assertTrue(callout.contains("22.6 min"))
        assertTrue(callout.contains("stress 74.1 min"))
        assertTrue(callout.contains("recovery 96.7 min"))
        assertFalse(callout.contains("%"))
        assertFalse(callout.contains("100"))
    }

    @Test
    fun onlyLineAndColumnsOpen() {
        assertTrue(detailReady("line"))
        assertTrue(detailReady("columns"))
        assertTrue(detailReady("scatter"))
        assertTrue(detailReady("stacked"))
        assertTrue(detailReady("bars"))
        assertTrue(detailReady("heatmap"))
    }

    @Test
    fun pushZoneClearsTheTodayLabel() {
        val plotBottom = 180f
        val today = InkBox(240f, plotBottom + 4f, 292f, plotBottom + 20f)
        val natural = InkBox(230f, plotBottom - 2f, 266f, plotBottom + 14f)
        assertTrue(separation(natural, today) < 8f)
        val placed = placeZoneWord(
            anchorX = 230f,
            anchorY = plotBottom - 2f,
            textWidth = 36f,
            textHeight = 16f,
            plotTop = 32f,
            plotBottom = plotBottom,
            avoid = listOf(today),
            gap = 8f,
        )
        assertTrue(separation(placed, today) >= 8f)
    }

    @Test
    fun endLabelClearsThePointItWouldCover() {
        val point = InkBox(248f, 150f, 262f, 164f)
        val preferred = InkBox(240f, 148f, 288f, 166f)
        assertTrue(separation(preferred, point) < 8f)
        val placed = nudgeClear(
            preferred = preferred,
            bounds = InkBox(0f, 32f, 360f, 220f),
            blocked = listOf(point),
            gap = 8f,
        )
        assertTrue(separation(placed, point) >= 8f)
        assertTrue(placed.top >= 32f)
        assertTrue(placed.bottom <= 220f)
    }

    @Test
    fun pebbleRowClearsItsCaption() {
        val caption = InkBox(0f, 0f, 72f, 16f)
        val touching = InkBox(0f, caption.bottom, 48f, caption.bottom + 4f)
        assertTrue(separation(caption, touching) < detailLabelGap())
        val pebbles = InkBox(0f, pebbleRowTop(caption.bottom), 48f, pebbleRowTop(caption.bottom) + 4f)
        assertTrue(separation(caption, pebbles) >= detailLabelGap())
    }

    @Test
    fun bloomOpensFromTheTileAndClosesToIt() {
        val origin = TileOrigin(20f, 176f, 340f, 496f)
        val closed = bloomClip(origin, 393f, 852f, 0f, OuraLabRadius.Tile.value)
        assertEquals(origin.left, closed.left, 0.01f)
        assertEquals(origin.top, closed.top, 0.01f)
        assertEquals(origin.right, closed.right, 0.01f)
        assertEquals(origin.bottom, closed.bottom, 0.01f)
        assertEquals(OuraLabRadius.Tile.value, closed.radius, 0.01f)
        val open = bloomClip(origin, 393f, 852f, 1f, OuraLabRadius.Tile.value)
        assertEquals(0f, open.left, 0.01f)
        assertEquals(0f, open.top, 0.01f)
        assertEquals(393f, open.right, 0.01f)
        assertEquals(852f, open.bottom, 0.01f)
        assertEquals(0f, open.radius, 0.01f)
        assertEquals(500, OuraLabMotion.BloomMs)
        assertEquals(320, OuraLabMotion.SheetMs)
    }

    @Test
    fun paneMistRisesBySpaceXs() {
        assertEquals(OuraLabSpace.Xs.value, paneRise(0f), 0.01f)
        assertEquals(0f, paneRise(1f), 0.01f)
        assertEquals(150, OuraLabMotion.OutMs)
        assertEquals(350, OuraLabMotion.MistInMs)
        assertEquals(4f, OuraLabSpace.Xs.value, 0.01f)
    }

    @Test
    fun forestRingClearsTheLabels() {
        val labelWidth = 64f + 8f
        val countWidth = 52f
        listOf(393, 475, 704, 933).forEach { width ->
            val chrome = forestSelectionChrome(forestBodyWidth(width), labelWidth, countWidth)
            assertTrue(separation(chrome.leftStroke, chrome.label) > 0f)
            assertTrue(separation(chrome.rightStroke, chrome.count) > 0f)
        }
    }

    @Test
    fun forestCountClearsTheInterval() {
        val interval = InkBox(48f, 4f, 180f, 16f)
        val touching = InkBox(interval.right, 4f, interval.right + 36f, 16f)
        assertTrue(separation(interval, touching) < detailLabelGap())
        val countLeft = forestCountLeft(interval.right)
        val count = InkBox(countLeft, 4f, countLeft + 36f, 16f)
        assertTrue(separation(interval, count) >= detailLabelGap())
    }

    @Test
    fun detailTilesHaveNoEmptyBand() {
        val content = forestContentHeight(headings = 1, rows = 6)
        val tile = forestTileHeight(1, 6)
        assertTrue(tileSlack(tile, content, 40f) <= 8f)
        val oldTile = (1 + 6) * 32f + 48f
        assertTrue(tileSlack(oldTile, content, 40f) > 8f)
        val lagContent = 148f
        val lagTile = lagContent + 40f
        assertTrue(tileSlack(lagTile, lagContent, 40f) <= 8f)
    }

    @Test
    fun calloutSnapsAndStaysInTheLane() {
        assertEquals(20, referenceReadoutIndex("line", 28))
        assertEquals(23, referenceReadoutIndex("columns", 28))
        assertEquals(5, scatterReadoutIndex(List(10) { if (it == 3) null else 1f }))
        assertEquals(5, snapToIndex(50f, 11, 0f, 100f))
        val left = calloutLeft(center = 20f, width = 80f, left = 0f, right = 300f)
        assertEquals(0f, left, 0.1f)
        val lane = InkBox(0f, 0f, 300f, 32f)
        val callout = InkBox(left, 4f, left + 80f, 28f)
        assertTrue(callout.top >= lane.top && callout.bottom <= lane.bottom)
    }

    @Test
    fun aMissingNightSaysNoReading() {
        assertEquals("28 Jun · no reading", lineCallout("28 Jun", null, null))
        assertEquals("28 Jun · no reading", columnsCallout("28 Jun", null))
    }

    @Test
    fun weeklySlopeKeepsItsSignAndUnit() {
        assertEquals("+0.028 kg/wk", formatWeeklySlope(0.028f))
    }

    @Test
    fun aLagTapReadsThatCell() {
        val cells = listOf(
            LagCell(predictor = "steps", outcome = "hrv", lag = 0, n = 18, rho = 0.42f),
            LagCell(predictor = "steps", outcome = "hrv", lag = 1, n = 16, rho = 0.61f),
            LagCell(predictor = "steps", outcome = "hrv", lag = 2, n = 14, rho = 0.22f),
            LagCell(predictor = "bed_min", outcome = "lat_min", lag = 1, n = 12, rho = -0.30f),
            LagCell(predictor = "steps", outcome = "hrv", lag = 3, n = 8, rho = null),
        )
        assertEquals(1, lagReferenceIndex(cells))
        val model = layoutLagMap(
            cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
            320f,
            640f,
            LagVariant.FULL_STRIP,
        )
        val otherPair = model.wells.first { it.cell?.predictor == "bed_min" }
        val pairIndex = lagHitIndex(
            cells,
            model.wells,
            (otherPair.box.left + otherPair.box.right) / 2f,
            (otherPair.box.top + otherPair.box.bottom) / 2f,
        )
        assertEquals(3, pairIndex)
        assertEquals("next day · opposite -0.3 · n 12", lagReadout(cells[pairIndex!!]))
        val across = lagSlots(cells, "bed_min", "lat_min")
        assertEquals(listOf(false, true, false), across.map { it.paired })
        assertEquals("not paired", if (across[0].paired) "paired" else "not paired")
        val otherLag = model.wells.first { it.cell?.predictor == "steps" && it.cell?.lag == 2 }
        val lagIndex = lagHitIndex(
            cells,
            model.wells,
            (otherLag.box.left + otherLag.box.right) / 2f,
            (otherLag.box.top + otherLag.box.bottom) / 2f,
        )
        assertEquals(2, lagIndex)
        assertEquals("2 days later · together +0.22 · n 14", lagReadout(cells[lagIndex!!]))
        assertEquals("next day", lagSlots(cells, "steps", "hrv")[1].word)
        assertEquals(null, lagReadout(cells.last()))
    }

    @Test
    fun anUnpairedLagStaysBlank() {
        val cells = listOf(
            LagCell(predictor = "steps", outcome = "hrv", lag = 0, n = 12, rho = 0.4f),
            LagCell(predictor = "steps", outcome = "hrv", lag = 2, n = 12, rho = -0.2f),
        )
        val slots = lagSlots(cells, "steps", "hrv")
        assertEquals(listOf(true, false, true), slots.map { it.paired })
        assertEquals("not paired", if (slots[1].paired) "paired" else "not paired")
    }

    @Test
    fun forestOrdersByEvidenceThenStrength() {
        val rows = listOf(
            ForestTest(exposure = "b", outcome = "sleep", nWith = 4, nWithout = 12, g = 0.9f),
            ForestTest(exposure = "a", outcome = "sleep", nWith = 12, nWithout = 12, g = 0.2f),
            ForestTest(exposure = "c", outcome = "sleep", nWith = 10, nWithout = 10, g = -0.4f),
        )
        val ordered = orderForest(rows).map { it.exposure }
        assertEquals(listOf("c", "a", "b"), ordered)
    }

    @Test
    fun stackedNightsFollowTheCanvas() {
        assertEquals(7, stackedDetailNights(DetailCanvas.PHONE, 28, 300f))
        assertEquals(7, stackedDetailNights(DetailCanvas.COVER, 28, 380f))
        assertEquals(28, stackedDetailNights(DetailCanvas.PORTRAIT, 28, 600f))
        assertEquals(4, stackedDetailNights(DetailCanvas.PHONE, 28, 30f))
    }

    @Test
    fun slopeIntervalStaysInsideTheEnds() {
        val mark = layoutSlope(-0.04f, 0.08f, 300f)
        assertTrue(mark.lowX >= 28f)
        assertTrue(mark.highX <= 272f)
        assertTrue(mark.highX - mark.lowX >= 8f)
        assertTrue(mark.zeroX > mark.lowX)
        assertTrue(mark.zeroX < mark.highX)
    }

    @Test
    fun rangeHidesTheThirdMonth() {
        assertEquals(7, detailRangeCount("1 wk", 28))
        assertEquals(28, detailRangeCount("1 mo", 28))
        assertEquals(4, detailRangeCount("1 mo", 4))
    }
}
