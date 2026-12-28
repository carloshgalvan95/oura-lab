package lab.oura.app.network

import java.io.IOException
import lab.oura.app.auth.AccessTokenProvider
import lab.oura.app.network.FakeTransport.Companion.reply
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class OuraLabApiTest {
    private class Tokens(vararg values: String?) : AccessTokenProvider {
        private val queue = values.toMutableList()
        val forced = mutableListOf<Boolean>()

        override fun accessToken(forceRefresh: Boolean): String? {
            forced += forceRefresh
            return if (queue.isEmpty()) null else queue.removeFirst()
        }
    }

    private fun api(transport: FakeTransport, tokens: AccessTokenProvider = Tokens("access-1")) =
        OuraLabApi("https://api.example.test/", transport, tokens)

    @Test
    fun everyCallSendsTheAccessTokenAsABearer() {
        val transport = FakeTransport.queue(reply(200, """{"schema_version":"1","needs_reauth":false,"sync_state":"ok","stale":false}"""))
        val result = api(transport).status()
        assertTrue(result is ApiResult.Success)
        val request = transport.requests.single()
        assertEquals("GET", request.method)
        assertEquals("https://api.example.test/v1/status", request.url)
        assertEquals("Bearer access-1", request.headers["Authorization"])
        assertEquals("application/json", request.headers["Accept"])
    }

    @Test
    fun snapshotSendsIfNoneMatchAndKeepsTheEtag() {
        val transport = FakeTransport.queue(reply(200, "{}", mapOf("ETag" to "\"v2\"")))
        val result = api(transport).snapshot(etag = "\"v1\"") as ApiResult.Success
        assertEquals("\"v1\"", transport.requests.single().headers["If-None-Match"])
        assertEquals("\"v2\"", result.value.etag)
        assertEquals("{}", result.value.body)
    }

    @Test
    fun snapshotWithoutAnEtagSendsNoValidator() {
        val transport = FakeTransport.queue(reply(200, "{}"))
        api(transport).snapshot()
        assertNull(transport.requests.single().headers["If-None-Match"])
    }

    @Test
    fun aNotModifiedAnswerIsReportedForTheSnapshot() {
        val transport = FakeTransport.queue(reply(304))
        assertEquals(ApiResult.NotModified, api(transport).snapshot(etag = "\"v1\""))
    }

    @Test
    fun aNotModifiedAnswerElsewhereIsAServerError() {
        val transport = FakeTransport.queue(reply(304))
        assertEquals(ApiResult.Failed(ApiError.Server, 304), api(transport).status())
    }

    @Test
    fun aRejectedTokenIsRefreshedOnceAndTheCallRetried() {
        val transport = FakeTransport.queue(reply(401), reply(200, "{}"))
        val tokens = Tokens("stale", "fresh")
        val result = api(transport, tokens).snapshot()
        assertTrue(result is ApiResult.Success)
        assertEquals(listOf(false, true), tokens.forced)
        assertEquals("Bearer stale", transport.requests[0].headers["Authorization"])
        assertEquals("Bearer fresh", transport.requests[1].headers["Authorization"])
    }

    @Test
    fun aSecond401IsUnauthorized() {
        val transport = FakeTransport.queue(reply(401), reply(401))
        val result = api(transport, Tokens("a", "b")).snapshot()
        assertEquals(ApiResult.Failed(ApiError.Unauthorized, 401), result)
        assertEquals(2, transport.requests.size)
    }

    @Test
    fun noSessionIsUnauthorizedWithoutARequest() {
        val transport = FakeTransport.queue()
        val result = api(transport, Tokens(null)).snapshot()
        assertEquals(ApiResult.Failed(ApiError.Unauthorized, 401), result)
        assertTrue(transport.requests.isEmpty())
    }

    @Test
    fun aRefreshThatEndsTheSessionDuringARetryIsUnauthorized() {
        val transport = FakeTransport.queue(reply(401))
        val result = api(transport, Tokens("stale", null)).snapshot()
        assertEquals(ApiResult.Failed(ApiError.Unauthorized, 401), result)
    }

    @Test
    fun statusCodesMapToContractErrors() {
        val cases = mapOf(
            403 to ApiError.NoConsent,
            404 to ApiError.NotFound,
            409 to ApiError.ConsentOutdated,
            500 to ApiError.Server,
            502 to ApiError.Server,
        )
        cases.forEach { (status, error) ->
            val result = api(FakeTransport.queue(reply(status))).snapshot()
            assertEquals(ApiResult.Failed(error, status), result)
        }
    }

    @Test
    fun aTransportFailureIsANetworkError() {
        val result = api(FakeTransport.queue(IOException("down"))).snapshot()
        assertEquals(ApiResult.Failed(ApiError.Network), result)
    }

    @Test
    fun aBodyThatBreaksTheContractIsAServerError() {
        val result = api(FakeTransport.queue(reply(200, "not json"))).status()
        assertEquals(ApiResult.Failed(ApiError.Server, 200), result)
    }

    @Test
    fun connectReturnsTheAbsoluteAuthorizeUrl() {
        val transport = FakeTransport.queue(
            reply(200, """{"schema_version":"1","authorize_url":"https://cloud.example.test/oauth/authorize?state=s"}"""),
        )
        val result = api(transport).connectOura()
        assertEquals(ApiResult.Success("https://cloud.example.test/oauth/authorize?state=s"), result)
        assertEquals("POST", transport.requests.single().method)
        assertEquals("https://api.example.test/v1/oura/connect", transport.requests.single().url)
    }

    @Test
    fun connectResolvesARelativeAuthorizeUrlAgainstTheBase() {
        val transport = FakeTransport.queue(
            reply(200, """{"schema_version":"1","authorize_url":"/v1/oura/connect/continue"}"""),
        )
        assertEquals(
            ApiResult.Success("https://api.example.test/v1/oura/connect/continue"),
            api(transport).connectOura(),
        )
    }

    @Test
    fun connectRefusesANonHttpsAuthorizeUrl() {
        val transport = FakeTransport.queue(
            reply(200, """{"schema_version":"1","authorize_url":"http://cloud.example.test/authorize"}"""),
        )
        assertEquals(ApiResult.Failed(ApiError.Server, 200), api(transport).connectOura())
    }

    @Test
    fun connectWithoutConsentIsNoConsent() {
        val transport = FakeTransport.queue(reply(403, """{"schema_version":"1","error":"no_consent"}"""))
        assertEquals(ApiResult.Failed(ApiError.NoConsent, 403), api(transport).connectOura())
    }

    @Test
    fun consentDisconnectAndDeleteUseTheContractPaths() {
        val consent = """{"schema_version":"1","consented":true,"text_version":"v1","scopes":["daily"]}"""
        val ack = """{"schema_version":"1","done":true}"""
        val transport = FakeTransport.queue(reply(200, consent), reply(200, ack), reply(200, ack))
        val client = api(transport, Tokens("a", "a", "a"))
        val consented = (client.consent() as ApiResult.Success).value
        assertTrue(consented.consented)
        assertEquals(ApiResult.Success(true), client.disconnect())
        assertEquals(ApiResult.Success(true), client.deleteMyData())
        assertEquals(
            listOf(
                "GET https://api.example.test/v1/me/consent",
                "POST https://api.example.test/v1/me/disconnect",
                "DELETE https://api.example.test/v1/me/data",
            ),
            transport.requests.map { "${it.method} ${it.url}" },
        )
    }

    @Test
    fun recordConsentPostsOnlyTheVersionAndReadsTheRecord() {
        val consent = """{"schema_version":"1","consented":true,"text_version":"v1","scopes":["daily"]}"""
        val transport = FakeTransport.queue(reply(200, consent))
        val recorded = (api(transport, Tokens("a", "a", "a")).recordConsent("v1") as ApiResult.Success).value
        assertTrue(recorded.consented)
        assertEquals(listOf("daily"), recorded.scopes)
        val request = transport.requests.single()
        assertEquals("POST https://api.example.test/v1/me/consent", "${request.method} ${request.url}")
        assertEquals("""{"text_version":"v1"}""", request.body)
        assertEquals("application/json", request.headers["Content-Type"])
    }

    @Test
    fun recordConsentRetriesOnceWithTheSameBodyAfterA401() {
        val consent = """{"schema_version":"1","consented":true,"text_version":"v1","scopes":[]}"""
        val transport = FakeTransport.queue(reply(401), reply(200, consent))
        val result = api(transport, Tokens("stale", "fresh")).recordConsent("v1")
        assertTrue(result is ApiResult.Success)
        assertEquals(listOf("""{"text_version":"v1"}""", """{"text_version":"v1"}"""), transport.requests.map { it.body })
    }

    @Test
    fun blockEncodesTheIdAndPassesDays() {
        val transport = FakeTransport.queue(
            reply(200, """{"schema_version":"1","type":"line","id":"fatigue","n":28,"early":false}"""),
        )
        val block = (api(transport).block("fat igue/1", days = 90) as ApiResult.Success).value
        assertEquals("fatigue", block.id)
        assertEquals("https://api.example.test/v1/blocks/fat+igue%2F1?days=90", transport.requests.single().url)
    }

    @Test
    fun blockNotInTheSnapshotIsNotFound() {
        val transport = FakeTransport.queue(reply(404, """{"schema_version":"1","error":"not_found"}"""))
        assertEquals(ApiResult.Failed(ApiError.NotFound, 404), api(transport).block("nope"))
    }
}
