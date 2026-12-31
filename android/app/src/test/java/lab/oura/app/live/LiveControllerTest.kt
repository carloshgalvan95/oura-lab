package lab.oura.app.live

import lab.oura.app.auth.AuthSession
import lab.oura.app.auth.CallbackParser
import lab.oura.app.auth.CognitoClient
import lab.oura.app.auth.CognitoConfig
import lab.oura.app.auth.InMemoryPendingAuthStore
import lab.oura.app.auth.InMemoryTokenStorage
import lab.oura.app.auth.StoredTokens
import lab.oura.app.network.FakeTransport
import lab.oura.app.network.FakeTransport.Companion.reply
import lab.oura.app.network.HttpRequest
import lab.oura.app.network.HttpResponse
import lab.oura.app.network.OuraLabApi
import lab.oura.app.snapshot.CachedSnapshot
import lab.oura.app.snapshot.InMemorySnapshotCache
import lab.oura.app.snapshot.LiveBriefRepository
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LiveControllerTest {
    private val cognito = CognitoConfig(
        domain = "https://example-prefix.auth.example-region.amazoncognito.com",
        clientId = "client-123",
        redirectUri = "ouralab://auth/callback",
    )
    private val snapshotBody = """
        {"schema_version":"1","stale":false,"meta":{"slot":"weekday_morning","quiet":false},
         "verdict":{"mode":"hold","line":"Synthetic hold."},"blocks":[]}
    """.trimIndent()
    private val statusBody = """{"schema_version":"1","needs_reauth":%s,"sync_state":"ok","stale":false}"""
    private val tokens = InMemoryTokenStorage()
    private val pending = InMemoryPendingAuthStore()
    private val cache = InMemorySnapshotCache()
    private val opened = mutableListOf<String>()
    private val targets = mutableListOf<BrowserTarget>()
    private val routes = mutableMapOf<String, () -> HttpResponse>()
    private val seen = mutableListOf<HttpRequest>()
    private val transport = FakeTransport { request ->
        seen += request
        val key = "${request.method} ${request.url.removePrefix("https://api.example.test").removePrefix(cognito.domain)}"
        (routes[key] ?: error("no route for $key"))()
    }
    private val auth = AuthSession(cognito, CognitoClient(cognito, transport), tokens, pending, nowEpochSeconds = { 1_000 })
    private val api = OuraLabApi("https://api.example.test", transport, auth)
    private val controller = LiveController(
        auth = auth,
        api = api,
        repository = LiveBriefRepository(api, cache),
        cache = cache,
        opener = { url, target, _ ->
            opened += url
            targets += target
        },
        cognitoRedirectUri = "ouralab://auth/callback",
        ouraReturnUri = "ouralab://oauth/oura",
        executor = { it.run() },
    )

    private fun signedIn() = tokens.write(StoredTokens("acc", "ref", 1_000 + 3600))

    @Test
    fun withoutTokensTheAppStartsSignedOut() {
        controller.start()
        assertEquals(LiveState.SignedOut(), controller.state)
    }

    @Test
    fun signInOpensTheHostedUiAndTheCallbackLoadsTheBrief() {
        routes["POST /oauth2/token"] = {
            reply(200, """{"access_token":"acc","refresh_token":"ref","expires_in":3600,"id_token":"x"}""")
        }
        routes["GET /v1/snapshot/latest"] = { reply(200, snapshotBody) }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }

        controller.signIn()
        val state = CallbackParser.queryOf(opened.single().substringAfter("?"))["state"]!!
        assertTrue(opened.single().startsWith("${cognito.domain}/oauth2/authorize?"))
        assertEquals(listOf(BrowserTarget.CustomTab), targets)

        assertTrue(controller.handleLink("ouralab://auth/callback?code=c&state=$state"))

        val ready = controller.state as LiveState.Ready
        assertEquals("Synthetic hold.", ready.snapshot.verdict.line)
        assertFalse(ready.needsReauth)
        assertEquals("Bearer acc", seen.last { it.url.endsWith("/v1/snapshot/latest") }.headers["Authorization"])
    }

    @Test
    fun aForgedCallbackLeavesTheUserSignedOut() {
        controller.signIn()
        assertTrue(controller.handleLink("ouralab://auth/callback?code=c&state=forged"))
        assertTrue(controller.state is LiveState.SignedOut)
        assertNull(tokens.read())
    }

    @Test
    fun unrelatedLinksAreIgnored() {
        assertFalse(controller.handleLink("https://example.test/anything"))
    }

    @Test
    fun noSnapshotShowsTheConnectScreenAndConnectOpensTheOuraPage() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(404, """{"schema_version":"1","error":"not_found"}""") }
        routes["GET /v1/status"] = { reply(200, statusBody.format("true")) }
        routes["POST /v1/oura/connect"] = {
            reply(200, """{"schema_version":"1","authorize_url":"https://cloud.example.test/oauth/authorize?state=s"}""")
        }

        controller.start()
        assertEquals(LiveState.NeedsOura(needsReauth = true), controller.state)

        controller.connectOura()
        assertEquals(listOf("https://cloud.example.test/oauth/authorize?state=s"), opened)
        assertEquals(listOf(BrowserTarget.ExternalBrowser), targets)
    }

    @Test
    fun comingBackByHandAfterTheOuraPageReloadsTheStateOnce() {
        signedIn()
        var snapshotCalls = 0
        routes["GET /v1/snapshot/latest"] = {
            snapshotCalls++
            reply(404)
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }
        routes["POST /v1/oura/connect"] = {
            reply(200, """{"schema_version":"1","authorize_url":"https://cloud.example.test/oauth/authorize?state=s"}""")
        }

        controller.onAppResumed()
        assertEquals(0, snapshotCalls)

        controller.connectOura()
        controller.onAppResumed()
        assertEquals(1, snapshotCalls)
        assertFalse((controller.state as LiveState.NeedsOura).needsReauth)

        controller.onAppResumed()
        assertEquals(1, snapshotCalls)
    }

    @Test
    fun theReturnLinkSettlesTheWaitSoResumingDoesNotReloadAgain() {
        signedIn()
        var snapshotCalls = 0
        routes["GET /v1/snapshot/latest"] = {
            snapshotCalls++
            reply(404)
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }
        routes["POST /v1/oura/connect"] = {
            reply(200, """{"schema_version":"1","authorize_url":"https://cloud.example.test/oauth/authorize?state=s"}""")
        }

        controller.connectOura()
        controller.handleLink("ouralab://oauth/oura?status=ok")
        controller.onAppResumed()

        assertEquals(1, snapshotCalls)
        assertEquals("Oura is connected. Your first brief appears after the next sync.", (controller.state as LiveState.NeedsOura).notice)
    }

    @Test
    fun returningFromOuraRefreshesAndExplainsTheWait() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(404) }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }

        assertTrue(controller.handleLink("ouralab://oauth/oura?status=ok"))

        val state = controller.state as LiveState.NeedsOura
        assertFalse(state.needsReauth)
        assertEquals("Oura is connected. Your first brief appears after the next sync.", state.notice)
    }

    @Test
    fun aFailedOuraReturnSaysSo() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(404) }
        routes["GET /v1/status"] = { reply(200, statusBody.format("true")) }

        controller.handleLink("ouralab://oauth/oura?status=error")

        assertEquals("Oura was not connected. Try again.", (controller.state as LiveState.NeedsOura).notice)
    }

    @Test
    fun missingConsentIsExplainedAndNeverOpensOura() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(403) }
        routes["POST /v1/oura/connect"] = { reply(403) }

        controller.start()
        assertTrue(controller.state is LiveState.ConsentNeeded)
        controller.connectOura()
        assertTrue(controller.state is LiveState.ConsentNeeded)
        assertTrue(opened.isEmpty())
    }

    @Test
    fun agreeingRecordsTheBundledVersionAndOnlyThenOffersConnect() {
        signedIn()
        var consented = false
        routes["GET /v1/snapshot/latest"] = {
            if (consented) reply(404, """{"schema_version":"1","error":"not_found"}""") else reply(403)
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("true")) }
        routes["POST /v1/me/consent"] = {
            consented = true
            reply(200, """{"schema_version":"1","consented":true,"text_version":"v1","scopes":["daily"]}""")
        }

        controller.start()
        assertTrue(controller.state is LiveState.ConsentNeeded)
        controller.acceptConsent()

        assertEquals(LiveState.NeedsOura(needsReauth = true), controller.state)
        val request = seen.single { it.url.endsWith("/v1/me/consent") }
        assertEquals("""{"text_version":"${ConsentText.VERSION}"}""", request.body)
        assertEquals("application/json", request.headers["Content-Type"])
        assertTrue(opened.isEmpty())
    }

    @Test
    fun agreeingWhenAlreadyConnectedOffersReconnectAndKeepsTheBrief() {
        signedIn()
        var consented = false
        routes["GET /v1/snapshot/latest"] = {
            if (consented) reply(200, snapshotBody) else reply(403)
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }
        routes["POST /v1/me/consent"] = {
            consented = true
            reply(200, """{"schema_version":"1","consented":true,"text_version":"v2","scopes":["daily"]}""")
        }

        controller.start()
        controller.acceptConsent()

        val ready = controller.state as LiveState.Ready
        assertTrue(ready.needsReauth)
        assertEquals(ConsentText.RECONNECT, ready.notice)
    }

    @Test
    fun anOutdatedConsentTextAsksForAnUpdateAndStaysOnTheConsentScreen() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(403) }
        routes["POST /v1/me/consent"] = { reply(409, """{"schema_version":"1","error":"consent_version_mismatch"}""") }

        controller.start()
        controller.acceptConsent()

        assertEquals(LiveState.ConsentNeeded(ConsentText.OUTDATED), controller.state)
    }

    @Test
    fun aNetworkFailureWhileAgreeingKeepsTheConsentScreenWithANotice() {
        signedIn()
        routes["GET /v1/snapshot/latest"] = { reply(403) }
        routes["POST /v1/me/consent"] = { throw java.io.IOException("offline") }

        controller.start()
        controller.acceptConsent()

        assertEquals(LiveState.ConsentNeeded("Could not save your consent. Try again."), controller.state)
    }

    @Test
    fun anEndedSessionClearsTokensAndCache() {
        signedIn()
        cache.write(CachedSnapshot(snapshotBody, "\"v1\"", 1))
        routes["GET /v1/snapshot/latest"] = { reply(401) }
        routes["POST /oauth2/token"] = { reply(400, """{"error":"invalid_grant"}""") }

        controller.start()

        assertEquals(LiveState.SignedOut("Your session ended. Sign in again."), controller.state)
        assertNull(tokens.read())
        assertNull(cache.read())
    }

    @Test
    fun anOfflineStartWithACacheStillShowsTheBriefAsStale() {
        signedIn()
        cache.write(CachedSnapshot(snapshotBody, "\"v1\"", 1_700_000_000))
        routes["GET /v1/snapshot/latest"] = { throw java.io.IOException("offline") }
        routes["GET /v1/status"] = { throw java.io.IOException("offline") }

        controller.start()

        val ready = controller.state as LiveState.Ready
        assertTrue(ready.offline)
        assertTrue(ready.snapshot.stale)
    }

    @Test
    fun signOutClearsEverythingLocalAndRevokes() {
        signedIn()
        cache.write(CachedSnapshot(snapshotBody, null, 1))
        routes["POST /oauth2/revoke"] = { reply(200) }

        controller.signOut()

        assertEquals(LiveState.SignedOut(), controller.state)
        assertNull(tokens.read())
        assertNull(cache.read())
        assertTrue(seen.any { it.url.endsWith("/oauth2/revoke") })
    }

    @Test
    fun deletingDataEndsTheSessionBecauseTheAccountIsGone() {
        signedIn()
        cache.write(CachedSnapshot(snapshotBody, null, 1))
        routes["DELETE /v1/me/data"] = { reply(200, """{"schema_version":"1","done":true}""") }

        controller.deleteMyData()

        assertEquals(LiveState.SignedOut("Your data and account were deleted."), controller.state)
        assertNull(tokens.read())
        assertNull(cache.read())
        assertFalse(seen.any { it.url.endsWith("/oauth2/revoke") })
    }

    @Test
    fun disconnectingReloadsAndFlagsReconnect() {
        signedIn()
        routes["POST /v1/me/disconnect"] = { reply(200, """{"schema_version":"1","done":true}""") }
        routes["GET /v1/snapshot/latest"] = { reply(200, snapshotBody) }
        routes["GET /v1/status"] = { reply(200, statusBody.format("true")) }

        controller.disconnectOura()

        val ready = controller.state as LiveState.Ready
        assertTrue(ready.needsReauth)
        assertEquals("Oura is disconnected.", ready.notice)
    }

    private class SteppingClock(private var now: java.time.Instant) : java.time.Clock() {
        override fun getZone(): java.time.ZoneId = java.time.ZoneOffset.UTC
        override fun withZone(zone: java.time.ZoneId): java.time.Clock = this
        override fun instant(): java.time.Instant = now
        fun advance(seconds: Long) {
            now = now.plusSeconds(seconds)
        }
    }

    @Test
    fun aStaleBriefReloadsOnReturnOnceInFiveMinutes() {
        signedIn()
        var snapshotCalls = 0
        routes["GET /v1/snapshot/latest"] = {
            snapshotCalls++
            reply(200, snapshotBody.replace("\"stale\":false", "\"stale\":true"))
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }
        val clock = SteppingClock(java.time.Instant.parse("2024-06-28T10:00:00Z"))
        val stale = LiveController(
            auth = auth,
            api = api,
            repository = LiveBriefRepository(api, cache),
            cache = cache,
            opener = { _, _, _ -> },
            cognitoRedirectUri = "ouralab://auth/callback",
            ouraReturnUri = "ouralab://oauth/oura",
            executor = { it.run() },
            clock = clock,
        )

        stale.onAppResumed()
        assertEquals(0, snapshotCalls)

        stale.start()
        assertEquals(1, snapshotCalls)

        stale.onAppResumed()
        assertEquals(2, snapshotCalls)

        clock.advance(120)
        stale.onAppResumed()
        assertEquals(2, snapshotCalls)

        clock.advance(300)
        stale.onAppResumed()
        assertEquals(3, snapshotCalls)
    }

    @Test
    fun aFreshBriefIsNotReloadedOnReturn() {
        signedIn()
        var snapshotCalls = 0
        routes["GET /v1/snapshot/latest"] = {
            snapshotCalls++
            reply(200, snapshotBody)
        }
        routes["GET /v1/status"] = { reply(200, statusBody.format("false")) }

        controller.start()
        controller.onAppResumed()

        assertEquals(1, snapshotCalls)
    }
}
