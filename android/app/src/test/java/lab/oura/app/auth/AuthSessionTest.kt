package lab.oura.app.auth

import java.io.IOException
import lab.oura.app.network.FakeTransport
import lab.oura.app.network.FakeTransport.Companion.reply
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthSessionTest {
    private val config = CognitoConfig(
        domain = "https://example-prefix.auth.example-region.amazoncognito.com",
        clientId = "client-123",
        redirectUri = "ouralab://auth/callback",
    )
    private var now = 1_000L
    private val tokens = InMemoryTokenStorage()
    private val pending = InMemoryPendingAuthStore()

    private fun session(transport: FakeTransport) = AuthSession(
        config = config,
        cognito = CognitoClient(config, transport),
        tokens = tokens,
        pending = pending,
        nowEpochSeconds = { now },
    )

    private fun tokenBody(access: String = "acc-1", refresh: String? = "ref-1", expires: Long = 3600) =
        buildString {
            append("""{"access_token":"$access","id_token":"id-secret","expires_in":$expires,"token_type":"Bearer"""")
            if (refresh != null) append(""","refresh_token":"$refresh"""")
            append("}")
        }

    private fun stateOf(url: String): String = CallbackParser.queryOf(url.substringAfter("?"))["state"]!!

    @Test
    fun exchangeSendsTheVerifierAndStoresOnlyAccessAndRefresh() {
        val transport = FakeTransport.queue(reply(200, tokenBody()))
        val session = session(transport)
        val url = session.beginSignIn()
        val challenge = CallbackParser.queryOf(url.substringAfter("?"))["code_challenge"]!!

        val outcome = session.completeSignIn("ouralab://auth/callback?code=the-code&state=${stateOf(url)}")

        assertEquals(SignInOutcome.SignedIn, outcome)
        val request = transport.requests.single()
        assertEquals("POST", request.method)
        assertEquals("${config.domain}/oauth2/token", request.url)
        assertEquals("application/x-www-form-urlencoded", request.headers["Content-Type"])
        val form = CallbackParser.queryOf(request.body)
        assertEquals("authorization_code", form["grant_type"])
        assertEquals("client-123", form["client_id"])
        assertEquals("the-code", form["code"])
        assertEquals("ouralab://auth/callback", form["redirect_uri"])
        assertEquals(challenge, Pkce.challengeFor(form["code_verifier"]!!))
        assertFalse(form.containsKey("client_secret"))
        assertEquals(StoredTokens("acc-1", "ref-1", 1_000L + 3600), tokens.read())
        assertFalse(tokens.read().toString().contains("id-secret"))
        assertNull(pending.read())
    }

    @Test
    fun aStateThatDoesNotMatchIsRejectedWithoutAnyRequest() {
        val transport = FakeTransport.queue()
        val session = session(transport)
        session.beginSignIn()

        val outcome = session.completeSignIn("ouralab://auth/callback?code=c&state=forged")

        assertEquals(SignInOutcome.Rejected("state_mismatch"), outcome)
        assertTrue(transport.requests.isEmpty())
        assertNull(tokens.read())
        assertNull(pending.read())
    }

    @Test
    fun aCallbackWithNoStartedSignInIsRejected() {
        val outcome = session(FakeTransport.queue()).completeSignIn("ouralab://auth/callback?code=c&state=s")
        assertEquals(SignInOutcome.Rejected("expired"), outcome)
    }

    @Test
    fun aPendingSignInExpiresAfterTenMinutes() {
        val session = session(FakeTransport.queue())
        val url = session.beginSignIn()
        now += 601
        val outcome = session.completeSignIn("ouralab://auth/callback?code=c&state=${stateOf(url)}")
        assertEquals(SignInOutcome.Rejected("expired"), outcome)
    }

    @Test
    fun aDeniedCallbackClearsThePendingSignIn() {
        val session = session(FakeTransport.queue())
        session.beginSignIn()
        val outcome = session.completeSignIn("ouralab://auth/callback?error=access_denied&state=x")
        assertEquals(SignInOutcome.Rejected("access_denied"), outcome)
        assertNull(pending.read())
    }

    @Test
    fun aNetworkFailureKeepsThePendingSignInSoTheLinkCanBeRetried() {
        val session = session(FakeTransport.queue(IOException("down")))
        val url = session.beginSignIn()
        val outcome = session.completeSignIn("ouralab://auth/callback?code=c&state=${stateOf(url)}")
        assertEquals(SignInOutcome.NetworkFailure, outcome)
        assertNotNull(pending.read())
        assertNull(tokens.read())
    }

    @Test
    fun aRejectedGrantStoresNothing() {
        val transport = FakeTransport.queue(reply(400, """{"error":"invalid_grant"}"""))
        val session = session(transport)
        val url = session.beginSignIn()
        val outcome = session.completeSignIn("ouralab://auth/callback?code=c&state=${stateOf(url)}")
        assertEquals(SignInOutcome.Rejected("grant_rejected"), outcome)
        assertNull(tokens.read())
    }

    @Test
    fun aGrantWithoutARefreshTokenIsRefused() {
        val transport = FakeTransport.queue(reply(200, tokenBody(refresh = null)))
        val session = session(transport)
        val url = session.beginSignIn()
        val outcome = session.completeSignIn("ouralab://auth/callback?code=c&state=${stateOf(url)}")
        assertEquals(SignInOutcome.Rejected("no_refresh_token"), outcome)
        assertNull(tokens.read())
    }

    @Test
    fun aFreshTokenIsReturnedWithoutARefresh() {
        tokens.write(StoredTokens("acc-1", "ref-1", now + 3600))
        val transport = FakeTransport.queue()
        assertEquals("acc-1", session(transport).accessToken(forceRefresh = false))
        assertTrue(transport.requests.isEmpty())
    }

    @Test
    fun aTokenNearExpiryIsRefreshedAndTheRefreshTokenIsKept() {
        tokens.write(StoredTokens("acc-old", "ref-1", now + 30))
        val transport = FakeTransport.queue(reply(200, tokenBody(access = "acc-2", refresh = null, expires = 1800)))

        assertEquals("acc-2", session(transport).accessToken(forceRefresh = false))

        val form = CallbackParser.queryOf(transport.requests.single().body)
        assertEquals("refresh_token", form["grant_type"])
        assertEquals("ref-1", form["refresh_token"])
        assertEquals("client-123", form["client_id"])
        assertEquals(StoredTokens("acc-2", "ref-1", now + 1800), tokens.read())
    }

    @Test
    fun aForcedRefreshIgnoresTheExpiry() {
        tokens.write(StoredTokens("acc-old", "ref-1", now + 3600))
        val transport = FakeTransport.queue(reply(200, tokenBody(access = "acc-3")))
        assertEquals("acc-3", session(transport).accessToken(forceRefresh = true))
    }

    @Test
    fun aRejectedRefreshEndsTheSession() {
        tokens.write(StoredTokens("acc-old", "ref-1", now - 5))
        val transport = FakeTransport.queue(reply(400, """{"error":"invalid_grant"}"""))
        assertNull(session(transport).accessToken(forceRefresh = false))
        assertNull(tokens.read())
    }

    @Test
    fun aRefreshThatCannotReachTheProviderKeepsTheSession() {
        tokens.write(StoredTokens("acc-old", "ref-1", now - 5))
        val session = session(FakeTransport.queue(IOException("down")))
        try {
            session.accessToken(forceRefresh = false)
            throw AssertionError("expected an IOException")
        } catch (_: IOException) {
            assertNotNull(tokens.read())
        }
    }

    @Test
    fun noTokensMeansNoSession() {
        assertNull(session(FakeTransport.queue()).accessToken(forceRefresh = false))
        assertFalse(session(FakeTransport.queue()).isSignedIn())
    }

    @Test
    fun signOutRevokesTheRefreshTokenAndClearsEverything() {
        tokens.write(StoredTokens("acc-1", "ref-1", now + 3600))
        pending.write(PendingAuth("v", "s", now))
        val transport = FakeTransport.queue(reply(200))

        session(transport).signOut()

        val request = transport.requests.single()
        assertEquals("${config.domain}/oauth2/revoke", request.url)
        assertEquals(mapOf("token" to "ref-1", "client_id" to "client-123"), CallbackParser.queryOf(request.body))
        assertNull(tokens.read())
        assertNull(pending.read())
    }

    @Test
    fun signOutClearsLocallyEvenWhenRevocationFails() {
        tokens.write(StoredTokens("acc-1", "ref-1", now + 3600))
        session(FakeTransport.queue(IOException("down"))).signOut()
        assertNull(tokens.read())
    }
}
