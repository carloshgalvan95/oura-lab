package lab.oura.app.story

import java.io.File
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalTime
import lab.oura.app.snapshot.ActivityDomain
import lab.oura.app.snapshot.RestModePeriod
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ActivityModelTest {
    private val fixtures = File("../../tests/fixtures/api")

    private fun storyOf(name: String): ActivityStory =
        activityStory(parseSnapshot(File(fixtures, name).readText()).domains.activity)!!

    private fun domain(
        days: List<String>,
        steps: List<Int?>,
        stress: List<Float?> = emptyList(),
        labels: List<String?> = emptyList(),
    ): ActivityDomain = ActivityDomain(
        n = steps.count { it != null },
        days = days,
        stepCount = steps,
        stressMin = stress,
        recoveryMin = stress.map { it?.let { value -> value + 30f } },
        stressSummary = labels,
    )

    @Test
    fun everyFixtureWithAnActivityDomainParsesIntoContiguousDays() {
        val names = fixtures.listFiles { f -> f.extension == "json" }!!.map { it.name }.sorted()
        var parsed = 0
        for (name in names) {
            val domain = parseSnapshot(File(fixtures, name).readText()).domains.activity ?: continue
            val story = activityStory(domain)!!
            assertEquals(name, domain.days.size, story.days.size)
            assertTrue(name, story.days.zipWithNext().all { (a, b) -> b.date == a.date.plusDays(1) })
            parsed++
        }
        assertTrue("no fixture carries an activity domain", parsed >= 10)
    }

    @Test
    fun theLatestDayOfTheFixtureIsPartialAndLeftOutOfTheCompleteDays() {
        val story = storyOf("normal_day.json")
        val latest = story.latest!!
        assertEquals(LocalDate.of(2024, 6, 28), latest.date)
        assertTrue(latest.partial)
        assertEquals(2300, latest.steps)
        assertEquals(27, story.completeDays.size)
        assertEquals(LocalDate.of(2024, 6, 27), story.completeDays.last().date)
        assertFalse(story.days.first().partial)
    }

    @Test
    fun aDayKeepsItsFiguresAndAMissingFigureStaysNull() {
        val first = storyOf("normal_day.json").days.first()
        assertEquals(10842, first.steps)
        assertEquals(501, first.activeKcal)
        assertEquals(2281, first.totalKcal)
        assertEquals(8137, first.walkingM)
        assertEquals(342.8f, first.lowMin!!, 0f)
        assertEquals(43.4f + 342.8f + 8.1f, first.activeMin!!, 0.01f)
        assertNull("only the latest 14 days carry a curve", first.curve)
        val sparse = storyOf("detail_sparse.json")
        assertTrue(sparse.days.all { it.stressMin == null && it.stress == null && it.resilience == null && it.curve == null })
    }

    @Test
    fun theStressDayIsTheLatestSummaryOnTheDayInProgressAndNullOnAGapDay() {
        val story = storyOf("normal_day.json")
        val latestStress = story.latestStress!!
        assertEquals(LocalDate.of(2024, 6, 27), latestStress.date)
        assertEquals(latestStress, story.stressDayFor(null))
        assertEquals("the day in progress has no summary yet", latestStress, story.stressDayFor(LocalDate.of(2024, 6, 28)))
        assertEquals("a day after the last day reads the latest summary", latestStress, story.stressDayFor(LocalDate.of(2024, 6, 29)))
        assertNull("a finished day with no summary is no reading", story.stressDayFor(LocalDate.of(2024, 6, 26)))
        assertEquals(LocalDate.of(2024, 6, 24), story.stressDayFor(LocalDate.of(2024, 6, 24))!!.date)
        assertNull("a day before the window", story.stressDayFor(LocalDate.of(2024, 5, 1)))
    }

    @Test
    fun theOuraLabelsAndResilienceLevelsAreTheWordsOuraGives() {
        val story = storyOf("normal_day.json")
        assertTrue(story.hasStress && story.hasResilience)
        assertEquals(StressLabel.Normal, story.days.first().stress)
        assertEquals(StressLabel.Stressful, story.days[2].stress)
        assertEquals(ResilienceLevel.Adequate, story.days.first().resilience)
        assertEquals("Stressful", StressLabel.Stressful.word)
        assertNull(StressLabel.of("calm"))
        assertNull(ResilienceLevel.of("great"))
    }

    @Test
    fun anUnknownLabelIsNullAndNeverARating() {
        val story = activityStory(
            domain(listOf("2024-06-01", "2024-06-02"), listOf(5000, 6000), listOf(60f, 70f), listOf("restored", "wonderful")),
        )!!
        assertEquals(StressLabel.Restored, story.days[0].stress)
        assertNull(story.days[1].stress)
        assertEquals(2, story.stressN)
        assertEquals(StressLabelCounts(restored = 1, normal = 0, stressful = 0), stressLabelCounts(story.days))
    }

    @Test
    fun restModeDaysCoverTheirPeriodAndAnOpenPeriodRunsOn() {
        val story = storyOf("normal_day.json")
        assertTrue(story.hasRest)
        assertTrue(story.inRest(LocalDate.of(2024, 6, 12)))
        assertTrue(story.inRest(LocalDate.of(2024, 6, 14)))
        assertFalse(story.inRest(LocalDate.of(2024, 6, 15)))
        val open = RestPeriod(LocalDate.of(2024, 6, 20), null)
        assertTrue(open.covers(LocalDate.of(2024, 6, 28)))
        assertFalse(open.covers(LocalDate.of(2024, 6, 19)))
        assertFalse(storyOf("detail_sparse.json").hasRest)
    }

    @Test
    fun aPeriodThatEndsBeforeItStartsIsDropped() {
        val base = domain(listOf("2024-06-01", "2024-06-02"), listOf(5000, 6000))
        val story = activityStory(
            base.copy(restModePeriods = listOf(RestModePeriod("2024-06-02", "2024-06-01"), RestModePeriod("2024-06-01", null))),
        )!!
        assertEquals(1, story.rest.size)
        assertNull(story.rest.single().end)
    }

    @Test
    fun aDayCurveHoldsFiveMinuteStepsFromFourInTheMorning() {
        val story = storyOf("normal_day.json")
        val curved = story.days.filter { it.curve != null }
        assertEquals(14, curved.size)
        val curve = story.dayOn(LocalDate.of(2024, 6, 27))!!.curve!!
        assertEquals(288, curve.classes.size)
        assertEquals(LocalTime.of(4, 0), curve.clockAt(0))
        assertEquals(LocalTime.of(3, 55), curve.clockAt(287))
        assertTrue(curve.hasWear)
        assertTrue(story.hasCurves)
        assertEquals(150, story.latest!!.curve!!.classes.size)
        assertFalse(storyOf("detail_sparse.json").hasCurves)
    }

    @Test
    fun aCurveWithAnUnknownClassIsNotDrawn() {
        val base = domain(listOf("2024-06-01"), listOf(5000))
        val bad = activityStory(base.copy(class5Min = listOf("0123x5")))!!
        assertNull(bad.days.single().curve)
        val good = activityStory(base.copy(class5Min = listOf("012345")))!!
        assertEquals(listOf(0, 1, 2, 3, 4, 5), good.days.single().curve!!.classes)
        assertEquals("not worn", classWord(0))
        assertEquals("high", classWord(5))
    }

    @Test
    fun aCurveOfNoWearHasNoWear() {
        val base = domain(listOf("2024-06-01"), listOf(5000))
        val story = activityStory(base.copy(class5Min = listOf("0000")))!!
        assertFalse(story.days.single().curve!!.hasWear)
        assertFalse(story.hasCurves)
    }

    @Test
    fun theWeekdayPatternMeansEachWeekdayWithItsN() {
        val monday = LocalDate.of(2024, 6, 3)
        val points = listOf(
            monday to 1000f,
            monday.plusDays(7) to 3000f,
            monday.plusDays(1) to 500f,
            monday.plusDays(8) to null,
            monday.plusDays(2) to null,
        )
        val pattern = weekdayPattern(points)
        assertEquals(DayOfWeek.entries, pattern.map { it.weekday })
        assertEquals(2000f, pattern[0].mean!!, 0f)
        assertEquals(2, pattern[0].n)
        assertEquals(500f, pattern[1].mean!!, 0f)
        assertEquals(1, pattern[1].n)
        assertNull("a weekday with no value has no mean", pattern[2].mean)
        assertEquals(0, pattern[2].n)
        assertNull(pattern[6].mean)
    }

    @Test
    fun theFlagsFollowTheSnapshotAndTheFourteenDayRule() {
        assertFalse(storyOf("normal_day.json").early)
        assertTrue(storyOf("early_signal.json").early)
        val few = activityStory(domain(listOf("2024-06-01", "2024-06-02"), listOf(5000, 6000)))!!
        assertTrue("two days are an early signal whatever the flag says", few.early)
    }

    @Test
    fun noStepCountMeansNoStory() {
        assertNull(activityStory(null))
        assertNull(activityStory(ActivityDomain()))
        assertNull(activityStory(domain(listOf("2024-06-01"), listOf(null))))
    }

    @Test
    fun theFeedIsNotEmptyWithActivityAloneAndKeepsOlderSnapshotsWorking() {
        val snapshot = parseSnapshot(File(fixtures, "normal_day.json").readText())
        val feed = StoryBuilder.from(snapshot)
        assertNotNull(feed.activity)
        val alone = feed.copy(recovery = null, weight = null, balance = null, sleep = null, vitals = null, heart = null)
        assertFalse(alone.isEmpty)
        assertTrue(alone.copy(activity = null).isEmpty)
        val older = parseSnapshot(
            """{"schema_version":"1","meta":{"quiet":false},"verdict":{"line":"Line."},"blocks":[],"domains":{}}""",
        )
        assertNull(StoryBuilder.from(older).activity)
    }

    @Test
    fun theFormatsReadStepsKilometersAndAxes() {
        assertEquals("10,842", ActivityFormat.steps(10842))
        assertEquals("812 steps", ActivityFormat.stepsWithUnit(812))
        assertEquals("501 kcal", ActivityFormat.kcal(501))
        assertEquals("8.1 km", ActivityFormat.km(8137))
        assertEquals(2_000f, ActivityFormat.stepAxisTop(0f), 0f)
        assertEquals(15_000f, ActivityFormat.stepAxisTop(11766f), 0f)
        assertEquals(60f, ActivityFormat.minuteAxisTop(10f), 0f)
        assertEquals(480f, ActivityFormat.minuteAxisTop(451f), 0f)
        assertEquals("5k", ActivityFormat.stepTick(5000f))
        assertEquals("1h 30m", ActivityFormat.minuteTick(90f))
    }

    @Test
    fun theTitlesStateTheMeansWithTheirDays() {
        assertEquals("Steps averaged 8,000 a day over 12 days", StoryCopy.activityHighlightsTitle(8000f, 12))
        assertEquals("Activity over the last days", StoryCopy.activityHighlightsTitle(null, 0))
        assertEquals("No step readings in this range", StoryCopy.stepsDetailTitle(listOf(null, null)))
        assertEquals("Steps averaged 6,000 a day over 2 days", StoryCopy.stepsDetailTitle(listOf(5000f, null, 7000f)))
        assertEquals("Stress averaged 1h 30m a day against 2h 00m of recovery over 3 days", StoryCopy.stressHighlightsTitle(90f, 120f, 3))
        assertEquals("No stress readings in this range", StoryCopy.stressDetailTitle(listOf(null), listOf(60f)))
    }
}
