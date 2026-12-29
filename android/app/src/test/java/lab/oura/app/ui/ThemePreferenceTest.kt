package lab.oura.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ThemePreferenceTest {
    @Test
    fun systemFollowsThePhoneAndTheOthersIgnoreIt() {
        assertTrue(ThemePreference.System.resolveDark(true))
        assertFalse(ThemePreference.System.resolveDark(false))
        assertFalse(ThemePreference.Light.resolveDark(true))
        assertTrue(ThemePreference.Dark.resolveDark(false))
    }

    @Test
    fun anUnknownOrMissingValueFallsBackToSystem() {
        assertEquals(ThemePreference.System, ThemePreference.parse(null))
        assertEquals(ThemePreference.System, ThemePreference.parse("Sepia"))
        ThemePreference.entries.forEach { assertEquals(it, ThemePreference.parse(it.name)) }
    }
}
