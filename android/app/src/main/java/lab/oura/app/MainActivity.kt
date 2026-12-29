package lab.oura.app

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.window.layout.FoldingFeature
import androidx.window.layout.WindowInfoTracker
import java.time.Instant
import java.time.ZoneId
import lab.oura.app.live.LiveController
import lab.oura.app.live.LiveState
import lab.oura.app.live.LiveViewModel
import lab.oura.app.snapshot.AssetSnapshotSource
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.story.StoryBuilder
import lab.oura.app.story.freshnessOf
import lab.oura.app.story.parseInstant
import lab.oura.app.ui.AppShell
import lab.oura.app.ui.LiveAccount
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.LiveStatusScreen
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.Posture
import lab.oura.app.ui.ThemePreference
import lab.oura.app.ui.ThemeStore
import lab.oura.app.ui.applySystemBars
import lab.oura.app.ui.postureFrom
import lab.oura.design.OuraLabSizeClass

class MainActivity : ComponentActivity() {
    private var live: LiveViewModel? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        applySystemBars()
        val config = BackendConfig.fromBuildConfig()
        if (!config.isLive) {
            setContent { FixtureHost() }
            return
        }
        val model = ViewModelProvider(this, LiveFactory(applicationContext, config))[LiveViewModel::class.java]
        live = model
        model.launcher.attach(this)
        if (!model.started) {
            model.started = true
            val link = intent?.dataString
            if (link == null || !model.controller.handleLink(link)) model.controller.start()
        }
        setContent { LiveHost(model.controller) }
    }

    override fun onResume() {
        super.onResume()
        live?.controller?.onAppResumed()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val model = live ?: return
        model.launcher.attach(this)
        intent.dataString?.let { model.controller.handleLink(it) }
    }
}

private class LiveFactory(
    private val appContext: Context,
    private val config: BackendConfig,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T = LiveViewModel(appContext, config) as T
}

@Composable
private fun FixtureHost() {
    val context = LocalContext.current
    val snapshot = remember { AssetSnapshotSource(context.assets).load("normal_day.json") }
    ThemedApp { preference, onPreference, width ->
        val feed = remember(snapshot) { StoryBuilder.from(snapshot) }
        val now = remember(snapshot) { snapshot.generatedAt?.let(::parseInstant) ?: Instant.now() }
        AppShell(
            feed = feed,
            freshness = freshnessOf(snapshot, feed, now),
            zone = ZoneId.systemDefault(),
            theme = preference,
            onTheme = onPreference,
            live = null,
            refreshing = false,
            onRefresh = {},
            windowWidth = width,
            posture = rememberPosture(),
        )
    }
}

@Composable
private fun LiveHost(controller: LiveController) {
    val state = controller.state
    val busy = controller.busy
    val actions = remember(controller) {
        LiveActions(
            signIn = controller::signIn,
            connectOura = controller::connectOura,
            refresh = { controller.refresh() },
            disconnectOura = controller::disconnectOura,
            deleteMyData = controller::deleteMyData,
            signOut = controller::signOut,
            acceptConsent = controller::acceptConsent,
        )
    }
    ThemedApp { preference, onPreference, width ->
        if (state is LiveState.Ready) {
            val snapshot: Snapshot = state.snapshot
            val feed = remember(snapshot) { StoryBuilder.from(snapshot) }
            AppShell(
                feed = feed,
                freshness = freshnessOf(snapshot, feed, Instant.now()),
                zone = ZoneId.systemDefault(),
                theme = preference,
                onTheme = onPreference,
                live = LiveAccount(state, busy, actions),
                refreshing = busy,
                onRefresh = { controller.refresh() },
                windowWidth = width,
                posture = rememberPosture(),
            )
        } else {
            LiveStatusScreen(state = state, busy = busy, actions = actions)
        }
    }
}

/**
 * The theme and the size class for the whole app. The choice lives in plain preferences, and the bar
 * icons follow the palette that is drawn, not only the system setting.
 */
@Composable
private fun ThemedApp(body: @Composable (ThemePreference, (ThemePreference) -> Unit, Dp) -> Unit) {
    val context = LocalContext.current
    val activity = context as ComponentActivity
    val store = remember { ThemeStore(context.getSharedPreferences(ThemeStore.FILE, Context.MODE_PRIVATE)) }
    var preference by remember { mutableStateOf(store.read()) }
    val dark = preference.resolveDark(isSystemInDarkTheme())
    DisposableEffect(preference, dark) {
        activity.applySystemBars(if (preference == ThemePreference.System) null else dark)
        onDispose { }
    }
    val reduced = remember {
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
    }
    val width = LocalConfiguration.current.screenWidthDp.dp
    OuraTheme(dark = dark, sizeClass = OuraLabSizeClass.fromWidth(width.value), reducedMotion = reduced) {
        body(preference, { chosen ->
            preference = chosen
            store.write(chosen)
        }, width)
    }
}

/** The fold the window reports, in dp. A device without a fold stays flat. */
@Composable
private fun rememberPosture(): Posture {
    val activity = LocalContext.current as ComponentActivity
    val density = LocalDensity.current
    val info by remember { WindowInfoTracker.getOrCreate(activity).windowLayoutInfo(activity) }.collectAsState(null)
    val fold = info?.displayFeatures?.filterIsInstance<FoldingFeature>()?.firstOrNull() ?: return Posture.Unfolded
    val bounds = fold.bounds
    return with(density) {
        postureFrom(
            halfOpened = fold.state == FoldingFeature.State.HALF_OPENED,
            horizontal = fold.orientation == FoldingFeature.Orientation.HORIZONTAL,
            leftDp = bounds.left.toDp().value,
            topDp = bounds.top.toDp().value,
            rightDp = bounds.right.toDp().value,
            bottomDp = bounds.bottom.toDp().value,
        )
    }
}
