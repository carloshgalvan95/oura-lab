package lab.oura.app.ui

import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge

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
