package lab.oura.app.auth

import java.io.File
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * The Cognito access token and refresh token. The ID token is never kept.
 *
 * The API gateway authorizer accepts a Cognito access token because it carries `client_id`,
 * which the authorizer matches against its audience when `aud` is absent. See
 * `android/README.md`.
 */
@Serializable
data class StoredTokens(
    @SerialName("access") val accessToken: String,
    @SerialName("refresh") val refreshToken: String,
    @SerialName("expires_at") val expiresAtEpochSeconds: Long,
) {
    fun expiresWithin(seconds: Long, nowEpochSeconds: Long): Boolean =
        expiresAtEpochSeconds - nowEpochSeconds <= seconds

    override fun toString(): String = "StoredTokens(expiresAt=$expiresAtEpochSeconds)"
}

interface TokenStorage {
    fun read(): StoredTokens?

    fun write(tokens: StoredTokens)

    fun clear()
}

class InMemoryTokenStorage(initial: StoredTokens? = null) : TokenStorage {
    private var tokens: StoredTokens? = initial

    @Synchronized
    override fun read(): StoredTokens? = tokens

    @Synchronized
    override fun write(tokens: StoredTokens) {
        this.tokens = tokens
    }

    @Synchronized
    override fun clear() {
        tokens = null
    }
}

class EncryptedTokenStorage(file: File, box: SecretBox) : TokenStorage {
    private val blob = EncryptedBlobFile(file, box, purpose = "tokens.v1")
    private val json = Json { ignoreUnknownKeys = true }

    override fun read(): StoredTokens? {
        val plain = blob.read() ?: return null
        return runCatching { json.decodeFromString<StoredTokens>(plain.toString(Charsets.UTF_8)) }
            .getOrElse {
                blob.delete()
                null
            }
    }

    override fun write(tokens: StoredTokens) {
        blob.write(json.encodeToString(StoredTokens.serializer(), tokens).toByteArray(Charsets.UTF_8))
    }

    override fun clear() = blob.delete()
}

/** The verifier and state of a sign-in that is waiting for its callback. */
@Serializable
data class PendingAuth(
    val verifier: String,
    val state: String,
    @SerialName("created_at") val createdAtEpochSeconds: Long,
) {
    override fun toString(): String = "PendingAuth(createdAt=$createdAtEpochSeconds)"
}

/** Survives a process death while the browser tab is open. */
interface PendingAuthStore {
    fun read(): PendingAuth?

    fun write(pending: PendingAuth)

    fun clear()
}

class InMemoryPendingAuthStore : PendingAuthStore {
    private var pending: PendingAuth? = null

    @Synchronized
    override fun read(): PendingAuth? = pending

    @Synchronized
    override fun write(pending: PendingAuth) {
        this.pending = pending
    }

    @Synchronized
    override fun clear() {
        pending = null
    }
}

class EncryptedPendingAuthStore(file: File, box: SecretBox) : PendingAuthStore {
    private val blob = EncryptedBlobFile(file, box, purpose = "pending.v1")
    private val json = Json { ignoreUnknownKeys = true }

    override fun read(): PendingAuth? {
        val plain = blob.read() ?: return null
        return runCatching { json.decodeFromString<PendingAuth>(plain.toString(Charsets.UTF_8)) }
            .getOrElse {
                blob.delete()
                null
            }
    }

    override fun write(pending: PendingAuth) {
        blob.write(json.encodeToString(PendingAuth.serializer(), pending).toByteArray(Charsets.UTF_8))
    }

    override fun clear() = blob.delete()
}
