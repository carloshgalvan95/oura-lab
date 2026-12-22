package lab.oura.app.auth

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthorizeUrlTest {
    private val config = CognitoConfig(
        domain = "https://example-prefix.auth.example-region.amazoncognito.com/",
        clientId = "client-123",
        redirectUri = "ouralab://auth/callback",
    )

    @Test
    fun authorizeUrlCarriesTheHostedUiParameters() {
        val url = AuthorizeUrl.build(config, challenge = "chal-1", state = "state-1")
        val (base, query) = url.split("?", limit = 2)
        assertEquals("https://example-prefix.auth.example-region.amazoncognito.com/oauth2/authorize", base)
        assertEquals(
            mapOf(
                "response_type" to "code",
                "client_id" to "client-123",
                "redirect_uri" to "ouralab://auth/callback",
                "scope" to "openid",
                "code_challenge" to "chal-1",
                "code_challenge_method" to "S256",
                "state" to "state-1",
            ),
            CallbackParser.queryOf(query),
        )
        assertTrue(query.contains("redirect_uri=ouralab%3A%2F%2Fauth%2Fcallback"))
    }

    @Test
    fun endpointsStripATrailingSlash() {
        assertEquals("https://example-prefix.auth.example-region.amazoncognito.com/oauth2/token", config.tokenEndpoint)
        assertEquals("https://example-prefix.auth.example-region.amazoncognito.com/oauth2/revoke", config.revokeEndpoint)
    }

    @Test
    fun callbackReadsCodeAndState() {
        val result = CallbackParser.parse("ouralab://auth/callback?code=abc%20d&state=s1", config.redirectUri)
        assertEquals(CallbackResult.Code("abc d", "s1"), result)
    }

    @Test
    fun callbackReportsAProviderError() {
        val result = CallbackParser.parse(
            "ouralab://auth/callback?error=access_denied&state=s1",
            config.redirectUri,
        )
        assertEquals(CallbackResult.Denied("access_denied"), result)
    }

    @Test
    fun callbackWithoutACodeIsDenied() {
        val result = CallbackParser.parse("ouralab://auth/callback?state=s1", config.redirectUri)
        assertEquals(CallbackResult.Denied("invalid_callback"), result)
    }

    @Test
    fun otherLinksAreUnrelated() {
        assertEquals(
            CallbackResult.Unrelated,
            CallbackParser.parse("ouralab://oauth/oura?status=ok", config.redirectUri),
        )
        assertEquals(
            CallbackResult.Unrelated,
            CallbackParser.parse("https://evil.example/auth/callback?code=x&state=y", config.redirectUri),
        )
        assertEquals(CallbackResult.Unrelated, CallbackParser.parse("not a uri", config.redirectUri))
    }
}
