package lab.oura.app.snapshot

import java.io.File
import javax.crypto.KeyGenerator
import lab.oura.app.auth.AesGcmSecretBox
import lab.oura.app.auth.EncryptedTokenStorage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class SnapshotCacheTest {
    @get:Rule
    val folder = TemporaryFolder()

    private val key = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
    private val box = AesGcmSecretBox { key }

    @Test
    fun roundTripsBodyAndEtagAndHoldsNoPlainText() {
        val file = File(folder.root, "snapshot.bin")
        val cache = EncryptedSnapshotCache(file, box)
        val entry = CachedSnapshot("""{"verdict":"visible-marker"}""", "\"abc\"", 99)
        cache.write(entry)
        assertEquals(entry, cache.read())
        assertFalse(file.readText(Charsets.ISO_8859_1).contains("visible-marker"))
        cache.clear()
        assertNull(cache.read())
    }

    @Test
    fun aFileWrittenForTokensIsNotReadAsASnapshot() {
        val file = File(folder.root, "shared.bin")
        EncryptedTokenStorage(file, box).write(lab.oura.app.auth.StoredTokens("a", "r", 1))
        assertNull(EncryptedSnapshotCache(file, box).read())
    }

    @Test
    fun toStringHidesTheBody() {
        assertFalse(CachedSnapshot("secret-body", "e", 1).toString().contains("secret-body"))
    }
}
