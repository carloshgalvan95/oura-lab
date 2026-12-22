package lab.oura.app.auth

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.File
import java.io.IOException
import java.security.GeneralSecurityException
import java.security.KeyStore
import java.security.ProviderException
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Authenticated encryption of small blobs. [aad] binds a blob to its purpose. */
interface SecretBox {
    @Throws(IOException::class)
    fun seal(plain: ByteArray, aad: ByteArray): ByteArray

    /** Returns null when the blob was altered, belongs to another purpose, or the key is gone. */
    fun open(sealed: ByteArray, aad: ByteArray): ByteArray?
}

/** AES-256-GCM. The IV is random per call and stored in front of the cipher text. */
class AesGcmSecretBox(private val key: () -> SecretKey) : SecretBox {
    override fun seal(plain: ByteArray, aad: ByteArray): ByteArray {
        try {
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(Cipher.ENCRYPT_MODE, key())
            cipher.updateAAD(aad)
            val iv = cipher.iv
            return byteArrayOf(iv.size.toByte()) + iv + cipher.doFinal(plain)
        } catch (_: GeneralSecurityException) {
            throw IOException("Secure storage is unavailable")
        } catch (_: ProviderException) {
            throw IOException("Secure storage is unavailable")
        }
    }

    override fun open(sealed: ByteArray, aad: ByteArray): ByteArray? {
        if (sealed.isEmpty()) return null
        val ivSize = sealed[0].toInt()
        if (ivSize <= 0 || sealed.size <= 1 + ivSize) return null
        return try {
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(
                Cipher.DECRYPT_MODE,
                key(),
                GCMParameterSpec(TAG_BITS, sealed, 1, ivSize),
            )
            cipher.updateAAD(aad)
            cipher.doFinal(sealed, 1 + ivSize, sealed.size - 1 - ivSize)
        } catch (_: GeneralSecurityException) {
            null
        } catch (_: ProviderException) {
            null
        }
    }

    private companion object {
        const val TRANSFORM = "AES/GCM/NoPadding"
        const val TAG_BITS = 128
    }
}

/** The AES key lives in the Android Keystore and never leaves it. */
object KeystoreSecretBox {
    private const val PROVIDER = "AndroidKeyStore"
    private const val KEY_BITS = 256

    fun create(alias: String): SecretBox = AesGcmSecretBox { keyFor(alias) }

    @Synchronized
    private fun keyFor(alias: String): SecretKey {
        val store = KeyStore.getInstance(PROVIDER).apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, PROVIDER)
        generator.init(
            KeyGenParameterSpec.Builder(
                alias,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(KEY_BITS)
                .build(),
        )
        return generator.generateKey()
    }
}

/** One encrypted file. A file that cannot be opened reads as absent and is removed. */
class EncryptedBlobFile(
    private val file: File,
    private val box: SecretBox,
    private val purpose: String,
) {
    private val aad: ByteArray get() = purpose.toByteArray(Charsets.UTF_8)

    @Synchronized
    fun read(): ByteArray? {
        if (!file.isFile) return null
        val sealed = try {
            file.readBytes()
        } catch (_: IOException) {
            return null
        }
        val plain = box.open(sealed, aad)
        if (plain == null) file.delete()
        return plain
    }

    @Synchronized
    fun write(plain: ByteArray) {
        val sealed = box.seal(plain, aad)
        file.parentFile?.mkdirs()
        val staging = File(file.parentFile, file.name + ".tmp")
        staging.writeBytes(sealed)
        if (!staging.renameTo(file)) {
            staging.delete()
            throw IOException("Could not replace ${file.name}")
        }
    }

    @Synchronized
    fun delete() {
        file.delete()
    }
}
