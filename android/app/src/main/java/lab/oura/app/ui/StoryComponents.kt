package lab.oura.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.foundation.Canvas
import lab.oura.app.story.Zone
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSize
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStone
import lab.oura.design.OuraLabStroke

/**
 * A story card. It is elevated, holds one finding, and opens a detail when [onClick] is given. When
 * [active] the card is the one whose detail is open beside it, so it takes a 1.5 dp ink border.
 */
@Composable
fun StoryCard(
    modifier: Modifier = Modifier,
    radius: Dp = OuraLabRadius.Story,
    onClick: (() -> Unit)? = null,
    description: String? = null,
    active: Boolean = false,
    content: @Composable () -> Unit,
) {
    val tap = if (onClick == null) Modifier else Modifier.clickable(role = Role.Button, onClick = onClick)
    val label = if (description == null && !active) Modifier else Modifier.semantics {
        if (description != null) contentDescription = description
        if (active) selected = true
    }
    val marked = if (active) Modifier.border(OuraLabStroke.Selected, LocalOuraPalette.current.ink, RoundedCornerShape(radius)) else Modifier
    Column(
        modifier
            .storyCardElevation(radius)
            .then(marked)
            .then(tap)
            .then(label)
            .padding(OuraLabSpace.CardPadding),
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.M),
    ) {
        content()
    }
}

@Composable
fun Kicker(text: String, modifier: Modifier = Modifier) {
    BasicText(
        text.uppercase(),
        style = LocalOuraType.current.kicker.copy(color = LocalOuraPalette.current.ink3),
        modifier = modifier,
    )
}

/** A plot well. Charts sit inside one. */
@Composable
fun Well(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Well))
            .background(LocalOuraPalette.current.well),
    ) {
        content()
    }
}

@Composable
fun AssociationNote(modifier: Modifier = Modifier) {
    BasicText(
        lab.oura.app.story.ASSOCIATION_NOTE,
        style = LocalOuraType.current.annotation.copy(color = LocalOuraPalette.current.ink2),
        modifier = modifier,
    )
}

/** Draws 45 degree lines with a 1 dp stroke and a 5 dp gap. Hatch means early signal and nothing else. */
fun DrawScope.drawHatch(topLeft: Offset, area: Size, color: Color) {
    val gap = OuraLabStroke.HatchGap.toPx() * 1.4142135f
    val width = OuraLabStroke.HatchWidth.toPx()
    clipRect(topLeft.x, topLeft.y, topLeft.x + area.width, topLeft.y + area.height) {
        var x = topLeft.x - area.height
        while (x < topLeft.x + area.width) {
            drawLine(
                color = color,
                start = Offset(x, topLeft.y + area.height),
                end = Offset(x + area.height, topLeft.y),
                strokeWidth = width,
            )
            x += gap
        }
    }
}

/** The `early signal` chip: a hatch swatch, the words, and an ochre edge. */
@Composable
fun EarlyChip(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    Row(
        modifier
            .clip(shape)
            .border(OuraLabStroke.Hairline, palette.ochre, shape)
            .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs)
            .semantics(mergeDescendants = true) { contentDescription = "early signal" },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
    ) {
        Canvas(Modifier.size(OuraLabSpace.M).clip(RoundedCornerShape(OuraLabRadius.Xs))) {
            drawHatch(Offset.Zero, size, palette.earlyHatch)
        }
        BasicText("early signal", style = LocalOuraType.current.caption.copy(color = palette.ochre))
    }
}

/** The zone stone: a recover circle, a hold dot, a push oval. [scale] only grows the three radii. */
fun DrawScope.drawStone(zone: Zone, center: Offset, palette: OuraLabPalette, scale: Float = 1f, hollow: Boolean = false) {
    when (zone) {
        Zone.Recover -> drawStoneShape(center, OuraLabStone.RecoverRadius.toPx() * scale, OuraLabStone.RecoverRadius.toPx() * scale, palette.recover, hollow)
        Zone.Hold -> drawStoneShape(center, OuraLabStone.HoldRadius.toPx() * scale, OuraLabStone.HoldRadius.toPx() * scale, palette.hold, hollow)
        Zone.Push -> drawStoneShape(center, OuraLabStone.PushRx.toPx() * scale, OuraLabStone.PushRy.toPx() * scale, palette.push, hollow)
    }
}

private fun DrawScope.drawStoneShape(center: Offset, rx: Float, ry: Float, color: Color, hollow: Boolean) {
    val topLeft = Offset(center.x - rx, center.y - ry)
    val box = Size(rx * 2, ry * 2)
    if (hollow) {
        drawOval(color, topLeft, box, style = androidx.compose.ui.graphics.drawscope.Stroke(OuraLabStroke.DataSecondary.toPx()))
    } else {
        drawOval(color, topLeft, box)
    }
}

/** One stone in its own box. It speaks its zone to a screen reader. */
@Composable
fun StoneMark(zone: Zone?, modifier: Modifier = Modifier, scale: Float = 1f) {
    val palette = LocalOuraPalette.current
    Canvas(
        modifier
            .size(OuraLabSize.StoneSlot)
            .clearAndSetSemantics { },
    ) {
        if (zone != null) drawStone(zone, center, palette, scale)
    }
}

/** A pill button. Primary is moss with the on-moss ink, the others are hairline outlined. */
@Composable
fun OuraButton(
    label: String,
    primary: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    tag: String,
    modifier: Modifier = Modifier,
) {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    val fill = if (primary) palette.moss else Color.Transparent
    val ink = if (primary) palette.ctaOnMoss else palette.ink
    Box(
        modifier
            .fillMaxWidth()
            .heightIn(min = OuraLabSpace.TouchTarget)
            .clip(shape)
            .background(fill)
            .then(if (primary) Modifier else Modifier.border(OuraLabStroke.Hairline, palette.hairline, shape))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .testTag(tag),
        contentAlignment = Alignment.Center,
    ) {
        BasicText(
            label,
            style = LocalOuraType.current.bodyStrong.copy(color = if (enabled) ink else ink.copy(alpha = 0.5f)),
            modifier = Modifier.padding(horizontal = OuraLabSpace.L, vertical = OuraLabSpace.M),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

/** A compact pill for a single action inside a card or banner. */
@Composable
fun PillButton(label: String, onClick: () -> Unit, tag: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    Box(
        modifier
            .heightIn(min = OuraLabSpace.TouchTarget)
            .clip(shape)
            .background(palette.moss)
            .clickable(role = Role.Button, onClick = onClick)
            .testTag(tag),
        contentAlignment = Alignment.Center,
    ) {
        BasicText(
            label,
            style = LocalOuraType.current.bodyStrong.copy(color = palette.ctaOnMoss),
            modifier = Modifier.padding(horizontal = OuraLabSpace.L, vertical = OuraLabSpace.S),
        )
    }
}

/** The pulse of a loading skeleton. Reduced motion holds one steady level. */
@Composable
fun skeletonAlpha(): Float {
    if (LocalReducedMotion.current) return SkeletonSteady
    val transition = rememberInfiniteTransition(label = "skeleton")
    val value by transition.animateFloat(
        initialValue = SkeletonLow,
        targetValue = SkeletonSteady,
        animationSpec = infiniteRepeatable(OuraLabMotion.skeletonPulse<Float>(), RepeatMode.Reverse),
        label = "skeleton-alpha",
    )
    return value
}

private const val SkeletonLow = 0.45f
private const val SkeletonSteady = 1f

/** A `sand` line the height of one text row. */
@Composable
fun SkeletonLine(widthFraction: Float, modifier: Modifier = Modifier) {
    val alpha = skeletonAlpha()
    Box(
        modifier
            .fillMaxWidth(widthFraction)
            .height(OuraLabChart.SkeletonLine)
            .graphicsLayer { this.alpha = alpha }
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .background(LocalOuraPalette.current.sand),
    )
}

/** A `well` block as a stand-in for a chart. */
@Composable
fun SkeletonWell(height: Dp, modifier: Modifier = Modifier) {
    val alpha = skeletonAlpha()
    Box(
        modifier
            .fillMaxWidth()
            .height(height)
            .graphicsLayer { this.alpha = alpha }
            .clip(RoundedCornerShape(OuraLabRadius.Well))
            .background(LocalOuraPalette.current.well),
    )
}

/** Fade and rise on first composition. Reduced motion is a 120 ms crossfade with no rise. */
@Composable
fun Modifier.feedEnter(index: Int): Modifier {
    val reduced = LocalReducedMotion.current
    val progress = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        progress.animateTo(1f, if (reduced) OuraLabMotion.reduced() else OuraLabMotion.feedEnter(index))
    }
    return graphicsLayer {
        alpha = progress.value
        translationY = if (reduced) 0f else (1f - progress.value) * OuraLabSpace.S.toPx()
    }
}
