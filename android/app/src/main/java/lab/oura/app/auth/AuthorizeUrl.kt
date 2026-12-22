package lab.oura.app.auth

import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder
import java.security.MessageDigest

internal fun formEncode(value: String): String = URLEncoder.encode(value, Charsets.UTF_8)

internal fun formBody(pairs: List<Pair<String, String>>): String =
    pairs.joinToString("&") { (name, value) -> "${formEncode(name)}=${formEncode(value)}" }

/** Cognito hosted UI settings for one app client. */
data class CognitoConfig(
    val domain: String,
    val clientId: String,
    val redirectUri: String,
) {
    private val base: String get() = domain.trim().trimEnd('/')
    val authorizeEndpoint: String get() = "$base/oauth2/authorize"
    val tokenEndpoint: String get() = "$base/oauth2/token"
    val revokeEndpoint: String get() = "$base/oauth2/revoke"
}

object AuthorizeUrl {
    const val SCOPE = "openid"

    fun build(config: CognitoConfig, challenge: String, state: String): String {
        val query = formBody(
            listOf(
                "response_type" to "code",
                "client_id" to config.clientId,
                "redirect_uri" to config.redirectUri,
                "scope" to SCOPE,
                "code_challenge" to challenge,
                "code_challenge_method" to "S256",
                "state" to state,
            ),
        )
        return "${config.authorizeEndpoint}?$query"
    }
}

sealed interface CallbackResult {
    /** The link is not the configured callback, so the app ignores it. */
    data object Unrelated : CallbackResult

    data class Code(val code: String, val state: String) : CallbackResult

    /** The provider sent `error`, or the link carries no usable code. */
    data class Denied(val error: String) : CallbackResult
}

object CallbackParser {
    /** Reads `code` and `state` from a link that matches [expectedRedirect] by scheme, host, and path. */
    fun parse(link: String, expectedRedirect: String): CallbackResult {
        val actual = runCatching { URI(link) }.getOrNull() ?: return CallbackResult.Unrelated
        val expected = runCatching { URI(expectedRedirect) }.getOrNull() ?: return CallbackResult.Unrelated
        val sameTarget = actual.scheme.equals(expected.scheme, ignoreCase = true) &&
            actual.host.equals(expected.host, ignoreCase = true) &&
            actual.path.orEmpty().ifEmpty { "/" } == expected.path.orEmpty().ifEmpty { "/" }
        if (!sameTarget) return CallbackResult.Unrelated
        val params = queryOf(actual.rawQuery)
        params["error"]?.let { return CallbackResult.Denied(it) }
        val code = params["code"].orEmpty()
        val state = params["state"].orEmpty()
        if (code.isEmpty() || state.isEmpty()) return CallbackResult.Denied("invalid_callback")
        return CallbackResult.Code(code, state)
    }

    fun queryOf(rawQuery: String?): Map<String, String> {
        if (rawQuery.isNullOrEmpty()) return emptyMap()
        return rawQuery.split('&').filter { it.isNotEmpty() }.associate { part ->
            val index = part.indexOf('=')
            val name = if (index < 0) part else part.substring(0, index)
            val value = if (index < 0) "" else part.substring(index + 1)
            URLDecoder.decode(name, Charsets.UTF_8) to URLDecoder.decode(value, Charsets.UTF_8)
        }
    }
}

internal fun constantTimeEquals(a: String, b: String): Boolean =
    MessageDigest.isEqual(a.toByteArray(Charsets.UTF_8), b.toByteArray(Charsets.UTF_8))
