package lab.oura.app

import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.material3.windowsizeclass.ExperimentalMaterial3WindowSizeClassApi
import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.material3.windowsizeclass.calculateWindowSizeClass
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.window.layout.WindowInfoTracker
import lab.oura.app.snapshot.AssetSnapshotSource
import lab.oura.app.chart.TileOrigin
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.OuraTheme
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabSizeClass

class MainActivity : ComponentActivity() {
    private lateinit var windowInfo: WindowInfoTracker

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        windowInfo = WindowInfoTracker.getOrCreate(this)
        setContent { BriefHost() }
    }
}

@OptIn(ExperimentalMaterial3WindowSizeClassApi::class)
@Composable
private fun BriefHost() {
    val context = LocalContext.current
    val snapshot = remember {
        AssetSnapshotSource(context.assets).load("normal_day.json")
    }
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
    val nav = rememberNavController()
    var origin by remember { mutableStateOf<TileOrigin?>(null) }
    val open = if (reduced) OuraLabMotion.reduced<Float>() else OuraLabMotion.inkBloom(false)
    val close = if (reduced) OuraLabMotion.reduced<Float>() else OuraLabMotion.bloomClose()
    NavHost(navController = nav, startDestination = "brief") {
        composable("brief") {
            BriefScreenThemed(
                snapshot = snapshot,
                widthDp = width,
                dark = false,
                reducedMotion = reduced,
                onOpenDetail = { id, from ->
                    origin = from
                    nav.navigate("detail/$id")
                },
            )
        }
        composable(
            route = "detail/{blockId}",
            enterTransition = { fadeIn(open) },
            exitTransition = { fadeOut(close) },
            popEnterTransition = { fadeIn(open) },
            popExitTransition = { fadeOut(close) },
        ) { entry ->
            val id = entry.arguments?.getString("blockId").orEmpty()
            val block = snapshot.blocks.firstOrNull { it.id == id } ?: return@composable
            val size = OuraLabSizeClass.fromWidth(width.toFloat())
            OuraTheme(dark = false, typeBase = size.typeBase, reducedMotion = reduced) {
                DetailScreen(
                    block = block,
                    verdict = snapshot.verdict.line,
                    widthDp = width,
                    stale = snapshot.stale,
                    onBack = { nav.popBackStack() },
                    backLabel = "Today",
                    origin = origin,
                    generatedAt = snapshot.generatedAt,
                )
            }
        }
    }
}
