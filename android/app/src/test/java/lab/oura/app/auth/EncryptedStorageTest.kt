package lab.oura.app.auth

import java.io.File
import javax.crypto.KeyGenerator
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class EncryptedStorageTest {
    @get:Rule
    val folder = TemporaryFolder()

    private val key = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
    private val box = AesGcmSecretBox { key }

    @Test
    fun secretBoxRoundTripsAndNeverReusesAnIv() {
        val plain = "payload".toByteArray()
        val first = box.seal(plain, "a".toByteArray())
        val second = box.seal(plain, "a".toByteArray())
        assertFalse(first.contentEquals(second))
        assertArrayEquals(plain, box.open(first, "a".toByteArray()))
    }

    @Test
    fun secretBoxRejectsTamperingAndAnotherPurpose() {
        val sealed = box.seal("payload".toByteArray(), "tokens".toByteArray())
        val tampered = sealed.copyOf().also { it[it.size - 1] = (it[it.size - 1] + 1).toByte() }
        assertNull(box.open(tampered, "tokens".toByteArray()))
        assertNull(box.open(sealed, "snapshot".toByteArray()))
        assertNull(box.open(ByteArray(0), "tokens".toByteArray()))
        assertNull(box.open(byteArrayOf(99, 1, 2), "tokens".toByteArray()))
    }

    @Test
    fun tokensRoundTripAndTheFileHoldsNoPlainText() {
        val file = folder.newFile("tokens.bin")
        val storage = EncryptedTokenStorage(file, box)
        val tokens = StoredTokens("access-value", "refresh-value", 42)
        storage.write(tokens)
        assertEquals(tokens, storage.read())
        val raw = file.readText(Charsets.ISO_8859_1)
        assertFalse(raw.contains("access-value"))
        assertFalse(raw.contains("refresh-value"))
        storage.clear()
        assertNull(storage.read())
        assertFalse(file.exists())
    }

    @Test
    fun aCorruptFileReadsAsAbsentAndIsRemoved() {
        val file = folder.newFile("tokens.bin")
        file.writeBytes(byteArrayOf(12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17))
        assertNull(EncryptedTokenStorage(file, box).read())
        assertFalse(file.exists())
    }

    @Test
    fun aFileWrittenForAnotherPurposeIsNotReadAsTokens() {
        val file = File(folder.root, "shared.bin")
        EncryptedPendingAuthStore(file, box).write(PendingAuth("verifier-1", "state-1", 7))
        assertNull(EncryptedTokenStorage(file, box).read())
    }

    @Test
    fun pendingSignInRoundTrips() {
        val store = EncryptedPendingAuthStore(File(folder.root, "pending.bin"), box)
        store.write(PendingAuth("verifier-1", "state-1", 5))
        assertEquals(PendingAuth("verifier-1", "state-1", 5), store.read())
        store.clear()
        assertNull(store.read())
    }

    @Test
    fun secretsAreRedactedInToString() {
        val tokens = StoredTokens("access-value", "refresh-value", 42)
        assertFalse(tokens.toString().contains("access-value"))
        assertFalse(tokens.toString().contains("refresh-value"))
        assertFalse(PendingAuth("verifier-1", "state-1", 5).toString().contains("verifier-1"))
        assertTrue(tokens.toString().contains("42"))
    }
}
