package lab.oura.app.story

import java.io.File
import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.ZoneOffset
import lab.oura.app.snapshot.NightVitalsDomain
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class VitalsModelTest {
    private val fixtures = File("../../tests/fixtures/api")

    private fun storyOf(name: String): VitalsStory =
        vitalsStory(parseSnapshot(File(fixtures, name).readText()).domains.nightVitals)!!

    private fun nights(count: Int, hrv: (Int) -> Float?): List<VitalNight> = (1..count).map { i ->
        VitalNight(
            date = LocalDate.of(2024, 6, 1).plusDays(i - 1L),
            hrv = hrv(i), lowestHr = null, lowestHrAt = null, breath = null, temp = null, tempTrend = null, overnight = null,
        )
    }

    private fun storyOf(count: Int, band: VitalBand? = null, hrv: (Int) -> Float? = { it.toFloat() }): VitalsStory =
        VitalsStory(nights(count, hrv), count, count < 14, band?.let { mapOf(VitalMetric.Hrv to it) }.orEmpty())

    @Test
    fun everyFixtureWithAVitalsDomainParsesIntoAlignedNights() {
        val names = fixtures.listFiles { f -> f.extension == "json" }!!.map { it.name }.sorted()
        var parsed = 0
        for (name in names) {
            val domain = parseSnapshot(File(fixtures, name).readText()).domains.nightVitals ?: continue
            val story = vitalsStory(domain)!!
            assertEquals(name, domain.days.size, story.nights.size)
            assertTrue(name, story.nights.zipWithNext().all { (a, b) -> a.date < b.date })
            parsed++
        }
        assertTrue("no fixture carries a vitals domain", parsed >= 10)
    }

    @Test
    fun theFirstNightKeepsItsFigures() {
        val first = storyOf("normal_day.json").nights.first()
        assertEquals(LocalDate.of(2024, 6, 1), first.date)
        assertEquals(44f, first.hrv!!, 0f)
        assertEquals(51f, first.lowestHr!!, 0f)
        assertEquals(14.7f, first.breath!!, 0f)
        assertEquals(-0.08f, first.temp!!, 0f)
        assertEquals(ZoneOffset.ofHours(2), first.lowestHrAt!!.offset)
        assertEquals(LocalTime.of(1, 50), first.lowestHrClock)
        assertNull("only the latest 14 nights carry a series", first.overnight)
    }

    @Test
    fun theLatestNightsCarryAnOvernightSeriesThatLinesUpWithTheHypnogram() {
        val snapshot = parseSnapshot(File(fixtures, "normal_day.json").readText())
        val vitals = vitalsStory(snapshot.domains.nightVitals)!!
        val sleep = sleepStory(snapshot.domains.sleep)!!
        val night = vitals.latest!!
        val overnight = night.overnight!!
        assertEquals(300, overnight.stepS)
        assertEquals(101, overnight.hr!!.size)
        val sleepNight = sleep.nightOn(night.date)!!
        assertEquals(sleepNight.bedStart, overnight.start)
        val axis = overnightAxis(night, sleepNight, sleep.stepMin)!!
        assertEquals(0L, axis.offsetOf(overnight.start))
        assertEquals(sleepNight.phases!!.size * 5L * 60L, axis.spanS)
        assertEquals(14, vitals.nights.count { it.overnight != null })
    }

    @Test
    fun withoutAHypnogramTheAxisIsTheSpanOfTheSeries() {
        val start = OffsetDateTime.of(2024, 6, 27, 23, 0, 0, 0, ZoneOffset.UTC)
        val night = VitalNight(
            LocalDate.of(2024, 6, 28), 50f, 48f, null, 14f, 0f, null,
            Overnight(start, 300, listOf(50, null, 52), null),
        )
        val axis = overnightAxis(night, null, 5)!!
        assertEquals(start, axis.origin)
        assertEquals(900L, axis.spanS)
        assertNull(overnightAxis(night.copy(overnight = null), null, 5))
    }

    @Test
    fun aNightWithOnlySomeVitalsKeepsTheRestNull() {
        val domain = NightVitalsDomain(
            n = 3,
            days = listOf("2024-06-01", "2024-06-02", "2024-06-03"),
            averageHrvMs = listOf(40f, null, 42f),
            lowestHrBpm = listOf(null, null, 50f),
        )
        val story = vitalsStory(domain)!!
        assertEquals(listOf(40f, null, 42f), story.values(VitalMetric.Hrv))
        assertEquals(listOf(null, null, 50f), story.values(VitalMetric.NightHr))
        assertTrue(story.has(VitalMetric.Hrv))
        assertFalse(story.has(VitalMetric.Breathing))
        assertEquals(listOf(VitalMetric.Hrv, VitalMetric.NightHr), carriedMetrics(story))
        assertNull(story.nightOn(LocalDate.of(2024, 6, 2)))
        assertTrue(story.early)
    }

    @Test
    fun aDomainWithNoReadingIsNoStory() {
        assertNull(vitalsStory(null))
        assertNull(vitalsStory(NightVitalsDomain()))
        assertNull(vitalsStory(NightVitalsDomain(days = listOf("2024-06-01"), averageHrvMs = listOf(null))))
    }

    @Test
    fun aBandNeedsBothEdgesInOrder() {
        val domain = NightVitalsDomain(
            n = 1,
            days = listOf("2024-06-01"),
            averageHrvMs = listOf(40f),
            hrvBaseLow = 38f, hrvBaseHigh = 52f,
            hrBaseLow = 60f, hrBaseHigh = 50f,
            breathBaseLow = 14f,
        )
        val story = vitalsStory(domain)!!
        assertEquals(VitalBand(38f, 52f), story.band(VitalMetric.Hrv))
        assertNull(story.band(VitalMetric.NightHr))
        assertNull(story.band(VitalMetric.Breathing))
        assertNull(story.band(VitalMetric.Temperature))
    }

    @Test
    fun theTrendIsTheLastSevenAgainstTheLastTwentyEight() {
        val trend = vitalTrend(storyOf(28), VitalMetric.Hrv)
        assertEquals(25f, trend.recent!!, 0.001f)
        assertEquals(14.5f, trend.longMean!!, 0.001f)
        assertEquals(7, trend.nRecent)
        assertEquals(28, trend.nLong)
        assertEquals(10.5f, trend.change!!, 0.001f)
        assertFalse(trend.early)
    }

    @Test
    fun aTrendWithFewerThanFourteenNightsIsAnEarlySignal() {
        val trend = vitalTrend(storyOf(13), VitalMetric.Hrv)
        assertTrue(trend.early)
        assertEquals(13, trend.nLong)
        assertFalse(vitalTrend(storyOf(14), VitalMetric.Hrv).early)
    }

    @Test
    fun aMeanNeedsEnoughNightsAndIsNeverFilledWithZero() {
        val sparse = vitalTrend(storyOf(28) { if (it > 26) it.toFloat() else null }, VitalMetric.Hrv)
        assertNull("2 recent nights are too few", sparse.recent)
        assertEquals(2, sparse.nRecent)
        assertNull("2 nights are too few for a 28 night mean", sparse.longMean)
        assertNull(sparse.change)
        assertNull(sparse.position)
        val none = vitalTrend(storyOf(28) { null }, VitalMetric.Hrv)
        assertEquals(0, none.nRecent)
        assertNull(none.recent)
    }

    @Test
    fun theLastWeekIsPlacedAgainstThePersonalRange() {
        val band = VitalBand(10f, 20f)
        assertEquals(BandPosition.Above, vitalTrend(storyOf(28, band), VitalMetric.Hrv).position)
        assertEquals(BandPosition.Inside, vitalTrend(storyOf(28, band) { 15f }, VitalMetric.Hrv).position)
        assertEquals(BandPosition.Below, vitalTrend(storyOf(28, band) { 5f }, VitalMetric.Hrv).position)
        assertNull(vitalTrend(storyOf(28, null), VitalMetric.Hrv).position)
    }

    @Test
    fun valuesAreWrittenWithTheirUnitAndTheRealMinusSign() {
        assertEquals("54 ms", VitalFormat.value(VitalMetric.Hrv, 54.4f))
        assertEquals("51 bpm", VitalFormat.value(VitalMetric.NightHr, 51f))
        assertEquals("14.2 br/min", VitalFormat.value(VitalMetric.Breathing, 14.24f))
        assertEquals("+0.1 \u00B0C", VitalFormat.value(VitalMetric.Temperature, 0.12f))
        assertEquals("\u22120.2 \u00B0C", VitalFormat.value(VitalMetric.Temperature, -0.2f))
        assertEquals("0.0 \u00B0C", VitalFormat.value(VitalMetric.Temperature, 0.004f))
        assertEquals("+0.1 \u00B0C", VitalFormat.value(VitalMetric.Temperature, 0.12f, fine = true))
        assertEquals("0.1 \u00B0C", VitalFormat.amount(VitalMetric.Temperature, -0.12f))
        assertEquals("+0.1 \u00B0C", VitalFormat.axisTick(VitalMetric.Temperature, 0.12f))
        assertEquals("54 ms", VitalFormat.axisTick(VitalMetric.Hrv, 54.4f))
        assertEquals("+3 ms", VitalFormat.change(VitalMetric.Hrv, 3f))
        assertEquals("38 to 52 ms", VitalFormat.band(VitalMetric.Hrv, VitalBand(38f, 52f)))
    }

    @Test
    fun theVerticalDomainHoldsTheValuesAndTheBandAndIsNeverFlat() {
        val (low, high) = vitalDomain(VitalMetric.Hrv, listOf(40f, 60f, null), VitalBand(30f, 70f))
        assertTrue(low < 30f && high > 70f)
        val flat = vitalDomain(VitalMetric.Hrv, listOf(50f, 50f), null)
        assertTrue("a flat series still has a scale", flat.second - flat.first >= 10f)
        assertTrue(50f in flat.first..flat.second)
        assertEquals(0f to 1f, vitalDomain(VitalMetric.Hrv, listOf(null), null))
    }

    @Test
    fun theHighlightsTitleStatesTheChangeWithoutACause() {
        val higher = StoryCopy.vitalsHighlightsTitle(listOf(vitalTrend(storyOf(28), VitalMetric.Hrv)))
        assertEquals("HRV ran 11 ms higher than its 28-night mean", higher)
        val lower = StoryCopy.vitalsHighlightsTitle(listOf(vitalTrend(storyOf(28) { 100f - it }, VitalMetric.Hrv)))
        assertEquals("HRV ran 11 ms lower than its 28-night mean", lower)
        val steady = StoryCopy.vitalsHighlightsTitle(listOf(vitalTrend(storyOf(28) { 50f }, VitalMetric.Hrv)))
        assertEquals("HRV has been steady against its 28-night mean", steady)
        assertEquals("Heart and recovery over the last nights", StoryCopy.vitalsHighlightsTitle(emptyList()))
        listOf(higher, lower, steady).forEach { title ->
            assertFalse(title, Regex("caus|because|due to|lead", RegexOption.IGNORE_CASE).containsMatchIn(title))
        }
    }

    @Test
    fun theDetailTitleNamesTheMeanAndTheNightsBehindIt() {
        assertEquals(
            "HRV averaged 2 ms over 3 nights",
            StoryCopy.vitalDetailTitle(VitalMetric.Hrv, listOf(1f, null, 2f, 3f)),
        )
        assertEquals("No Breathing readings in this range", StoryCopy.vitalDetailTitle(VitalMetric.Breathing, listOf(null)))
        assertNotNull(StoryCopy.vitalDetailTitle(VitalMetric.NightHr, listOf(50f)))
    }
}
