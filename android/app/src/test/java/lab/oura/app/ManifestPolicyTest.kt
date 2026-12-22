package lab.oura.app

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ManifestPolicyTest {
    private val manifest = File("src/main/AndroidManifest.xml").readText()

    @Test
    fun manifestAsksOnlyForInternetAndDisablesBackup() {
        val permissions = Regex("<uses-permission[^>]*android:name=\"([^\"]+)\"")
            .findAll(manifest)
            .map { it.groupValues[1] }
            .toList()
        assertEquals(listOf("android.permission.INTERNET"), permissions)
        assertTrue(manifest.contains("allowBackup=\"false\""))
        assertTrue(manifest.contains("dataExtractionRules"))
        assertFalse(manifest.contains("usesCleartextTraffic"))
    }

    @Test
    fun mainActivityOwnsBothCallbackLinksAndReusesItsTask() {
        assertTrue(manifest.contains("android:launchMode=\"singleTask\""))
        listOf("auth", "oura").forEach { prefix ->
            assertTrue(manifest.contains("android:scheme=\"\${${prefix}Scheme}\""))
            assertTrue(manifest.contains("android:host=\"\${${prefix}Host}\""))
            assertTrue(manifest.contains("android:path=\"\${${prefix}Path}\""))
        }
        assertEquals(
            3,
            Regex("<intent-filter>").findAll(manifest).count(),
        )
    }

    @Test
    fun extractionRulesExcludeEveryDomain() {
        val text = File("src/main/res/xml/data_extraction_rules.xml").readText()
        listOf("root", "file", "database", "sharedpref", "external").forEach { domain ->
            assertTrue(text.contains("domain=\"$domain\""))
        }
    }

    @Test
    fun backupRulesExcludeEveryDomain() {
        val text = File("src/main/res/xml/backup_rules.xml").readText()
        listOf("root", "file", "database", "sharedpref", "external").forEach { domain ->
            assertTrue(text.contains("domain=\"$domain\""))
        }
    }
}
