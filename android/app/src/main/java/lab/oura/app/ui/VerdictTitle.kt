package lab.oura.app.ui

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints

/** The style a verdict is set in, and how many lines it may use. */
data class VerdictFit(val style: TextStyle, val maxLines: Int)

/**
 * Picks the largest style, in the order given, whose wrapped text fits the box. If none does, the
 * smallest one is used with as many lines as the box holds, and the last line ends in an ellipsis.
 */
fun fitVerdict(
    measurer: TextMeasurer,
    text: String,
    styles: List<TextStyle>,
    widthPx: Int,
    heightPx: Int,
): VerdictFit {
    val width = widthPx.coerceAtLeast(1)
    styles.forEach { style ->
        val laid = measurer.measure(text, style, constraints = Constraints(maxWidth = width))
        if (laid.size.height <= heightPx) return VerdictFit(style, Int.MAX_VALUE)
    }
    val smallest = styles.last()
    val line = measurer.measure("A", smallest).size.height.coerceAtLeast(1)
    return VerdictFit(smallest, (heightPx / line).coerceAtLeast(1))
}

/** The verdict headline. It steps down the type scale before it would cut a word off. */
@Composable
internal fun VerdictTitle(text: String, styles: List<TextStyle>, modifier: Modifier) {
    val measurer = rememberTextMeasurer()
    BoxWithConstraints(modifier) {
        val density = LocalDensity.current
        val fit = fitVerdict(
            measurer,
            text,
            styles,
            with(density) { maxWidth.roundToPx() },
            with(density) { maxHeight.roundToPx() },
        )
        BasicText(
            text = text,
            style = fit.style,
            maxLines = fit.maxLines,
            overflow = TextOverflow.Ellipsis,
        )
    }
}
