package lab.oura.app.auth

import java.io.IOException
import java.security.SecureRandom

sealed interface SignInOutcome {
    data object SignedIn : SignInOutcome

    /** The callback did not match a sign-in this app started, or the provider said no. */
    data class Rejected(val reason: String) : SignInOutcome

    /** The token request did not complete. Nothing is stored, so the user can try again. */
    data object NetworkFailure : SignInOutcome

    data object NotACallback : SignInOutcome
}

/** Supplies the bearer token for API calls. */
fun interface AccessTokenProvider {
    /**
     * Returns an access token, or null when there is no session.
     *
     * @throws IOException when a needed refresh could not reach the provider.
     */
    @Throws(IOException::class)
    fun accessToken(forceRefresh: Boolean): String?
}

/**
 * Sign-in state: PKCE start, callback completion, silent refresh, and sign-out.
 *
 * Only the access token and refresh token are stored. The ID token is dropped on arrival.
 */
class AuthSession(
    private val config: CognitoConfig,
    private val cognito: CognitoClient,
    private val tokens: TokenStorage,
    private val pending: PendingAuthStore,
    private val random: SecureRandom = SecureRandom(),
    private val nowEpochSeconds: () -> Long = { System.currentTimeMillis() / 1000 },
) : AccessTokenProvider {
    fun isSignedIn(): Boolean = tokens.read() != null

    /** Stores a fresh verifier and state, and returns the hosted UI URL to open. */
    fun beginSignIn(): String {
        val pkce = Pkce.generate(random)
        val state = Pkce.newState(random)
        pending.write(PendingAuth(pkce.verifier, state, nowEpochSeconds()))
        return AuthorizeUrl.build(config, pkce.challenge, state)
    }

    fun completeSignIn(link: String): SignInOutcome {
        val result = CallbackParser.parse(link, config.redirectUri)
        if (result is CallbackResult.Unrelated) return SignInOutcome.NotACallback
        val started = pending.read()
        if (started == null || nowEpochSeconds() - started.createdAtEpochSeconds > PENDING_TTL_SECONDS) {
            pending.clear()
            return SignInOutcome.Rejected("expired")
        }
        if (result is CallbackResult.Denied) {
            pending.clear()
            return SignInOutcome.Rejected(result.error)
        }
        val code = result as CallbackResult.Code
        if (!constantTimeEquals(code.state, started.state)) {
            pending.clear()
            return SignInOutcome.Rejected("state_mismatch")
        }
        return try {
            val grant = cognito.exchangeCode(code.code, started.verifier)
            val refresh = grant.refreshToken
            if (refresh == null) {
                pending.clear()
                return SignInOutcome.Rejected("no_refresh_token")
            }
            tokens.write(StoredTokens(grant.accessToken, refresh, nowEpochSeconds() + grant.expiresInSeconds))
            pending.clear()
            SignInOutcome.SignedIn
        } catch (_: GrantRejectedException) {
            pending.clear()
            SignInOutcome.Rejected("grant_rejected")
        } catch (_: IOException) {
            SignInOutcome.NetworkFailure
        }
    }

    @Synchronized
    override fun accessToken(forceRefresh: Boolean): String? {
        val current = tokens.read() ?: return null
        if (!forceRefresh && !current.expiresWithin(REFRESH_MARGIN_SECONDS, nowEpochSeconds())) {
            return current.accessToken
        }
        return try {
            val grant = cognito.refresh(current.refreshToken)
            val renewed = StoredTokens(
                accessToken = grant.accessToken,
                refreshToken = grant.refreshToken ?: current.refreshToken,
                expiresAtEpochSeconds = nowEpochSeconds() + grant.expiresInSeconds,
            )
            tokens.write(renewed)
            renewed.accessToken
        } catch (_: GrantRejectedException) {
            tokens.clear()
            null
        }
    }

    /** Revokes the refresh token on a best-effort basis and clears every local credential. */
    fun signOut() {
        val current = tokens.read()
        tokens.clear()
        pending.clear()
        if (current != null) cognito.revoke(current.refreshToken)
    }

    /** Drops local credentials without calling the provider. */
    fun clearLocal() {
        tokens.clear()
        pending.clear()
    }

    private companion object {
        const val REFRESH_MARGIN_SECONDS = 60L
        const val PENDING_TTL_SECONDS = 600L
    }
}
