package lab.oura.app.auth

import java.security.SecureRandom
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PkceTest {
    @Test
    fun challengeMatchesTheRfc7636Vector() {
        val verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        assertEquals("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM", Pkce.challengeFor(verifier))
    }

    @Test
    fun generatedPairIsUrlSafeUnpaddedAndConsistent() {
        val pkce = Pkce.generate(SecureRandom())
        assertTrue(pkce.verifier.length in 43..128)
        val urlSafe = Regex("[A-Za-z0-9_-]+")
        assertTrue(urlSafe.matches(pkce.verifier))
        assertTrue(urlSafe.matches(pkce.challenge))
        assertEquals(43, pkce.challenge.length)
        assertEquals(Pkce.challengeFor(pkce.verifier), pkce.challenge)
    }

    @Test
    fun everyCallDrawsFreshSecrets() {
        val random = SecureRandom()
        assertNotEquals(Pkce.generate(random).verifier, Pkce.generate(random).verifier)
        assertNotEquals(Pkce.newState(random), Pkce.newState(random))
    }

    @Test
    fun toStringNeverPrintsTheVerifier() {
        val pkce = Pkce.generate()
        assertTrue(!pkce.toString().contains(pkce.verifier))
    }
}
