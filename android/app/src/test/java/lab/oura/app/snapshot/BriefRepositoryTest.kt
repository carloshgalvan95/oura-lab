package lab.oura.app.snapshot

import java.io.IOException
import lab.oura.app.BackendConfig
import lab.oura.app.auth.AccessTokenProvider
import lab.oura.app.network.FakeTransport
import lab.oura.app.network.FakeTransport.Companion.reply
import lab.oura.app.network.OuraLabApi
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

class BriefRepositoryTest {
    private val body = """
        {"schema_version":"1","stale":false,"meta":{"slot":"weekday_morning","quiet":false},
         "verdict":{"mode":"hold","line":"Synthetic hold."},"blocks":[]}
    """.trimIndent()
    private val cache = InMemorySnapshotCache()
    private var now = 5_000L

    private fun repository(transport: FakeTransport) = LiveBriefRepository(
        api = OuraLabApi("https://api.example.test", transport, AccessTokenProvider { "token" }),
        cache = cache,
        nowEpochSeconds = { now },
    )

    private fun loaded(load: BriefLoad) = load as BriefLoad.Loaded

    @Test
    fun aFreshSnapshotIsParsedAndCachedWithItsEtag() {
        val repo = repository(FakeTransport.queue(reply(200, body, mapOf("etag" to "\"v1\""))))
        val result = loaded(repo.load())
        assertEquals("Synthetic hold.", result.snapshot.verdict.line)
        assertFalse(result.fromCache)
        assertFalse(result.snapshot.stale)
        assertEquals(CachedSnapshot(body, "\"v1\"", 5_000L), cache.read())
    }

    @Test
    fun theNextLoadAsksWithTheStoredEtagAndReusesTheCacheOn304() {
        cache.write(CachedSnapshot(body, "\"v1\"", 1L))
        val transport = FakeTransport.queue(reply(304))
        val result = loaded(repository(transport).load())
        assertEquals("\"v1\"", transport.requests.single().headers["If-None-Match"])
        assertEquals("Synthetic hold.", result.snapshot.verdict.line)
        assertFalse(result.fromCache)
        assertFalse(result.snapshot.stale)
    }

    @Test
    fun aNetworkFailureShowsTheCachedCopyAsStaleWithItsSaveTime() {
        cache.write(CachedSnapshot(body, "\"v1\"", 1_700_000_000L))
        val result = loaded(repository(FakeTransport.queue(IOException("offline"))).load())
        assertTrue(result.fromCache)
        assertTrue(result.snapshot.stale)
        assertEquals("2023-11-14T22:13:20Z", result.snapshot.generatedAt)
    }

    @Test
    fun aCachedCopyKeepsItsOwnGeneratedAt() {
        val dated = body.replace("\"blocks\":[]", "\"generated_at\":\"2024-06-09T08:00:00+00:00\",\"blocks\":[]")
        cache.write(CachedSnapshot(dated, null, 1_700_000_000L))
        val result = loaded(repository(FakeTransport.queue(reply(503))).load())
        assertTrue(result.snapshot.stale)
        assertEquals("2024-06-09T08:00:00+00:00", result.snapshot.generatedAt)
    }

    @Test
    fun aFailureWithNothingCachedIsUnavailable() {
        assertEquals(BriefLoad.Unavailable, repository(FakeTransport.queue(IOException("offline"))).load())
    }

    @Test
    fun noSnapshotYetClearsTheCache() {
        cache.write(CachedSnapshot(body, "\"v1\"", 1L))
        assertEquals(BriefLoad.NoSnapshot, repository(FakeTransport.queue(reply(404))).load())
        assertNull(cache.read())
    }

    @Test
    fun missingConsentClearsTheCache() {
        cache.write(CachedSnapshot(body, "\"v1\"", 1L))
        assertEquals(BriefLoad.ConsentRequired, repository(FakeTransport.queue(reply(403))).load())
        assertNull(cache.read())
    }

    @Test
    fun anEndedSessionIsSignedOut() {
        val transport = FakeTransport.queue(reply(401), reply(401))
        assertEquals(BriefLoad.SignedOut, repository(transport).load())
    }

    @Test
    fun anUnreadableBodyIsNotCachedAndFallsBackToTheLastGoodCopy() {
        cache.write(CachedSnapshot(body, "\"v1\"", 1L))
        val result = loaded(repository(FakeTransport.queue(reply(200, "not json", mapOf("etag" to "\"v2\"")))).load())
        assertTrue(result.fromCache)
        assertEquals("\"v1\"", cache.read()?.etag)
    }

    @Test
    fun aBlankBackendSettingKeepsFixtureMode() {
        val fixture = FixtureBriefRepository({ error("unused") })
        val live = LiveBriefRepository(
            OuraLabApi("https://api.example.test", FakeTransport.queue(), AccessTokenProvider { null }),
            cache,
        )
        fun config(api: String, domain: String, client: String) =
            BackendConfig(api, domain, client, "ouralab://auth/callback", "ouralab://oauth/oura")

        val blanks = listOf(
            config("", "", ""),
            config("https://api.example.test", "", ""),
            config("https://api.example.test", "https://auth.example.test", ""),
            config("", "https://auth.example.test", "client"),
            config("https://api.example.test", "  ", "client"),
        )
        blanks.forEach { config ->
            assertFalse(config.isLive)
            assertSame(fixture, BriefRepositories.select(config, { fixture }, { live }))
        }
        val full = config("https://api.example.test", "https://auth.example.test", "client")
        assertTrue(full.isLive)
        assertSame(live, BriefRepositories.select(full, { fixture }, { live }))
    }

    @Test
    fun theFixtureRepositoryServesTheBundledSampleUnchanged() {
        val source = SnapshotSource { name ->
            assertEquals("normal_day.json", name)
            parseSnapshot(body)
        }
        val result = loaded(FixtureBriefRepository(source).load())
        assertFalse(result.fromCache)
        assertEquals("Synthetic hold.", result.snapshot.verdict.line)
    }
}
