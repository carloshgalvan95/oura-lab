package lab.oura.app.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import dev.chrisbanes.haze.HazeInput
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.blur.HazeBlurStyle
import dev.chrisbanes.haze.blur.hazeBlur
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun GlassCallout(
    text: String,
    hazeState: HazeState,
    fill: Color,
    border: Color,
    ink: Color,
    style: TextStyle,
    modifier: Modifier = Modifier,
) {
    val shape = RoundedCornerShape(OuraLabRadius.M)
    Box(
        modifier
            .clip(shape)
            .hazeBlur(
                HazeInput.Sources(hazeState),
                HazeBlurStyle {
                    blurRadius(OuraLabSpace.S2xl)
                    backgroundColor(fill)
                },
            )
            .border(OuraLabStroke.Hairline, border, shape)
            .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.Xs),
    ) {
        BasicText(text, style = style.copy(color = ink, fontWeight = FontWeight.SemiBold), maxLines = 1)
    }
}
