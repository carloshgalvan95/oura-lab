package lab.oura.app.story

import java.io.File
import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.ZoneOffset
import lab.oura.app.snapshot.SnapshotDomains
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SleepModelTest {
    private val fixtures = File("../../tests/fixtures/api")

    private fun storyOf(name: String): SleepStory {
        val snapshot = parseSnapshot(File(fixtures, name).readText())
        return sleepStory(snapshot.domains.sleep)!!
    }

    private fun night(day: Int, total: Float?, bedHour: Int = 23, bedMinute: Int = 0): SleepNight {
        val bed = OffsetDateTime.of(2024, 6, day, bedHour, bedMinute, 0, 0, ZoneOffset.ofHours(2))
        return SleepNight(
            date = LocalDate.of(2024, 6, day), totalMin = total, bedStart = bed, bedEnd = bed.plusHours(8),
            latencyMin = null, efficiencyPct = null, deepMin = null, lightMin = null, remMin = null, awakeMin = null,
            napCount = null, napMin = null, windowStartMin = null, windowEndMin = null, phases = null,
        )
    }

    @Test
    fun everyFixtureWithASleepDomainParsesIntoAlignedNights() {
        val names = fixtures.listFiles { f -> f.extension == "json" }!!.map { it.name }.sorted()
        var parsed = 0
        for (name in names) {
            val domain = parseSnapshot(File(fixtures, name).readText()).domains.sleep ?: continue
            val story = sleepStory(domain)!!
            assertEquals(name, domain.days.size, story.nights.size)
            assertTrue(name, story.nights.zipWithNext().all { (a, b) -> a.date < b.date })
            parsed++
        }
        assertTrue("no fixture carries a sleep domain", parsed >= 10)
    }

    @Test
    fun theFirstNightKeepsItsFiguresAndItsOwnUtcOffset() {
        val story = storyOf("normal_day.json")
        val first = story.nights.first()
        assertEquals(LocalDate.of(2024, 6, 1), first.date)
        assertEquals(375f, first.totalMin!!, 0f)
        assertEquals(ZoneOffset.ofHours(2), first.bedStart!!.offset)
        assertEquals(LocalTime.of(22, 15), first.bedStart!!.toLocalTime())
        assertEquals(LocalTime.of(5, 5), first.bedEnd!!.toLocalTime())
        assertEquals(StageMinutes(85f, 145f, 145f, 35f), first.stages)
        assertEquals(28, story.n)
        assertFalse(story.early)
        assertEquals(5, story.stepMin)
    }

    @Test
    fun aShortSnapshotIsAnEarlySignal() {
        val story = storyOf("early_signal.json")
        assertTrue(story.n < 14)
        assertTrue(story.early)
    }

    @Test
    fun aSparseSnapshotKeepsMissingFiguresNullInsteadOfZero() {
        val story = storyOf("detail_sparse.json")
        val last = story.nights.last()
        assertNull(last.efficiencyPct)
        assertNull(last.windowStartMin)
        assertNull(last.phases)
        assertNull(last.clockAt(0, 5)?.takeIf { last.bedStart == null })
    }

    @Test
    fun onlyTheLastNightsCarryAHypnogramInALongSnapshot() {
        val story = storyOf("detail_long_90.json")
        assertEquals(90, story.nights.size)
        assertEquals(28, story.nights.count { it.phases != null })
        assertTrue(story.nights.takeLast(28).all { it.phases != null })
    }

    @Test
    fun aHypnogramDecodesOneStagePerFiveMinuteCode() {
        assertEquals(
            listOf(SleepStage.Deep, SleepStage.Light, SleepStage.Rem, SleepStage.Awake),
            decodeHypnogram("1234"),
        )
        assertEquals(listOf("deep", "light", "REM", "awake"), SleepStage.entries.map { it.word })
    }

    @Test
    fun aStringWithAnyOtherCodeIsNotAHypnogram() {
        assertNull(decodeHypnogram("12x4"))
        assertNull(decodeHypnogram("1250"))
        assertNull(decodeHypnogram(""))
        assertNull(decodeHypnogram(null))
    }

    @Test
    fun runsGroupNeighboursOfTheSameStage() {
        val runs = stageRuns(decodeHypnogram("11222341")!!)
        assertEquals(
            listOf(
                StageRun(SleepStage.Deep, 0, 2),
                StageRun(SleepStage.Light, 2, 3),
                StageRun(SleepStage.Rem, 5, 1),
                StageRun(SleepStage.Awake, 6, 1),
                StageRun(SleepStage.Deep, 7, 1),
            ),
            runs,
        )
        assertTrue(stageRuns(emptyList()).isEmpty())
    }

    @Test
    fun theClockOfAStepCountsFiveMinutesFromBedtimeAcrossMidnight() {
        val night = night(10, 420f, bedHour = 23, bedMinute = 50)
        assertEquals(LocalTime.of(23, 50), night.clockAt(0, 5))
        assertEquals(LocalTime.of(0, 5), night.clockAt(3, 5))
    }

    @Test
    fun theStageAtAStepPastTheEndIsNull() {
        val night = night(10, 420f).copy(phases = decodeHypnogram("12"))
        assertEquals(SleepStage.Light, night.stageAt(1))
        assertNull(night.stageAt(2))
    }

    @Test
    fun bedtimesAcrossMidnightSitCloseTogether() {
        assertEquals(330, night(10, 400f, 23, 30).bedtimeFromEvening)
        assertEquals(390, night(10, 400f, 0, 30).bedtimeFromEvening)
    }

    @Test
    fun spreadIsTheSampleDeviationAndNeedsThreeValues() {
        assertEquals(60f, spread(listOf(0f, 60f, 120f))!!, 1e-4f)
        assertNull(spread(listOf(0f, 60f)))
    }

    @Test
    fun aWeekOfLongerSleepReadsAsAGainWithItsCounts() {
        val nights = (1..14).map { day -> night(day, if (day <= 7) 420f else 480f, bedMinute = if (day % 2 == 0) 0 else 20) }
        val highlights = sleepHighlights(SleepStory(nights, 14, false, 5))
        val week = highlights.duration!!
        assertEquals(60f, week.change, 1e-4f)
        assertEquals(7, week.nRecent)
        assertEquals(7, week.nBefore)
        assertNotNull(highlights.bedtime)
        assertEquals("+1h 00m", durationChange(week.change))
    }

    @Test
    fun missingNightsAreNotCountedAsZeroInTheWeeks() {
        val nights = (1..14).map { day -> night(day, if (day == 3 || day == 4) null else 480f) }
        val week = sleepHighlights(SleepStory(nights, 12, false, 5)).duration!!
        assertEquals(0f, week.change, 1e-4f)
        assertEquals(5, week.nBefore)
    }

    @Test
    fun tooFewNightsGiveNoWeekComparison() {
        val nights = (1..5).map { night(it, 450f) }
        assertNull(sleepHighlights(SleepStory(nights, 5, true, 5)).duration)
    }

    @Test
    fun theAxisUsesWholeHoursAndCoversEveryNight() {
        assertEquals(listOf(6, 7, 8, 9), sleepAxisHours(listOf(375f, 440f, 490f)))
        assertEquals(listOf(4, 6, 8, 10), sleepAxisHours(listOf(250f, 600f)))
        assertEquals(listOf(7, 8, 9), sleepAxisHours(listOf(450f, 460f)))
        assertEquals(listOf(0, 4, 8), sleepAxisHours(listOf(null, null)))
    }

    @Test
    fun durationsReadAsHoursAndMinutesWithARealMinusSign() {
        assertEquals("7h 12m", durationWords(432.4f))
        assertEquals("45m", durationWords(45f))
        assertEquals("7h 00m", durationWords(420f))
        assertEquals("+17m", durationChange(17f))
        assertEquals("\u22121h 05m", durationChange(-65f))
        assertEquals("0m", durationChange(0.2f))
    }

    @Test
    fun theLatestNightIsTheDefaultAndADateWithoutANightIsNull() {
        val story = storyOf("detail_gaps.json")
        assertEquals(story.nights.last { it.hasReading }, story.nightOn(null))
        assertNull(story.nightOn(LocalDate.of(2023, 1, 1)))
    }

    @Test
    fun theSleepDomainIsTheStoryAndAbsentWithoutIt() {
        val snapshot = parseSnapshot(File(fixtures, "normal_day.json").readText())
        assertEquals(snapshot.domains.sleep!!.days.size, StoryBuilder.from(snapshot).sleep!!.nights.size)
        assertNull(StoryBuilder.from(snapshot.copy(domains = SnapshotDomains())).sleep)
    }
}
