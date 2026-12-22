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
 * Opens https pages in a Custom Tab, and falls back to a plain view intent. The attached
 * activity is held weakly, so a rotation never leaks it.
 */
class BrowserLauncher(private val appContext: Context) : UrlOpener {
    private val main = Handler(Looper.getMainLooper())
    private var host: WeakReference<Activity>? = null

    fun attach(activity: Activity) {
        host = WeakReference(activity)
    }

    override fun open(url: String, onFailure: () -> Unit) {
        main.post { if (!launch(url)) onFailure() }
    }

    private fun launch(url: String): Boolean {
        val uri = Uri.parse(url)
        if (uri.scheme != "https") return false
        val activity = host?.get()
        val context: Context = activity ?: appContext
        val newTask = if (activity == null) Intent.FLAG_ACTIVITY_NEW_TASK else 0
        return try {
            val tab = CustomTabsIntent.Builder().build()
            tab.intent.addFlags(newTask)
            tab.launchUrl(context, uri)
            true
        } catch (_: ActivityNotFoundException) {
            try {
                context.startActivity(Intent(Intent.ACTION_VIEW, uri).addFlags(newTask))
                true
            } catch (_: ActivityNotFoundException) {
                false
            }
        }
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
