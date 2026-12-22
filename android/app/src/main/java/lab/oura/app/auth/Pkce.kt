package lab.oura.app.auth

import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64

/** A PKCE pair: the secret verifier and its S256 challenge. */
class Pkce(val verifier: String, val challenge: String) {
    override fun toString(): String = "Pkce(challenge=$challenge)"

    companion object {
        private const val VERIFIER_BYTES = 48
        private const val STATE_BYTES = 24

        fun generate(random: SecureRandom = SecureRandom()): Pkce {
            val verifier = randomToken(random, VERIFIER_BYTES)
            return Pkce(verifier, challengeFor(verifier))
        }

        /** `BASE64URL(SHA256(verifier))` without padding, as in RFC 7636 section 4.2. */
        fun challengeFor(verifier: String): String {
            val digest = MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray(Charsets.US_ASCII))
            return Base64.getUrlEncoder().withoutPadding().encodeToString(digest)
        }

        fun newState(random: SecureRandom = SecureRandom()): String = randomToken(random, STATE_BYTES)

        private fun randomToken(random: SecureRandom, bytes: Int): String {
            val raw = ByteArray(bytes).also(random::nextBytes)
            return Base64.getUrlEncoder().withoutPadding().encodeToString(raw)
        }
    }
}
