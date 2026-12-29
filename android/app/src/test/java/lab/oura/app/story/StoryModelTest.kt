package lab.oura.app.story

import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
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
        assertEquals("80% interval bars", StoryFormat.interval(80))
        assertEquals("Interval bars", StoryFormat.interval(null))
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
}
