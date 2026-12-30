package lab.oura.app

import java.io.File
import lab.oura.app.snapshot.parseConsent
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.snapshot.parseStatus
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SnapshotParseTest {
    private val fixtures = File("../../tests/fixtures/api")

    @Test
    fun everyFixtureParses() {
        val files = fixtures.listFiles { file -> file.extension == "json" }.orEmpty()
        assertTrue(files.isNotEmpty())
        files.forEach { file ->
            val text = file.readText()
            when {
                file.name.startsWith("status") -> parseStatus(text)
                file.name.startsWith("consent") -> parseConsent(text)
                else -> parseSnapshot(text)
            }
        }
    }

    @Test
    fun theNightVitalsDomainParsesAndAnOlderSnapshotWithoutItStillDoes() {
        val vitals = parseSnapshot(File(fixtures, "normal_day.json").readText()).domains.nightVitals!!
        assertEquals("night_vitals", vitals.id)
        assertEquals(28, vitals.days.size)
        assertEquals(28, vitals.averageHrvMs.size)
        assertEquals(300, vitals.overnightStepS)
        assertEquals(14, vitals.overnightHrBpm.count { it != null })
        assertTrue(vitals.hrvBaseLow!! < vitals.hrvBaseHigh!!)
        val older = """
            {"schema_version":"1","meta":{"quiet":false},"verdict":{"line":"Line."},"blocks":[],
             "domains":{"sleep":{"id":"sleep","n":1,"days":["2024-06-01"],"total_sleep_min":[400]}}}
        """.trimIndent()
        val domains = parseSnapshot(older).domains
        assertEquals(null, domains.nightVitals)
        assertEquals(1, domains.sleep!!.days.size)
    }

    @Test
    fun unknownKeysAreIgnored() {
        val text = """
            {"schema_version":"1","stale":false,"meta":{"slot":"weekday_morning","quiet":false,"extra":1},
             "verdict":{"mode":"hold","line":"Line."},"blocks":[],"future":true}
        """.trimIndent()
        val snapshot = parseSnapshot(text)
        assertEquals("1", snapshot.schemaVersion)
        assertEquals("Line.", snapshot.verdict.line)
    }

    @Test
    fun unknownBlockTypeIsSkipped() {
        val text = """
            {"schema_version":"1","meta":{"quiet":false},"verdict":{"line":"Line."},
             "blocks":[{"type":"scatter","id":"weight","n":28,"early":false},
                       {"type":"table","id":"nope","n":1,"early":false}]}
        """.trimIndent()
        val snapshot = parseSnapshot(text)
        assertEquals(listOf("weight"), snapshot.blocks.map { it.id })
    }
}
