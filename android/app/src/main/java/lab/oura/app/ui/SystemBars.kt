package lab.oura.app.ui

import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsTopHeight
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

/**
 * Bar icons follow the surface behind them: dark icons on the light ground, light icons on the
 * dark one. The bars are transparent, so the ground shows through.
 */
fun systemBarStyle(darkSurface: Boolean): SystemBarStyle =
    if (darkSurface) {
        SystemBarStyle.dark(Color.TRANSPARENT)
    } else {
        SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
    }

fun ComponentActivity.applySystemBars(darkSurface: Boolean = false) {
    val style = systemBarStyle(darkSurface)
    enableEdgeToEdge(statusBarStyle = style, navigationBarStyle = style)
}

/**
 * A strip in the ground color over the status bar. Content that scrolls up stops at the bar
 * instead of passing under the clock and the icons. It is as tall as the status bar inset, so it
 * is empty on a window without one.
 */
@Composable
fun StatusBarScrim(modifier: Modifier = Modifier, insets: WindowInsets = WindowInsets.statusBars) {
    Box(
        modifier
            .fillMaxWidth()
            .windowInsetsTopHeight(insets)
            .background(LocalOuraPalette.current.ground)
            .testTag("status-scrim"),
    )
}
