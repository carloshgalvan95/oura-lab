package lab.oura.app.ui

import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsTopHeight
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.Dp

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

/** Follows the system theme, which is also what [lab.oura.app.ui.OuraTheme] is given. */
fun systemFollowingBarStyle(): SystemBarStyle = SystemBarStyle.auto(Color.TRANSPARENT, Color.TRANSPARENT)

/**
 * Draws edge to edge. With no [darkSurface] the bar icons follow the system theme, so they match
 * the ground the app paints. A value forces one style, which tests use.
 */
fun ComponentActivity.applySystemBars(darkSurface: Boolean? = null) {
    val style = if (darkSurface == null) systemFollowingBarStyle() else systemBarStyle(darkSurface)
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

/** The height of the system navigation inset, or 0 on a window without one. */
@Composable
internal fun navigationBarBottom(): Dp = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
