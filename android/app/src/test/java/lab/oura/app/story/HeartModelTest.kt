package lab.oura.app.story

import java.io.File
import java.time.LocalDate
import lab.oura.app.snapshot.HeartDomain
import lab.oura.app.snapshot.parseSnapshot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class HeartModelTest {
    private val fixtures = File("../../tests/fixtures/api")

    private fun storyOf(name: String): HeartStory =
        heartStory(parseSnapshot(File(fixtures, name).readText()).domains.heart)!!

    @Test
    fun everyFixtureWithAHeartDomainParsesIntoContiguousDays() {
        val names = fixtures.listFiles { f -> f.extension == "json" }!!.map { it.name }.sorted()
        var parsed = 0
        for (name in names) {
            val domain = parseSnapshot(File(fixtures, name).readText()).domains.heart ?: continue
            val story = heartStory(domain)!!
            assertEquals(name, domain.days.size, story.days.size)
            assertTrue(name, story.days.zipWithNext().all { (a, b) -> b.date == a.date.plusDays(1) })
            parsed++
        }
        assertTrue("no fixture carries a heart domain", parsed >= 10)
    }

    @Test
    fun aMissingRangeStaysMissingAndTheWeekCountsWorkoutMinutes() {
        val story = storyOf("normal_day.json")
        assertNotNull(story.latest)
        assertTrue(story.hasWorkouts)
        assertTrue(story.weekMinutes(story.days.last().date) > 0f)
        assertTrue(story.minutesByActivity().isNotEmpty())
        assertNotNull(story.relaxationBefore(story.days.last().date))
    }

    @Test
    fun aSparseHeartDomainHasNoWorkouts() {
        val story = storyOf("detail_sparse.json")
        assertFalse(story.hasWorkouts)
        assertFalse(story.hasSessions)
        assertTrue(story.days.any { it.avgAwakeBpm != null })
    }

    @Test
    fun noHeartDomainMeansNoStory() {
        assertNull(heartStory(null))
        assertNull(heartStory(HeartDomain()))
    }

    @Test
    fun theFeedKeepsOlderSnapshotsWorking() {
        val older = parseSnapshot(
            """{"schema_version":"1","meta":{"quiet":false},"verdict":{"line":"Line."},"blocks":[],"domains":{}}""",
        )
        assertNull(StoryBuilder.from(older).heart)
        val feed = StoryBuilder.from(parseSnapshot(File(fixtures, "normal_day.json").readText()))
        assertNotNull(feed.heart)
        val alone = feed.copy(
            recovery = null, weight = null, balance = null, sleep = null, vitals = null, activity = null,
        )
        assertFalse(alone.isEmpty)
        assertTrue(alone.copy(heart = null).isEmpty)
        assertEquals(LocalDate.of(2024, 6, 28), feed.heart!!.days.last().date)
    }
}
