package lab.oura.app.snapshot

import java.io.IOException
import java.time.Instant
import kotlinx.serialization.SerializationException
import lab.oura.app.BackendConfig
import lab.oura.app.network.ApiError
import lab.oura.app.network.ApiResult
import lab.oura.app.network.OuraLabApi

sealed interface BriefLoad {
    /** [fromCache] is true when the network could not answer and the saved copy is shown as stale. */
    data class Loaded(val snapshot: Snapshot, val fromCache: Boolean = false) : BriefLoad

    /** 404: the account has no snapshot yet. */
    data object NoSnapshot : BriefLoad

    /** 403: the account has not accepted the current consent text. */
    data object ConsentRequired : BriefLoad

    /** 401 that a refresh could not fix. */
    data object SignedOut : BriefLoad

    data object Unavailable : BriefLoad
}

fun interface BriefRepository {
    fun load(): BriefLoad
}

/** Fixture mode: the bundled sample, exactly as before. */
class FixtureBriefRepository(
    private val source: SnapshotSource,
    private val name: String = "normal_day.json",
) : BriefRepository {
    override fun load(): BriefLoad = BriefLoad.Loaded(source.load(name))
}

/**
 * Live mode: `GET /v1/snapshot/latest` with `If-None-Match`, backed by an encrypted disk cache.
 *
 * When the request fails for a network or server reason the cached body is shown with
 * `stale = true`. A cached body with no `generated_at` borrows the time it was saved, so the
 * detail still says "updated N h ago".
 */
class LiveBriefRepository(
    private val api: OuraLabApi,
    private val cache: SnapshotCache,
    private val nowEpochSeconds: () -> Long = { System.currentTimeMillis() / 1000 },
) : BriefRepository {
    override fun load(): BriefLoad {
        val saved = cache.read()
        return when (val result = api.snapshot(saved?.etag)) {
            is ApiResult.Success -> {
                val snapshot = parseOrNull(result.value.body) ?: return fallback(saved)
                try {
                    cache.write(CachedSnapshot(result.value.body, result.value.etag, nowEpochSeconds()))
                } catch (_: IOException) {
                    cache.clear()
                }
                BriefLoad.Loaded(snapshot)
            }
            ApiResult.NotModified -> {
                val snapshot = saved?.let { parseOrNull(it.body) }
                if (snapshot == null) {
                    cache.clear()
                    BriefLoad.Unavailable
                } else {
                    BriefLoad.Loaded(snapshot)
                }
            }
            is ApiResult.Failed -> when (result.error) {
                ApiError.Unauthorized -> BriefLoad.SignedOut
                ApiError.NoConsent -> {
                    cache.clear()
                    BriefLoad.ConsentRequired
                }
                ApiError.NotFound -> {
                    cache.clear()
                    BriefLoad.NoSnapshot
                }
                ApiError.Server, ApiError.Network, ApiError.ConsentOutdated -> fallback(saved)
            }
        }
    }

    private fun fallback(saved: CachedSnapshot?): BriefLoad {
        val snapshot = saved?.let { parseOrNull(it.body) } ?: return BriefLoad.Unavailable
        val dated = snapshot.generatedAt
            ?: Instant.ofEpochSecond(saved.savedAtEpochSeconds).toString()
        return BriefLoad.Loaded(snapshot.copy(stale = true, generatedAt = dated), fromCache = true)
    }

    private fun parseOrNull(body: String): Snapshot? =
        try {
            parseSnapshot(body)
        } catch (_: SerializationException) {
            null
        } catch (_: IllegalArgumentException) {
            null
        }
}

/** Picks the repository for a build. Blank backend settings keep the fixture. */
object BriefRepositories {
    fun select(
        config: BackendConfig,
        fixture: () -> BriefRepository,
        live: () -> BriefRepository,
    ): BriefRepository = if (config.isLive) live() else fixture()
}
