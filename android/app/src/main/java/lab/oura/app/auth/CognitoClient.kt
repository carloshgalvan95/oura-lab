package lab.oura.app.auth

import java.io.IOException
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import lab.oura.app.network.HttpRequest
import lab.oura.app.network.HttpTransport

/** The provider refused the grant, so the stored session cannot be used again. */
class GrantRejectedException(val error: String) : Exception("Token request rejected: $error")

/** A token endpoint result. [refreshToken] is null when the provider keeps the existing one. */
class TokenGrant(
    val accessToken: String,
    val refreshToken: String?,
    val expiresInSeconds: Long,
) {
    override fun toString(): String = "TokenGrant(expiresIn=$expiresInSeconds)"
}

@Serializable
private data class TokenResponse(
    @SerialName("access_token") val accessToken: String = "",
    @SerialName("refresh_token") val refreshToken: String? = null,
    @SerialName("expires_in") val expiresIn: Long = 0,
)

@Serializable
private data class TokenError(val error: String = "")

/** The Cognito hosted UI token endpoint for a public client, so no client secret is sent. */
class CognitoClient(
    private val config: CognitoConfig,
    private val transport: HttpTransport,
) {
    private val json = Json { ignoreUnknownKeys = true }

    @Throws(IOException::class, GrantRejectedException::class)
    fun exchangeCode(code: String, verifier: String): TokenGrant = request(
        listOf(
            "grant_type" to "authorization_code",
            "client_id" to config.clientId,
            "code" to code,
            "redirect_uri" to config.redirectUri,
            "code_verifier" to verifier,
        ),
    )

    @Throws(IOException::class, GrantRejectedException::class)
    fun refresh(refreshToken: String): TokenGrant = request(
        listOf(
            "grant_type" to "refresh_token",
            "client_id" to config.clientId,
            "refresh_token" to refreshToken,
        ),
    )

    /** Best effort. A failure is ignored because the local session is cleared either way. */
    fun revoke(refreshToken: String) {
        try {
            transport.execute(
                HttpRequest(
                    method = "POST",
                    url = config.revokeEndpoint,
                    headers = FORM_HEADERS,
                    body = formBody(listOf("token" to refreshToken, "client_id" to config.clientId)),
                ),
            )
        } catch (_: IOException) {
            return
        }
    }

    private fun request(fields: List<Pair<String, String>>): TokenGrant {
        val response = transport.execute(
            HttpRequest(
                method = "POST",
                url = config.tokenEndpoint,
                headers = FORM_HEADERS,
                body = formBody(fields),
            ),
        )
        if (response.status in 400..499) {
            val error = runCatching { json.decodeFromString<TokenError>(response.body).error }
                .getOrNull().orEmpty().ifEmpty { "invalid_request" }
            throw GrantRejectedException(error)
        }
        if (response.status != 200) throw IOException("Token endpoint returned ${response.status}")
        val parsed = try {
            json.decodeFromString<TokenResponse>(response.body)
        } catch (_: kotlinx.serialization.SerializationException) {
            throw IOException("Token endpoint returned an unreadable body")
        }
        if (parsed.accessToken.isEmpty() || parsed.expiresIn <= 0) {
            throw IOException("Token endpoint returned no access token")
        }
        return TokenGrant(parsed.accessToken, parsed.refreshToken, parsed.expiresIn)
    }

    private companion object {
        val FORM_HEADERS = mapOf(
            "Content-Type" to "application/x-www-form-urlencoded",
            "Accept" to "application/json",
        )
    }
}
