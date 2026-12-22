package lab.oura.app.snapshot

import java.io.File
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import lab.oura.app.auth.EncryptedBlobFile
import lab.oura.app.auth.SecretBox

/** The last snapshot body the API returned, with the validator used to ask for a newer one. */
@Serializable
data class CachedSnapshot(
    val body: String,
    val etag: String? = null,
    @SerialName("saved_at") val savedAtEpochSeconds: Long,
) {
    override fun toString(): String = "CachedSnapshot(etag=$etag, savedAt=$savedAtEpochSeconds)"
}

interface SnapshotCache {
    fun read(): CachedSnapshot?

    fun write(entry: CachedSnapshot)

    fun clear()
}

class InMemorySnapshotCache : SnapshotCache {
    private var entry: CachedSnapshot? = null

    @Synchronized
    override fun read(): CachedSnapshot? = entry

    @Synchronized
    override fun write(entry: CachedSnapshot) {
        this.entry = entry
    }

    @Synchronized
    override fun clear() {
        entry = null
    }
}

/** The cached body is a health aggregate, so it is encrypted at rest like the tokens. */
class EncryptedSnapshotCache(file: File, box: SecretBox) : SnapshotCache {
    private val blob = EncryptedBlobFile(file, box, purpose = "snapshot.v1")
    private val json = Json { ignoreUnknownKeys = true }

    override fun read(): CachedSnapshot? {
        val plain = blob.read() ?: return null
        return runCatching { json.decodeFromString<CachedSnapshot>(plain.toString(Charsets.UTF_8)) }
            .getOrElse {
                blob.delete()
                null
            }
    }

    override fun write(entry: CachedSnapshot) {
        blob.write(json.encodeToString(CachedSnapshot.serializer(), entry).toByteArray(Charsets.UTF_8))
    }

    override fun clear() = blob.delete()
}
