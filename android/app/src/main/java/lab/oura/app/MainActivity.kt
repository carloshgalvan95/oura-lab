package lab.oura.app

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.material3.windowsizeclass.ExperimentalMaterial3WindowSizeClassApi
import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.material3.windowsizeclass.calculateWindowSizeClass
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.window.layout.WindowInfoTracker
import lab.oura.app.snapshot.AssetSnapshotSource
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.chart.TileOrigin
import lab.oura.app.live.LiveController
import lab.oura.app.live.LiveState
import lab.oura.app.live.LiveViewModel
import lab.oura.app.ui.AccountEntry
import lab.oura.app.ui.AccountSheet
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.LiveStatusScreen
import lab.oura.app.ui.OuraOverlayTheme
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.PaneSelection
import lab.oura.app.ui.TrayCanvas
import lab.oura.app.ui.rememberPaneSelection
import lab.oura.app.ui.trayCanvas
import lab.oura.app.ui.applySystemBars
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabSizeClass

class MainActivity : ComponentActivity() {
    private lateinit var windowInfo: WindowInfoTracker
    private var live: LiveViewModel? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        applySystemBars()
        windowInfo = WindowInfoTracker.getOrCreate(this)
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
    val snapshot = remember {
        AssetSnapshotSource(context.assets).load("normal_day.json")
    }
    BriefHost(snapshot = snapshot, account = null)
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
    val measured = LocalConfiguration.current.screenWidthDp
    val dark = isSystemInDarkTheme()
    if (state is LiveState.Ready) {
        var sheetOpen by remember { mutableStateOf(false) }
        BriefHost(
            snapshot = state.snapshot,
            account = {
                AccountEntry { sheetOpen = true }
                if (sheetOpen) {
                    AccountSheet(state = state, busy = busy, actions = actions, onClose = { sheetOpen = false })
                }
            },
        )
    } else {
        val size = OuraLabSizeClass.fromWidth(measured.toFloat())
        OuraTheme(dark = dark, typeBase = size.typeBase, reducedMotion = false) {
            LiveStatusScreen(state = state, busy = busy, actions = actions)
        }
    }
}

@OptIn(ExperimentalMaterial3WindowSizeClassApi::class)
@Composable
private fun BriefHost(snapshot: Snapshot, account: (@Composable BoxScope.() -> Unit)?) {
    val context = LocalContext.current
    val current by rememberUpdatedState(snapshot)
    val reduced = remember {
        Settings.Global.getFloat(
            context.contentResolver,
            Settings.Global.ANIMATOR_DURATION_SCALE,
            1f,
        ) == 0f
    }
    val measured = LocalConfiguration.current.screenWidthDp
    val width = when (calculateWindowSizeClass(context as ComponentActivity).widthSizeClass) {
        WindowWidthSizeClass.Compact -> measured.coerceAtMost(599)
        WindowWidthSizeClass.Medium -> measured.coerceIn(600, 839)
        else -> measured.coerceAtLeast(840)
    }
    val dark = isSystemInDarkTheme()
    val nav = rememberNavController()
    val heroId = current.blocks.firstOrNull()?.id.orEmpty()
    val selection = rememberPaneSelection(heroId)
    val expanded = trayCanvas(width) == TrayCanvas.LANDSCAPE
    var origin by remember { mutableStateOf<TileOrigin?>(null) }
    val open = if (reduced) OuraLabMotion.reduced<Float>() else OuraLabMotion.inkBloom(false)
    val close = if (reduced) OuraLabMotion.reduced<Float>() else OuraLabMotion.bloomClose()
    NavHost(navController = nav, startDestination = "brief") {
        composable("brief") {
            val brief: @Composable () -> Unit = {
                BriefScreenThemed(
                    snapshot = current,
                    widthDp = width,
                    dark = dark,
                    reducedMotion = reduced,
                    selection = selection,
                    onOpenDetail = { id, from ->
                        origin = from
                        nav.navigate("detail/$id")
                    },
                )
            }
            if (account == null) {
                brief()
            } else {
                Box(Modifier.fillMaxSize()) {
                    brief()
                    OuraOverlayTheme(
                        dark = dark,
                        typeBase = OuraLabSizeClass.fromWidth(width.toFloat()).typeBase,
                        reducedMotion = reduced,
                    ) {
                        Box(Modifier.fillMaxSize()) { account() }
                    }
                }
            }
        }
        composable(
            route = "detail/{blockId}",
            enterTransition = { fadeIn(open) },
            exitTransition = { fadeOut(close) },
            popEnterTransition = { fadeIn(open) },
            popExitTransition = { fadeOut(close) },
        ) { entry ->
            val id = entry.arguments?.getString("blockId").orEmpty()
            if (expanded) return@composable
            val block = current.blocks.firstOrNull { it.id == id } ?: return@composable
            val size = OuraLabSizeClass.fromWidth(width.toFloat())
            OuraTheme(dark = dark, typeBase = size.typeBase, reducedMotion = reduced) {
                DetailScreen(
                    block = block,
                    verdict = current.verdict.line,
                    widthDp = width,
                    stale = current.stale,
                    onBack = { nav.popBackStack() },
                    backLabel = "Today",
                    origin = origin,
                    generatedAt = current.generatedAt,
                )
            }
        }
    }

    KeepDetailAcrossLayouts(nav, selection, heroId, expanded)
}

/**
 * The expanded layout shows a detail in its pane, the others push a screen. When the window moves
 * between them, for example on a rotation, the open detail follows instead of falling back to the
 * brief.
 */
@Composable
private fun KeepDetailAcrossLayouts(
    nav: NavHostController,
    selection: PaneSelection,
    heroId: String,
    expanded: Boolean,
) {
    var wasExpanded by rememberSaveable { mutableStateOf(expanded) }
    LaunchedEffect(expanded) {
        if (expanded == wasExpanded) return@LaunchedEffect
        wasExpanded = expanded
        if (expanded) {
            val open = nav.currentBackStackEntry?.arguments?.getString("blockId")
            selection.reset(heroId)
            if (open != null) {
                selection.select(open)
                nav.popBackStack()
            }
        } else {
            val id = selection.selectedId
            if (id.isNotEmpty() && id != heroId) nav.navigate("detail/$id")
        }
    }
}
