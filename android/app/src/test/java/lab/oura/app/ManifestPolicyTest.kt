package lab.oura.app

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ManifestPolicyTest {
    @Test
    fun manifestHasNoNetworkAndDisablesBackup() {
        val text = File("src/main/AndroidManifest.xml").readText()
        assertFalse(text.contains("INTERNET"))
        assertFalse(text.contains("uses-permission"))
        assertTrue(text.contains("allowBackup=\"false\""))
        assertTrue(text.contains("dataExtractionRules"))
    }

    @Test
    fun extractionRulesExcludeEveryDomain() {
        val text = File("src/main/res/xml/data_extraction_rules.xml").readText()
        listOf("root", "file", "database", "sharedpref", "external").forEach { domain ->
            assertTrue(text.contains("domain=\"$domain\""))
        }
    }
}
