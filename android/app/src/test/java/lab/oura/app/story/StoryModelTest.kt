package lab.oura.app.story

import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class StoryModelTest {
    private val fixtures = File("../../tests/fixtures/api")

    private fun feedOf(name: String): Pair<lab.oura.app.snapshot.Snapshot, StoryFeed> {
        val snapshot = parseSnapshot(File(fixtures, name).readText())
        return snapshot to StoryBuilder.from(snapshot)
    }

    @Test
    fun zonesFollowTheHoldBandAtItsEdges() {
        assertEquals(Zone.Recover, ZoneRule.of(0.75f))
        assertEquals(Zone.Hold, ZoneRule.of(0.7499f))
        assertEquals(Zone.Push, ZoneRule.of(-0.50f))
        assertEquals(Zone.Hold, ZoneRule.of(-0.4999f))
        assertEquals(Zone.Hold, ZoneRule.of(0f))
        assertEquals(Zone.Recover, ZoneRule.of(0.3f, low = -0.1f, high = 0.2f))
    }

    @Test
    fun theHoldZoneIsNeverCalledABase() {
        Zone.entries.forEach { assertFalse(it.word.contains("base", ignoreCase = true)) }
    }

    @Test
    fun rollingMeanNeedsEnoughReadingsAndSkipsMissingNights() {
        val mean = rollingMean(listOf(1f, 2f, 3f, null, 5f), window = 3, min = 2)
        assertEquals(listOf(null, 1.5f, 2f, null, 4f), mean)
    }

    @Test
    fun weeklyChangeIsTheLastSevenMinusTheSevenBefore() {
        val values = List(7) { 0f } + List(7) { 1f }
        assertEquals(1f, weeklyChange(values)!!, 1e-6f)
        assertNull(weeklyChange(listOf(1f, 2f, 3f, 4f, 5f)))
    }

    @Test
    fun weeklyChangeIgnoresMissingNightsInsteadOfCountingThemAsZero() {
        val values = listOf<Float?>(0f, null, 0f, 0f, 0f, 0f, 0f, 0f, 1f, null, 1f, 1f, 1f, 1f, 1f, 1f)
        assertEquals(1f, weeklyChange(values)!!, 1e-6f)
    }

    @Test
    fun theSplinePassesThroughEveryKnotAndNeverOvershoots() {
        val xs = listOf(0f, 1f, 2f, 3f)
        val ys = listOf(0f, 1f, 1f, 3f)
        val points = monotoneSpline(xs, ys, perSegment = 8)
        xs.indices.forEach { i ->
            val point = points[if (i == xs.lastIndex) points.lastIndex else i * 8]
            assertEquals(xs[i], point.first, 1e-6f)
            assertEquals(ys[i], point.second, 1e-6f)
        }
        points.zipWithNext().forEach { (a, b) -> assertTrue(b.second >= a.second - 1e-6f) }
        points.filter { it.first in 1f..2f }.forEach { assertEquals(1f, it.second, 1e-6f) }
        assertTrue(points.all { it.second in 0f..3f })
    }

    @Test
    fun theCalendarKeepsEveryDayAndLeavesGapsEmpty() {
        val day = LocalDate.of(2024, 6, 10)
        val nights = listOf(
            Night(day, 0.9f, Zone.Recover, 5f),
            Night(day.plusDays(2), null, null, 3f),
            Night(day.plusDays(3), -0.7f, Zone.Push, null),
        )
        val cells = calendarCells(nights, days = 5)
        assertEquals(5, cells.size)
        assertEquals(day.minusDays(1), cells.first().first)
        assertEquals(day.plusDays(3), cells.last().first)
        assertNull(cells[0].second)
        assertEquals(Zone.Recover, cells[1].second?.zone)
        assertNull(cells[2].second)
        assertNull(cells[3].second)
        assertEquals(Zone.Push, cells[4].second?.zone)
    }

    @Test
    fun theSevenNightMeanLeavesOutTheEighthDayBack() {
        val last = LocalDate.of(2024, 6, 20)
        val nights = (0..7).map { Night(last.minusDays(it.toLong()), if (it == 7) 100f else 1f, Zone.Hold, null) }
        assertEquals(1f, sevenNightMean(nights, last)!!, 1e-6f)
        assertNull(sevenNightMean(emptyList(), last))
    }

    @Test
    fun theBalanceWeekHasSevenDaysAndKeepsAMissingDayMissing() {
        val last = LocalDate.of(2024, 6, 20)
        val nights = listOf(Night(last, 0f, Zone.Hold, 12f), Night(last.minusDays(2), 0f, Zone.Hold, null))
        val week = balanceWeek(nights, last)
        assertEquals(7, week.size)
        assertEquals(12f, week.last().second)
        assertNull(week[4].second)
        assertNull(week[0].second)
    }

    @Test
    fun theMinusSignIsTheMathematicalOneAndZeroHasNoSign() {
        assertEquals("\u22120.50", StoryFormat.signed(-0.5f, 2))
        assertEquals("+1.23", StoryFormat.signed(1.234f, 2))
        assertEquals("0.00", StoryFormat.signed(-0.004f, 2))
        assertEquals("\u221212 min", StoryFormat.minutes(-12f))
        assertEquals("71.20 kg", StoryFormat.kg(71.2f))
        assertEquals("+0.03 kg / wk", StoryFormat.weeklyKg(0.028f))
        val words = listOf(StoryFormat.signed(-1f, 1), StoryFormat.minutes(4f), StoryFormat.interval(80))
        assertEquals("80% interval bars \u00B7 effect in index units", StoryFormat.interval(80))
        assertEquals("Interval bars \u00B7 effect in index units", StoryFormat.interval(null))
        words.forEach { assertFalse(it.contains('\u2014') || it.contains('\u2013') || it.contains('-')) }
    }

    @Test
    fun theSyncStampIsReadInTheGivenZone() {
        val instant = Instant.parse("2024-06-28T23:30:00Z")
        assertEquals("Jun 28, 23:30", StoryFormat.stamp(instant, ZoneOffset.UTC))
        assertEquals("Jun 29, 01:30", StoryFormat.stamp(instant, ZoneOffset.ofHours(2)))
    }

    @Test
    fun theNormalFixtureBuildsEveryStoryFromItsBlocks() {
        val (_, feed) = feedOf("normal_day.json")
        val recovery = assertNotNull(feed.recovery).let { feed.recovery!! }
        assertEquals(28, recovery.nights.size)
        recovery.nights.forEach { night ->
            night.index?.let { assertEquals(ZoneRule.of(it), night.zone) }
        }
        assertEquals(recovery.nights.count { it.index != null }, recovery.zoneShare().total)
        assertEquals(0.028f, feed.weight!!.weeklySlope!!, 1e-6f)
        assertEquals("habit-a", feed.associations!!.rows.first { it.label == "habit-a" }.label)
        assertTrue(feed.associations!!.early)
        assertTrue(feed.lags!!.rows.all { row -> row.stones.map { it.lag } == listOf(0, 1, 2) })
    }

    @Test
    fun aSmallSampleIsAnEarlySignalEvenWhenTheSnapshotDoesNotSayIt() {
        assertTrue(StoryBuilder.from(parseSnapshot(File(fixtures, "early_signal.json").readText())).let { feed ->
            listOfNotNull(feed.recovery?.early, feed.associations?.early, feed.lags?.early).any { it }
        })
        assertEquals(5, EARLY_BELOW_N)
    }

    @Test
    fun aBriefIsStaleWhenTheSnapshotSaysSoOrAfterThirtyHours() {
        val (snapshot, built) = feedOf("normal_day.json")
        val generated = Instant.parse("2024-06-28T06:00:00Z")
        val feed = built.copy(generatedAt = generated)
        assertFalse(freshnessOf(snapshot, feed, generated.plusSeconds(29 * 3600)).stale)
        assertTrue(freshnessOf(snapshot, feed, generated.plusSeconds(31 * 3600)).stale)
        val (stale, staleFeed) = feedOf("stale_snapshot.json")
        assertTrue(freshnessOf(stale, staleFeed, Instant.now()).stale)
    }

    @Test
    fun theFeatureLabelsAreWordsAndKeepSyntheticHabitNames() {
        assertEquals("Sleep latency", featureLabel("lat_min"))
        assertEquals("Some Key", featureLabel("some_key"))
        assertEquals("habit-a", featureLabel("habit-a"))
        assertEquals("", featureLabel("  "))
    }

    @Test
    fun theTitlesStateAnAssociationAndNeverACause() {
        val (_, feed) = feedOf("normal_day.json")
        val titles = listOf(
            StoryCopy.associationsTitle(feed.associations!!),
            StoryCopy.lagsTitle(feed.lags!!),
            StoryCopy.weightTitle(feed.weight!!),
            StoryCopy.balanceTitle(feed.balance!!),
        )
        titles.forEach { title ->
            listOf("because", "causes", "caused", "due to").forEach { assertFalse("$title / $it", title.contains(it, ignoreCase = true)) }
        }
        assertTrue(titles[0].contains("is associated with"))
        assertEquals("An association, not a cause.", ASSOCIATION_NOTE)
    }

    private fun night(day: Int, index: Float?) = Night(
        LocalDate.of(2024, 6, day), index, index?.let { ZoneRule.of(it) }, null,
    )

    private fun storyOf(vararg nights: Night) = RecoveryStory(
        nights = nights.toList(),
        holdLow = ZoneRule.HoldLow,
        holdHigh = ZoneRule.HoldHigh,
        latest = nights.lastOrNull { it.index != null },
        n = nights.count { it.index != null },
        early = false,
        weeklyChange = null,
        verdict = "",
    )

    @Test
    fun theRecoveryDomainIsTheFloorUntilAReadingExceedsIt() {
        assertEquals(-1.35f to 1.15f, recoveryDomain(listOf(0.2f, -1.0f, 0.9f, null)))
        assertEquals(-1.35f to 1.15f, recoveryDomain(emptyList()))
        val (low, high) = recoveryDomain(listOf(-2.0f, 1.6f))
        assertEquals(-2.1f, low, 1e-6f)
        assertEquals(1.7f, high, 1e-6f)
        assertEquals(-1.35f to 1.15f, recoveryDomain(listOf(-1.35f, 1.15f)))
    }

    @Test
    fun aDayOutsideTheWindowFallsBackToTheLatestNight() {
        val window = (22..28).map { LocalDate.of(2024, 6, it) }
        val latest = LocalDate.of(2024, 6, 28)
        assertEquals(LocalDate.of(2024, 6, 24), resolveDay(LocalDate.of(2024, 6, 24), window, latest))
        assertEquals(latest, resolveDay(LocalDate.of(2024, 6, 10), window, latest))
        assertEquals(latest, resolveDay(null, window, latest))
        assertEquals(LocalDate.of(2024, 6, 28), resolveDay(null, window, LocalDate.of(2024, 5, 1)))
        assertNull(resolveDay(null, emptyList(), null))
    }

    @Test
    fun aNightOnADateIsItsOwnReadingAndNeverTheLatestOne() {
        val story = storyOf(night(1, 0.1f), night(2, null), night(3, -0.8f))
        assertEquals(-0.8f, story.nightOn(null)!!.index!!, 1e-6f)
        assertEquals(0.1f, story.nightOn(LocalDate.of(2024, 6, 1))!!.index!!, 1e-6f)
        assertNull(story.nightOn(LocalDate.of(2024, 6, 2))!!.index)
        assertNull(story.nightOn(LocalDate.of(2024, 6, 9)))
    }

    @Test
    fun theWeekMeansSplitTheLastFourteenReadingsInTwoSevens() {
        val values = List(7) { 0f } + List(7) { 1f }
        val means = weekMeans(values)!!
        assertEquals(1f, means.recent, 1e-6f)
        assertEquals(0f, means.before, 1e-6f)
        assertEquals(7 to 7, means.nRecent to means.nBefore)
        assertEquals(1f, means.change, 1e-6f)
        assertNull(weekMeans(listOf(1f, 2f, 3f, 4f, 5f)))
    }

    @Test
    fun theBalanceSplitCountsEachSideAndSkipsMissingNights() {
        val split = balanceSplit(listOf(10f, -4f, 0f, null, 6f))
        assertEquals(2, split.positive)
        assertEquals(1, split.negative)
        assertEquals(1, split.even)
        assertEquals(4, split.total)
        assertEquals(3f, split.mean!!, 1e-6f)
        assertNull(balanceSplit(listOf(null, null)).mean)
    }

    @Test
    fun theBalanceExtentIsWholeMinutesWithAFloorOfOne() {
        assertEquals(23f, balanceExtent(listOf(22.4f, -10f, null)), 0f)
        assertEquals(1f, balanceExtent(listOf(0.2f, -0.4f)), 0f)
        assertEquals(1f, balanceExtent(emptyList()), 0f)
    }

    @Test
    fun theValueRangeIsTheLowestAndHighestReading() {
        assertEquals(ValueRange(70.1f, 71.0f, 3), valueRange(listOf(70.5f, null, 70.1f, 71.0f)))
        assertNull(valueRange(listOf(null, null)))
    }

    @Test
    fun theZonePositionNamesTheDistanceFromTheHoldBand() {
        assertEquals("inside the hold band", StoryFormat.zonePosition(0.1f, -0.5f, 0.75f))
        assertEquals("0.35 below the hold band", StoryFormat.zonePosition(-0.85f, -0.5f, 0.75f))
        assertEquals("0.25 above the hold band", StoryFormat.zonePosition(1.0f, -0.5f, 0.75f))
    }

    @Test
    fun anAssociationReadingCarriesTheEstimateAndTheSplitWhenKnown() {
        assertEquals("+0.90 \u00B7 n 6\u00B77", StoryFormat.associationReading(0.9f, 13, 6, 7))
        assertEquals("\u22120.15 \u00B7 n 4", StoryFormat.associationReading(-0.15f, 4, 0, 0))
        assertEquals("n 20", StoryFormat.nSplit(20, 0, 11))
    }

    @Test
    fun theForestRowsKeepTheWithAndWithoutCounts() {
        val (_, feed) = feedOf("normal_day.json")
        val row = feed.associations!!.rows.first { it.label == "habit-c" }
        assertEquals(6 to 7, row.nWith to row.nWithout)
        assertEquals(13, row.n)
    }

    @Test
    fun weekdayLabelsUseTwoLettersSoNoTwoDaysShareOne() {
        val week = (24..30).map { StoryFormat.dayShort(LocalDate.of(2024, 6, it)) }
        assertEquals(listOf("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"), week)
        assertEquals(7, week.toSet().size)
        assertEquals("Mon 24", StoryFormat.dayAndDate(LocalDate.of(2024, 6, 24)))
        assertEquals("Mon Jun 24", StoryFormat.fullDay(LocalDate.of(2024, 6, 24)))
    }

    @Test
    fun theDetailKickerCountsTheNightsOfTheRange() {
        assertEquals("Latest night \u00B7 last 7 nights \u00B7 n 7", StoryCopy.detailKicker("Latest night", 7, 7))
        assertEquals("Mon Jun 24 \u00B7 last 28 nights \u00B7 n 26", StoryCopy.detailKicker("Mon Jun 24", 28, 26))
    }

    @Test
    fun theDetailTitlesCountNightsStrictlyFromTheRange() {
        assertEquals("9 of 28 nights in the push zone", StoryCopy.recoveryDetailTitle(ZoneShare(2, 17, 9), Zone.Push))
        assertEquals("No nights with a reading in this range", StoryCopy.recoveryDetailTitle(ZoneShare(0, 0, 0), Zone.Push))
        assertEquals(
            "12 of 28 nights ended with recovery ahead of stress",
            StoryCopy.balanceDetailTitle(BalanceSplit(12, 14, 2, -1f)),
        )
    }

    @Test
    fun axisTicksRunFromTheLowToTheHighInEvenSteps() {
        assertEquals(listOf(60f, 61f, 62f), axisTicks(60f, 62f))
        assertEquals(listOf(0f, 5f, 10f, 15f, 20f), axisTicks(0f, 20f, 5).map { it })
    }

    @Test
    fun theWeightDomainPadsTheRangeAndNeverCollapses() {
        val (low, high) = weightDomain(listOf(70f, null, 72f))!!
        assertEquals(69.7f, low, 0.001f)
        assertEquals(72.3f, high, 0.001f)
        val (flatLow, flatHigh) = weightDomain(listOf(70f, 70f))!!
        assertEquals(0.04f, flatHigh - flatLow, 0.0001f)
        assertNull(weightDomain(listOf(null, null)))
    }

    @Test
    fun aBalanceTickIsBareAtZeroAndSignedOtherwise() {
        assertEquals("0", StoryFormat.balanceTick(0f))
        assertEquals("+23 min", StoryFormat.balanceTick(23f))
        assertEquals("\u2212" + "23 min", StoryFormat.balanceTick(-23f))
    }

    @Test
    fun theBalanceStripWritesWholeMinutesAndItsScale() {
        assertEquals("+1m", StoryFormat.balanceBarLabel(1f))
        assertEquals("0m", StoryFormat.balanceBarLabel(0f))
        assertEquals("\u221212m", StoryFormat.balanceBarLabel(-12.4f))
        assertEquals("Bars scale to 23 min each way", StoryFormat.balanceScale(23f))
    }

    private fun withBlockId(from: String, to: String): Snapshot {
        val text = File(fixtures, "normal_day.json").readText()
        val marker = "\"id\": \"$from\""
        assertTrue("the fixture has no block $from", text.contains(marker))
        return parseSnapshot(text.replace(marker, "\"id\": \"$to\""))
    }

    @Test
    fun recoveryIsTheLineBlockNamedFatigueAndNothingElse() {
        assertNotNull(StoryBuilder.from(withBlockId("stress_balance", "stress_balance")).recovery)
        val renamed = StoryBuilder.from(withBlockId("fatigue", "other_index"))
        assertNull("a line block with another id must not become Recovery", renamed.recovery)
    }

    @Test
    fun balanceIsTheColumnsBlockNamedStressBalanceAndNothingElse() {
        assertNotNull(StoryBuilder.from(withBlockId("fatigue", "fatigue")).balance)
        val renamed = StoryBuilder.from(withBlockId("stress_balance", "other_columns"))
        assertNull("a columns block with another id must not become Balance", renamed.balance)
    }
}
