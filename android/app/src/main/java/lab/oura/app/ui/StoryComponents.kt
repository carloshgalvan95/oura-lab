package lab.oura.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.AnimationSpec
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.foundation.Image
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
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
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTag as semanticsTestTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.foundation.Canvas
import lab.oura.app.R
import lab.oura.app.story.Zone
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabPalette
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSize
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStone
import lab.oura.design.OuraLabStroke

/** The spring a selection or a press settles with. Reduced motion takes the short fade instead. */
@Composable
internal fun <T> stoneSpec(): AnimationSpec<T> =
    if (LocalReducedMotion.current) OuraLabMotion.reduced() else OuraLabMotion.stoneSpring()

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
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val press by animateFloatAsState(
        targetValue = if (pressed && onClick != null && !LocalReducedMotion.current) OuraLabMotion.PressScale else 1f,
        animationSpec = stoneSpec(),
        label = "card-press",
    )
    val tap = if (onClick == null) {
        Modifier
    } else {
        Modifier.clickable(interactionSource = interaction, indication = LocalIndication.current, role = Role.Button, onClick = onClick)
    }
    val label = if (description == null && !active) Modifier else Modifier.semantics {
        if (description != null) contentDescription = description
        if (active) selected = true
    }
    val marked = if (active) Modifier.border(OuraLabStroke.Selected, LocalOuraPalette.current.ink, RoundedCornerShape(radius)) else Modifier
    Column(
        modifier
            .graphicsLayer {
                scaleX = press
                scaleY = press
            }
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
            .background(LocalOuraPalette.current.well)
            .wellInnerShadow(),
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

/**
 * The zone stone: a recover circle, a hold dot, a push oval. [scale] only grows the three radii. A
 * [tint] replaces the zone color, which the calibration row uses to draw hold-sized dots in moss.
 */
fun DrawScope.drawStone(
    zone: Zone,
    center: Offset,
    palette: OuraLabPalette,
    scale: Float = 1f,
    hollow: Boolean = false,
    tint: Color? = null,
) {
    when (zone) {
        Zone.Recover -> drawStoneShape(center, OuraLabStone.RecoverRadius.toPx() * scale, OuraLabStone.RecoverRadius.toPx() * scale, tint ?: palette.recover, hollow)
        Zone.Hold -> drawStoneShape(center, OuraLabStone.HoldRadius.toPx() * scale, OuraLabStone.HoldRadius.toPx() * scale, tint ?: palette.hold, hollow)
        Zone.Push -> drawStoneShape(center, OuraLabStone.PushRx.toPx() * scale, OuraLabStone.PushRy.toPx() * scale, tint ?: palette.push, hollow)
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
        if (zone != null) {
            drawStone(zone, center, palette, scale)
        } else {
            val half = OuraLabSpace.Xs.toPx() * scale
            drawLine(palette.noReading, Offset(center.x - half, center.y), Offset(center.x + half, center.y), OuraLabStroke.DataPrimary.toPx(), StrokeCap.Round)
        }
    }
}

/**
 * A pill button. Primary is moss with the on-moss ink, the others are hairline outlined. A
 * [destructive] button is clay with the on-clay ink, so it never reads as the safe primary action.
 */
@Composable
fun OuraButton(
    label: String,
    primary: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    tag: String,
    modifier: Modifier = Modifier,
    destructive: Boolean = false,
) {
    val palette = LocalOuraPalette.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    val filled = primary || destructive
    val fill = if (destructive) palette.clay else if (primary) palette.moss else Color.Transparent
    val ink = if (destructive) palette.ctaOnClay else if (primary) palette.ctaOnMoss else palette.ink
    Box(
        modifier
            .fillMaxWidth()
            .heightIn(min = OuraLabSpace.TouchTarget)
            .clip(shape)
            .background(fill)
            .then(if (filled) Modifier else Modifier.border(OuraLabStroke.Hairline, palette.hairline, shape))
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

/**
 * The feed items that have already played their entrance. A screen holds one ledger above its lazy
 * list, so an item that scrolls off and back composes again without arriving a second time.
 */
class EntranceLedger {
    private val played = HashSet<String>()

    /** True the first time [key] is claimed, false for every later claim. */
    fun claim(key: String): Boolean = played.add(key)
}

/**
 * Fade and rise on first composition. With a [ledger] and a [key] the entrance plays once per
 * ledger, so a card that returns to view is already in place. Reduced motion is a 120 ms crossfade
 * with no rise.
 */
@Composable
fun Modifier.feedEnter(index: Int, ledger: EntranceLedger? = null, key: String? = null): Modifier {
    val reduced = LocalReducedMotion.current
    val play = remember { if (ledger == null || key == null) true else ledger.claim(key) }
    val progress = remember { Animatable(if (play) 0f else 1f) }
    LaunchedEffect(Unit) {
        if (play) progress.animateTo(1f, if (reduced) OuraLabMotion.reduced() else OuraLabMotion.feedEnter(index))
    }
    return graphicsLayer {
        alpha = progress.value
        translationY = if (reduced) 0f else (1f - progress.value) * OuraLabSpace.S.toPx()
    }
}

/** The zone chip tint of a night: a soft wash of its zone color. */
fun zoneChipTint(zone: Zone, palette: OuraLabPalette): Color = when (zone) {
    Zone.Recover -> palette.chipRecover
    Zone.Hold -> palette.chipHold
    Zone.Push -> palette.chipPush
}

/** The words of a zone chip. Each stays at 4.5:1 on its own tint. */
fun zoneChipInk(zone: Zone, palette: OuraLabPalette): Color = when (zone) {
    Zone.Recover -> palette.moss
    Zone.Hold -> palette.ink2
    Zone.Push -> palette.clay
}

@Composable
private fun TonalCapsule(text: String, tint: Color, ink: Color, tag: String, modifier: Modifier = Modifier) {
    BasicText(
        text,
        style = LocalOuraType.current.bodyStrong.copy(color = ink),
        maxLines = 1,
        modifier = modifier
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .background(tint)
            .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs)
            .testTag(tag),
    )
}

/** The zone of a night, as a capsule tinted with that zone. */
@Composable
fun ZoneChip(zone: Zone, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    TonalCapsule("${zone.word} zone", zoneChipTint(zone, palette), zoneChipInk(zone, palette), "zone-chip", modifier)
}

/** The weekly weight trend, as a moss capsule. */
@Composable
fun TrendPill(text: String, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    TonalCapsule(text, palette.chipTrend, palette.moss, "trend-pill", modifier)
}

/** The enso beside a screen title, drawn from the generated mark layers and tinted from the palette. */
@Composable
fun BrandMark(modifier: Modifier = Modifier, size: Dp = OuraLabSize.BrandMark) {
    val palette = LocalOuraPalette.current
    Box(modifier.size(size).clearAndSetSemantics { semanticsTestTag = "brand-mark" }) {
        Image(painterResource(R.drawable.brand_mark_lines), null, Modifier.fillMaxSize(), colorFilter = ColorFilter.tint(palette.ink))
        Image(painterResource(R.drawable.brand_mark_stone), null, Modifier.fillMaxSize(), colorFilter = ColorFilter.tint(palette.clay))
    }
}

/** The Today title with the enso to the left of the word, and the date on the trailing edge. */
@Composable
fun TodayTitle(modifier: Modifier = Modifier, date: java.time.LocalDate? = null, hideDate: Boolean = false) {
    Row(modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        BrandMark()
        Spacer(Modifier.width(OuraLabSize.BrandMarkClear))
        ScreenTitle("Today")
        Spacer(Modifier.weight(1f))
        if (date != null && !hideDate) {
            BasicText(
                lab.oura.app.story.StoryFormat.fullDay(date),
                style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink3),
            )
        }
    }
}
