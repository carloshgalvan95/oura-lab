package lab.oura.app.live

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import androidx.browser.customtabs.CustomTabsIntent
import androidx.lifecycle.ViewModel
import java.io.File
import java.lang.ref.WeakReference
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import lab.oura.app.BackendConfig
import lab.oura.app.auth.AuthSession
import lab.oura.app.auth.CognitoClient
import lab.oura.app.auth.CognitoConfig
import lab.oura.app.auth.EncryptedPendingAuthStore
import lab.oura.app.auth.EncryptedTokenStorage
import lab.oura.app.auth.KeystoreSecretBox
import lab.oura.app.network.OuraLabApi
import lab.oura.app.network.UrlConnectionTransport
import lab.oura.app.snapshot.EncryptedSnapshotCache
import lab.oura.app.snapshot.LiveBriefRepository

/**
 * Opens https pages. [BrowserTarget.CustomTab] uses a Custom Tab and falls back to a plain view
 * intent. [BrowserTarget.ExternalBrowser] asks for the default browser app and falls back to a
 * plain view intent. The attached activity is held weakly, so a rotation never leaks it.
 */
class BrowserLauncher(private val appContext: Context) : UrlOpener {
    private val main = Handler(Looper.getMainLooper())
    private var host: WeakReference<Activity>? = null

    fun attach(activity: Activity) {
        host = WeakReference(activity)
    }

    override fun open(url: String, target: BrowserTarget, onFailure: () -> Unit) {
        main.post { if (!launch(url, target)) onFailure() }
    }

    private fun launch(url: String, target: BrowserTarget): Boolean {
        val uri = Uri.parse(url)
        if (uri.scheme != "https") return false
        val activity = host?.get()
        val context: Context = activity ?: appContext
        val newTask = if (activity == null) Intent.FLAG_ACTIVITY_NEW_TASK else 0
        return when (target) {
            BrowserTarget.CustomTab -> launchCustomTab(context, uri, newTask) || launchView(context, uri, newTask, browserOnly = false)
            BrowserTarget.ExternalBrowser ->
                launchView(context, uri, newTask, browserOnly = true) || launchView(context, uri, newTask, browserOnly = false)
        }
    }

    private fun launchCustomTab(context: Context, uri: Uri, newTask: Int): Boolean = try {
        val tab = CustomTabsIntent.Builder().build()
        tab.intent.addFlags(newTask)
        tab.launchUrl(context, uri)
        true
    } catch (_: ActivityNotFoundException) {
        false
    }

    /**
     * With [browserOnly] the intent resolves to the default browser app, so a verified app link
     * handler cannot take the page and no Custom Tab hosts it. Without it, any app may answer.
     */
    private fun launchView(context: Context, uri: Uri, newTask: Int, browserOnly: Boolean): Boolean = try {
        val view = Intent(Intent.ACTION_VIEW, uri).addFlags(newTask)
        if (browserOnly) {
            view.addCategory(Intent.CATEGORY_BROWSABLE)
            view.selector = Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_BROWSER)
        }
        context.startActivity(view)
        true
    } catch (_: ActivityNotFoundException) {
        false
    }
}

/** Live-mode object graph. It lives in a [ViewModel], so it survives a rotation or a fold. */
class LiveViewModel(appContext: Context, config: BackendConfig) : ViewModel() {
    private val executor: ExecutorService = Executors.newSingleThreadExecutor()
    val launcher = BrowserLauncher(appContext)
    val controller: LiveController
    var started: Boolean = false

    init {
        val dir: File = appContext.noBackupFilesDir
        val box = KeystoreSecretBox.create(KEY_ALIAS)
        val transport = UrlConnectionTransport()
        val tokens = EncryptedTokenStorage(File(dir, "tokens.bin"), box)
        val cognitoConfig = CognitoConfig(config.cognitoDomain, config.cognitoClientId, config.cognitoRedirectUri)
        val auth = AuthSession(
            config = cognitoConfig,
            cognito = CognitoClient(cognitoConfig, transport),
            tokens = tokens,
            pending = EncryptedPendingAuthStore(File(dir, "pending.bin"), box),
        )
        val api = OuraLabApi(config.apiBaseUrl, transport, auth)
        val cache = EncryptedSnapshotCache(File(dir, "snapshot.bin"), box)
        controller = LiveController(
            auth = auth,
            api = api,
            repository = LiveBriefRepository(api, cache),
            cache = cache,
            opener = launcher,
            cognitoRedirectUri = config.cognitoRedirectUri,
            ouraReturnUri = config.ouraReturnUri,
            executor = executor,
        )
    }

    override fun onCleared() {
        executor.shutdown()
    }

    private companion object {
        const val KEY_ALIAS = "oura_lab_local_v1"
    }
}
