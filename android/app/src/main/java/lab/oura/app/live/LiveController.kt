package lab.oura.app.live

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import java.net.URI
import java.time.Clock
import java.time.Duration
import java.time.Instant
import java.util.concurrent.Executor
import java.util.concurrent.atomic.AtomicInteger
import lab.oura.app.auth.AuthSession
import lab.oura.app.auth.CallbackParser
import lab.oura.app.auth.CallbackResult
import lab.oura.app.auth.SignInOutcome
import lab.oura.app.network.ApiError
import lab.oura.app.network.ApiResult
import lab.oura.app.network.OuraLabApi
import lab.oura.app.snapshot.BriefLoad
import lab.oura.app.snapshot.BriefRepository
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.SnapshotCache
import lab.oura.app.story.StoryBuilder
import lab.oura.app.story.freshnessOf

sealed interface LiveState {
    data object Loading : LiveState

    data class SignedOut(val notice: String? = null) : LiveState

    /** Signed in, but there is no snapshot yet. */
    data class NeedsOura(val needsReauth: Boolean = true, val notice: String? = null) : LiveState

    data class ConsentNeeded(val notice: String? = null) : LiveState

    data class Failure(val notice: String) : LiveState

    data class Ready(
        val snapshot: Snapshot,
        val needsReauth: Boolean = false,
        val offline: Boolean = false,
        val notice: String? = null,
    ) : LiveState
}

/** Where a page is shown. */
enum class BrowserTarget {
    /** An in-app Custom Tab. It suits a page that only needs to return a redirect. */
    CustomTab,

    /** The default browser app, outside this app. Oura's consent page needs it to be usable. */
    ExternalBrowser,
}

/** Opens a URL in the browser on the main thread. [onFailure] runs when nothing could show it. */
fun interface UrlOpener {
    fun open(url: String, target: BrowserTarget, onFailure: () -> Unit)
}

/**
 * Drives live mode. Work runs on [executor], one task at a time, and the result lands in [state].
 * Strings are user copy only. Nothing here logs a token, a body, or an identifier.
 */
class LiveController(
    private val auth: AuthSession,
    private val api: OuraLabApi,
    private val repository: BriefRepository,
    private val cache: SnapshotCache,
    private val opener: UrlOpener,
    private val cognitoRedirectUri: String,
    private val ouraReturnUri: String,
    private val executor: Executor,
    private val clock: Clock = Clock.systemUTC(),
) {
    private val running = AtomicInteger(0)

    @Volatile
    private var lastAutoRefresh: Instant? = null

    /** True from the moment the Oura page is handed to the browser until the app hears back. */
    @Volatile
    private var awaitingOura = false

    var state: LiveState by mutableStateOf(LiveState.Loading)
        private set

    var busy: Boolean by mutableStateOf(false)
        private set

    fun start() = run(showLoading = true) {
        if (auth.isSignedIn()) load(null) else state = LiveState.SignedOut()
    }

    fun signIn() = run(showLoading = false) {
        val url = auth.beginSignIn()
        opener.open(url, BrowserTarget.CustomTab) {
            state = LiveState.SignedOut("No browser could open the sign-in page.")
        }
    }

    /** Handles a deep link. Returns true when it was one of the two callbacks. */
    fun handleLink(link: String): Boolean {
        if (CallbackParser.parse(link, ouraReturnUri) !is CallbackResult.Unrelated) {
            handleOuraReturn(link)
            return true
        }
        if (CallbackParser.parse(link, cognitoRedirectUri) is CallbackResult.Unrelated) return false
        run(showLoading = true) {
            if (auth.isSignedIn()) load(null) else completeSignIn(link)
        }
        return true
    }

    /**
     * The external browser gives no signal when the user comes back by hand, so a return to the app
     * after the Oura page was opened reloads the state. The return link, when it arrives first,
     * clears the flag, so one return never reloads twice.
     */
    fun onAppResumed() {
        if (awaitingOura) {
            awaitingOura = false
            refresh()
            return
        }
        refreshIfStale()
    }

    /**
     * A brief that went stale while the app was away is reloaded once on return. A second return
     * within [AUTO_REFRESH_GAP] does not ask again, so a snapshot that is still old on the server
     * does not cost a request on every resume.
     */
    private fun refreshIfStale() {
        val ready = state as? LiveState.Ready ?: return
        if (busy) return
        val now = clock.instant()
        val last = lastAutoRefresh
        if (last != null && Duration.between(last, now) < AUTO_REFRESH_GAP) return
        val feed = StoryBuilder.from(ready.snapshot)
        if (!freshnessOf(ready.snapshot, feed, now).stale) return
        lastAutoRefresh = now
        refresh()
    }

    fun refresh(notice: String? = null) = run(showLoading = state !is LiveState.Ready) { load(notice) }

    /** Records consent for the text this build shows. The Connect Oura step only follows it. */
    fun acceptConsent() = run(showLoading = false) {
        when (val result = api.recordConsent(ConsentText.VERSION)) {
            is ApiResult.Success -> afterConsent()
            is ApiResult.Failed -> handleFailure(result.error, "Could not save your consent. Try again.")
            ApiResult.NotModified -> Unit
        }
    }

    fun connectOura() = run(showLoading = false) {
        when (val result = api.connectOura()) {
            is ApiResult.Success -> {
                awaitingOura = true
                opener.open(result.value, BrowserTarget.ExternalBrowser) {
                    awaitingOura = false
                    state = withNotice("No browser could open the Oura page.")
                }
            }
            is ApiResult.Failed -> handleFailure(result.error, "Could not start the Oura connection. Try again.")
            ApiResult.NotModified -> Unit
        }
    }

    fun disconnectOura() = run(showLoading = false) {
        when (val result = api.disconnect()) {
            is ApiResult.Success ->
                if (result.value) load("Oura is disconnected.") else state = withNotice("Could not disconnect Oura. Try again.")
            is ApiResult.Failed -> handleFailure(result.error, "Could not disconnect Oura. Try again.")
            ApiResult.NotModified -> Unit
        }
    }

    /** Deletes the account's server data. The account goes with it, so the session ends. */
    fun deleteMyData() = run(showLoading = false) {
        when (val result = api.deleteMyData()) {
            is ApiResult.Success -> if (result.value) {
                auth.clearLocal()
                cache.clear()
                state = LiveState.SignedOut("Your data and account were deleted.")
            } else {
                state = withNotice("Could not delete your data. Try again.")
            }
            is ApiResult.Failed -> handleFailure(result.error, "Could not delete your data. Try again.")
            ApiResult.NotModified -> Unit
        }
    }

    fun signOut() = run(showLoading = false) {
        auth.signOut()
        cache.clear()
        state = LiveState.SignedOut()
    }

    private fun handleOuraReturn(link: String) {
        awaitingOura = false
        val status = CallbackParser.queryOf(URI(link).rawQuery)["status"]
        val notice = if (status == "ok") {
            "Oura is connected. Your first brief appears after the next sync."
        } else {
            "Oura was not connected. Try again."
        }
        refresh(notice)
    }

    private fun completeSignIn(link: String) {
        when (val outcome = auth.completeSignIn(link)) {
            SignInOutcome.SignedIn -> load(null)
            SignInOutcome.NetworkFailure ->
                state = LiveState.SignedOut("Could not reach the sign-in service. Try again.")
            is SignInOutcome.Rejected ->
                state = LiveState.SignedOut("Sign-in did not finish. Try again.")
            SignInOutcome.NotACallback -> state = if (auth.isSignedIn()) state else LiveState.SignedOut()
        }
    }

    /**
     * After a new consent text is accepted, an already connected account still holds the old
     * scopes until Oura is authorized again. Offer that reconnect before reading the brief.
     */
    private fun afterConsent() {
        load(null)
        val connected = (api.status() as? ApiResult.Success)?.value?.needsReauth == false
        if (!connected) return
        state = when (val current = state) {
            is LiveState.Ready -> current.copy(needsReauth = true, notice = ConsentText.RECONNECT)
            is LiveState.NeedsOura -> current.copy(needsReauth = true, notice = ConsentText.RECONNECT)
            else -> current
        }
    }

    private fun load(notice: String?) {
        when (val result = repository.load()) {
            is BriefLoad.Loaded -> {
                val reauth = (api.status() as? ApiResult.Success)?.value?.needsReauth ?: false
                state = LiveState.Ready(
                    snapshot = result.snapshot,
                    needsReauth = reauth,
                    offline = result.fromCache,
                    notice = notice,
                )
            }
            BriefLoad.NoSnapshot -> {
                val reauth = (api.status() as? ApiResult.Success)?.value?.needsReauth ?: true
                state = LiveState.NeedsOura(needsReauth = reauth, notice = notice)
            }
            BriefLoad.ConsentRequired -> state = LiveState.ConsentNeeded(notice)
            BriefLoad.SignedOut -> endSession("Your session ended. Sign in again.")
            BriefLoad.Unavailable -> state = LiveState.Failure("Could not load your brief. Check the connection and refresh.")
        }
    }

    private fun handleFailure(error: ApiError, fallback: String) {
        when (error) {
            ApiError.Unauthorized -> endSession("Your session ended. Sign in again.")
            ApiError.NoConsent -> state = LiveState.ConsentNeeded()
            ApiError.ConsentOutdated -> state = LiveState.ConsentNeeded(ConsentText.OUTDATED)
            ApiError.NotFound, ApiError.Server, ApiError.Network -> state = withNotice(fallback)
        }
    }

    private fun withNotice(notice: String): LiveState = when (val current = state) {
        is LiveState.Ready -> current.copy(notice = notice)
        is LiveState.NeedsOura -> current.copy(notice = notice)
        is LiveState.ConsentNeeded -> current.copy(notice = notice)
        is LiveState.SignedOut -> current.copy(notice = notice)
        else -> LiveState.Failure(notice)
    }

    private fun endSession(notice: String) {
        auth.clearLocal()
        cache.clear()
        state = LiveState.SignedOut(notice)
    }

    private fun run(showLoading: Boolean, block: () -> Unit) {
        if (showLoading) state = LiveState.Loading
        running.incrementAndGet()
        busy = true
        executor.execute {
            try {
                block()
            } catch (_: Exception) {
                state = LiveState.Failure("Something went wrong. Refresh to try again.")
            } finally {
                busy = running.decrementAndGet() > 0
            }
        }
    }

    private companion object {
        val AUTO_REFRESH_GAP: Duration = Duration.ofMinutes(5)
    }
}
