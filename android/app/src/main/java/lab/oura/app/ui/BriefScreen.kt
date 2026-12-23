package lab.oura.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.testTag
import java.time.LocalDate
import lab.oura.app.chart.ChartBody
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.HeaderSignalChip
import lab.oura.app.chart.TileOrigin
import lab.oura.app.chart.detailReady
import lab.oura.app.chart.featureLabel
import lab.oura.app.chart.formatMark
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.Snapshot
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun BriefScreenThemed(
    snapshot: Snapshot,
    widthDp: Int,
    dark: Boolean,
    reducedMotion: Boolean,
    onOpenDetail: (String, TileOrigin) -> Unit = { _, _ -> },
    selection: PaneSelection = rememberPaneSelection(snapshot.blocks.firstOrNull()?.id.orEmpty()),
) {
    val canvas = trayCanvas(widthDp)
    val size = OuraLabSizeClass.fromWidth(widthDp.toFloat())
    OuraTheme(dark = dark, typeBase = size.typeBase, reducedMotion = reducedMotion) {
        Box(Modifier.fillMaxSize()) {
            BriefTray(snapshot = snapshot, canvas = canvas, selection = selection, onOpenDetail = onOpenDetail)
            StatusBarScrim(Modifier.align(Alignment.TopStart))
        }
    }
}

@Composable
private fun BriefTray(
    snapshot: Snapshot,
    canvas: TrayCanvas,
    selection: PaneSelection,
    onOpenDetail: (String, TileOrigin) -> Unit,
) {
    val heroId = snapshot.blocks.firstOrNull()?.id.orEmpty()
    val selectedId = selection.selectedId
    if (canvas == TrayCanvas.LANDSCAPE) {
        BackHandler(enabled = selection.backTarget != null) { selection.back() }
    }
    val earlyPhone = canvas == TrayCanvas.PHONE && snapshot.blocks.firstOrNull()?.early == true
    val placed = placedTiles(canvas, snapshot.blocks.size, earlyPhone && !snapshot.meta.quiet)
    val kicker = if (snapshot.meta.quiet || !earlyPhone) kickerLine(snapshot) else "Signals"
    val kickerBox = kickerBox(canvas)
    val titleBox = titleBox(canvas)
    BoxWithConstraints(Modifier.fillMaxSize().testTag("tray")) {
        val pane = BriefGeometry.landscapePane(maxWidth.value, maxHeight.value)
        val tiles = placed.map { if (it.role == "detail") pane else it }
        val header: @Composable () -> Unit = {
            BasicText(
                text = kicker,
                style = LocalOuraType.current.caption.copy(color = LocalOuraPalette.current.ink3),
                modifier = Modifier.offset(kickerBox.x.trayDp(), kickerBox.y.trayDp()).width(kickerBox.w.trayDp()),
            )
            VerdictTitle(
                text = snapshot.verdict.line,
                styles = titleStyles(canvas),
                modifier = Modifier
                    .offset(titleBox.x.trayDp(), titleBox.y.trayDp())
                    .width(titleBox.w.trayDp())
                    .height(titleBox.h.trayDp()),
            )
        }
        val headerScrolls = canvas == TrayCanvas.LANDSCAPE && !snapshot.meta.quiet
        if (!headerScrolls) header()
        if (snapshot.meta.quiet) {
            val well = tiles.firstOrNull() ?: quietWell(canvas)
            RakedEmpty(
                Modifier.offset(well.x.trayDp(), well.y.trayDp()).size(well.w.trayDp(), well.h.trayDp()),
            )
            return@BoxWithConstraints
        }
        if (earlyPhone) {
            EarlyChip(
                Modifier.offset(
                    BriefGeometry.phoneEarlyChip.x.trayDp(),
                    BriefGeometry.phoneEarlyChip.y.trayDp(),
                ),
            )
        }
        val trayScroll = rememberScrollState()
        if (canvas == TrayCanvas.LANDSCAPE) {
            val extra = (snapshot.blocks.size - 3).coerceAtLeast(0)
            Box(Modifier.width(466.trayDp()).fillMaxHeight().verticalScroll(trayScroll)) {
                Box(Modifier.fillMaxWidth().height((704 + extra * 217).trayDp())) {
                    header()
                    tiles.forEachIndexed { index, slot ->
                        if (slot.role == "detail") return@forEachIndexed
                        placeTrayTile(snapshot, canvas, slot, snapshot.blocks.getOrNull(index), index, selection, onOpenDetail)
                    }
                    snapshot.blocks.drop(3).forEachIndexed { index, block ->
                        val y = 720 + index * 217
                        placeTrayTile(
                            snapshot,
                            canvas,
                            TraySlot("cell", 24, y, 418, 201),
                            block,
                            index + 4,
                            selection,
                            onOpenDetail,
                        )
                    }
                }
            }
            tiles.forEachIndexed { index, slot ->
                if (slot.role != "detail") return@forEachIndexed
                placeTrayTile(snapshot, canvas, slot, snapshot.blocks.getOrNull(index), index, selection, onOpenDetail)
            }
        }
        if (canvas != TrayCanvas.LANDSCAPE) tiles.forEachIndexed { index, slot ->
            val block = snapshot.blocks.getOrNull(index)
            val frame = Modifier
                .offset(slot.x.trayDp(), slot.y.trayDp())
                .size(slot.w.trayDp(), slot.h.trayDp())
                .testTag("tile-$index")
            val open = block?.takeIf { detailReady(it.type) }?.let { ready ->
                var from by remember(ready.id) { mutableStateOf(TileOrigin(0f, 0f, 0f, 0f)) }
                Modifier
                    .onGloballyPositioned { coords ->
                        val at = coords.positionInRoot()
                        from = TileOrigin(at.x, at.y, at.x + coords.size.width, at.y + coords.size.height)
                    }
                    .pointerInput(ready.id, canvas, selectedId) {
                        detectTapGestures {
                            onOpenDetail(ready.id, from)
                        }
                    }
            } ?: Modifier
            when {
                canvas == TrayCanvas.PORTRAIT && slot.role == "hero" -> PortraitHero(block, frame.then(open))
                else -> Tile(
                    block,
                    frame.then(open),
                    selected = canvas == TrayCanvas.LANDSCAPE && block?.id == selectedId,
                    stacked = slot.w <= 160,
                    hero = slot.role == "hero",
                    sparkline = slot.role == "cell",
                    oneByOne = oneByOneTile(slot.role, slot.w),
                    chartTag = "chart-$index",
                )
            }
        }
        val note = when {
            canvas != TrayCanvas.PHONE -> null
            earlyPhone -> BriefGeometry.phoneEarlyNote
            else -> BriefGeometry.phoneNote
        }
        if (note != null) {
            BasicText(
                text = "An association, not a cause.",
                style = LocalOuraType.current.annotation.copy(color = LocalOuraPalette.current.ink2),
                modifier = Modifier.offset(note.x.trayDp(), note.y.trayDp()).width(note.w.trayDp()),
            )
        }
    }
}

@Composable
private fun placeTrayTile(
    snapshot: Snapshot,
    canvas: TrayCanvas,
    slot: TraySlot,
    block: ChartBlock?,
    index: Int,
    selection: PaneSelection,
    onOpenDetail: (String, TileOrigin) -> Unit,
) {
    val selectedId = selection.selectedId
    val frame = Modifier
        .offset(slot.x.trayDp(), slot.y.trayDp())
        .size(slot.w.trayDp(), slot.h.trayDp())
        .testTag("tile-$index")
    val open = block?.takeIf { detailReady(it.type) }?.let { ready ->
        var from by remember(ready.id) { mutableStateOf(TileOrigin(0f, 0f, 0f, 0f)) }
        Modifier
            .onGloballyPositioned { coords ->
                val at = coords.positionInRoot()
                from = TileOrigin(at.x, at.y, at.x + coords.size.width, at.y + coords.size.height)
            }
            .pointerInput(ready.id, canvas, selectedId) {
                detectTapGestures {
                    if (canvas == TrayCanvas.LANDSCAPE) {
                        selection.select(ready.id)
                    } else {
                        onOpenDetail(ready.id, from)
                    }
                }
            }
    } ?: Modifier
    when {
        slot.role == "detail" -> LandscapePane(snapshot, selection, slot.w.toFloat(), frame)
        canvas == TrayCanvas.PORTRAIT && slot.role == "hero" -> PortraitHero(block, frame.then(open))
        else -> Tile(
            block,
            frame.then(open),
            selected = canvas == TrayCanvas.LANDSCAPE && block?.id == selectedId,
            stacked = slot.w <= 160,
            hero = slot.role == "hero",
            sparkline = slot.role == "cell",
            oneByOne = oneByOneTile(slot.role, slot.w),
            chartTag = "chart-$index",
        )
    }
}

/** Largest first. A long verdict steps down the type scale, then shrinks the last token, before it would lose words. */
@Composable
private fun titleStyles(canvas: TrayCanvas): List<TextStyle> {
    val type = LocalOuraType.current
    val ink = LocalOuraPalette.current.ink
    val tokens = listOf(type.display, type.titleScreen, type.titleSection, type.titleTile)
    val shrunk = listOf(0.9f, 0.8f, 0.7f).map { factor ->
        type.titleTile.copy(
            fontSize = type.titleTile.fontSize * factor,
            lineHeight = type.titleTile.lineHeight * factor,
        )
    }
    val from = if (canvas == TrayCanvas.PORTRAIT) 0 else 1
    return (tokens.drop(from) + shrunk).map { it.copy(color = ink) }
}

private fun kickerBox(canvas: TrayCanvas): TraySlot = when (canvas) {
    TrayCanvas.PHONE -> BriefGeometry.phoneKicker
    TrayCanvas.COVER -> BriefGeometry.coverKicker
    TrayCanvas.PORTRAIT -> BriefGeometry.portraitKicker
    TrayCanvas.LANDSCAPE -> BriefGeometry.landscapeKicker
}

private fun titleBox(canvas: TrayCanvas): TraySlot = when (canvas) {
    TrayCanvas.PHONE -> BriefGeometry.phoneTitle
    TrayCanvas.COVER -> BriefGeometry.coverTitle
    TrayCanvas.PORTRAIT -> BriefGeometry.portraitTitle
    TrayCanvas.LANDSCAPE -> BriefGeometry.landscapeTitle
}

private fun quietWell(canvas: TrayCanvas): TraySlot = when (canvas) {
    TrayCanvas.PHONE -> BriefGeometry.phoneNormal.first()
    TrayCanvas.COVER -> BriefGeometry.cover.first()
    TrayCanvas.PORTRAIT -> BriefGeometry.portrait.first()
    TrayCanvas.LANDSCAPE -> BriefGeometry.landscape.first()
}

@Composable
private fun Tile(
    block: ChartBlock?,
    modifier: Modifier,
    selected: Boolean,
    stacked: Boolean,
    hero: Boolean,
    sparkline: Boolean,
    oneByOne: Boolean,
    chartTag: String,
) {
    ChartTileFrame(block, modifier, stacked, selected, headerChip = !oneByOne, oneByOne = oneByOne) {
        ChartBody(
            block,
            Modifier.fillMaxWidth().weight(1f).testTag(chartTag),
            hero = hero,
            sparkline = sparkline && block?.type == "line",
            footprint = if (oneByOne) ColumnsFootprint.ONE_BY_ONE else ColumnsFootprint.WIDE,
            suppressEarlyChip = !oneByOne,
        )
    }
}

/**
 * The tile chrome the tray uses: fill, radius, hairline, and [OuraLabSpace.TilePadding]
 * around the header and the chart. Focused previews use the same frame.
 */
@Composable
internal fun ChartTileFrame(
    block: ChartBlock?,
    modifier: Modifier,
    stacked: Boolean,
    selected: Boolean,
    headerChip: Boolean = false,
    oneByOne: Boolean = false,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = LocalOuraPalette.current
    val reduced = LocalReducedMotion.current
    val targetStroke = if (selected) OuraLabStroke.Selected else OuraLabStroke.Hairline
    val stroke = if (reduced) {
        targetStroke
    } else {
        androidx.compose.animation.core.animateDpAsState(
            targetStroke,
            OuraLabMotion.stoneSpring(),
        ).value
    }
    val strokeColor = if (selected) colors.ink else colors.hairline
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(stroke, strokeColor, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding),
    ) {
        Header(block, stacked, headerChip && !stacked && !oneByOne, oneByOne)
        Spacer(Modifier.height(OuraLabSpace.S))
        content()
    }
}

@Composable
private fun LandscapePane(
    snapshot: Snapshot,
    selection: PaneSelection,
    paneWidth: Float,
    modifier: Modifier,
) {
    val reduced = LocalReducedMotion.current
    val heroId = snapshot.blocks.firstOrNull()?.id.orEmpty()
    val backLabel = selection.backTarget?.let { paneBackLabel(it, heroId) }
    if (reduced) {
        DetailScreen(
            block = snapshot.blocks.firstOrNull { it.id == selection.selectedId } ?: snapshot.blocks.first(),
            verdict = snapshot.verdict.line,
            widthDp = 933,
            stale = snapshot.stale,
            onBack = { selection.back() },
            backLabel = backLabel,
            modifier = modifier,
            pane = true,
            paneWidth = paneWidth,
            generatedAt = snapshot.generatedAt,
        )
    } else {
        val rise = with(androidx.compose.ui.platform.LocalDensity.current) { OuraLabSpace.Xs.roundToPx() }
        AnimatedContent(
            targetState = selection.selectedId,
            modifier = modifier,
            transitionSpec = {
                (fadeIn(OuraLabMotion.mistIn()) + slideInVertically { rise }) togetherWith
                    fadeOut(OuraLabMotion.mistOut())
            },
            label = "pane",
        ) { id ->
            val block = snapshot.blocks.firstOrNull { it.id == id } ?: snapshot.blocks.first()
            DetailScreen(
                block = block,
                verdict = snapshot.verdict.line,
                widthDp = 933,
                stale = snapshot.stale,
                onBack = { selection.back() },
                backLabel = backLabel,
                pane = true,
                paneWidth = paneWidth,
                generatedAt = snapshot.generatedAt,
            )
        }
    }
}

/** The pane opens on the hero, which is the day's finding. Going back to it reads "Today". */
internal fun paneBackLabel(previousId: String, heroId: String): String =
    if (previousId == heroId) "Today" else labelFor(previousId)

@Composable
private fun PortraitHero(block: ChartBlock?, modifier: Modifier) {
    val colors = LocalOuraPalette.current
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding),
    ) {
        Header(block, stacked = false, chip = true)
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(Modifier.fillMaxWidth().weight(1f)) {
            Column(Modifier.width(156.trayDp())) {
                val last = block?.index?.lastOrNull { it != null }
                if (last == null) {
                    EmptyFrame(Modifier.fillMaxWidth().height(OuraLabSpace.S5xl))
                } else {
                    BasicText(
                        formatMark(last),
                        style = LocalOuraType.current.metricL.copy(color = colors.ink),
                    )
                }
                Spacer(Modifier.height(OuraLabSpace.S))
                BasicText(
                    "Index today",
                    style = LocalOuraType.current.caption.copy(color = colors.ink2),
                )
                Spacer(Modifier.height(OuraLabSpace.S))
                BasicText(
                    block?.let { "n ${it.n}" } ?: "",
                    style = LocalOuraType.current.micro.copy(color = colors.ink3),
                )
            }
            Spacer(Modifier.width(OuraLabSpace.S2xl))
            ChartBody(
                block,
                Modifier.weight(1f).fillMaxHeight(),
                hero = true,
                sparkline = false,
                suppressEarlyChip = true,
            )
        }
    }
}

@Composable
private fun DetailPane(block: ChartBlock, line: String, modifier: Modifier) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding),
    ) {
        Header(block, stacked = false)
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText(line, style = type.titleSection.copy(color = colors.ink), maxLines = 2)
        Spacer(Modifier.height(OuraLabSpace.M))
        Row(verticalAlignment = Alignment.Bottom) {
            Column {
                EmptyFrame(Modifier.size(140.trayDp(), OuraLabSpace.S5xl))
                BasicText("Index today", style = type.caption.copy(color = colors.ink2))
            }
            Spacer(Modifier.width(OuraLabSpace.L))
            RangeControl()
        }
        Spacer(Modifier.height(OuraLabSpace.L))
        ChartBody(
            block,
            Modifier.fillMaxWidth().height(250.trayDp()),
            hero = false,
            sparkline = false,
            footprint = ColumnsFootprint.DETAIL,
        )
        Spacer(Modifier.height(OuraLabSpace.M))
        BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText(
            "An association, not a cause.",
            style = type.caption.copy(color = colors.ink2),
        )
    }
}

@Composable
private fun RangeControl() {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(
        Modifier
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .background(colors.sunken)
            .padding(OuraLabSpace.Xs),
    ) {
        listOf("1 wk" to false, "1 mo" to true, "3 mo" to false).forEach { (label, on) ->
            BasicText(
                label,
                style = type.label.copy(color = if (on) colors.ink else colors.ink2),
                modifier = Modifier
                    .clip(RoundedCornerShape(OuraLabRadius.Full))
                    .background(if (on) colors.tile else colors.sunken)
                    .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs),
            )
        }
    }
}

@Composable
private fun Header(block: ChartBlock?, stacked: Boolean, chip: Boolean = false, oneByOne: Boolean = false) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val showChip = chip && block?.early == true
    Column {
        if (stacked) {
            BasicText(
                block?.let { labelFor(it.id) } ?: "",
                style = type.label.copy(color = colors.ink2),
                maxLines = 1,
            )
            if (block != null) {
                BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
            }
        } else {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                BasicText(
                    block?.let { labelFor(it.id) } ?: "",
                    style = type.label.copy(color = colors.ink2),
                    modifier = Modifier.weight(1f).testTag("header-title"),
                    maxLines = 1,
                )
                if (showChip) {
                    HeaderSignalChip(Modifier.testTag("header-chip"))
                    Spacer(Modifier.width(OuraLabSpace.S))
                }
                if (block != null) {
                    BasicText(
                        "n ${block.n}",
                        style = type.micro.copy(color = colors.ink3),
                        modifier = Modifier.testTag("header-n"),
                    )
                }
            }
        }
        if (block?.early == true && !showChip && !oneByOne) {
            Spacer(Modifier.height(OuraLabSpace.Xs))
            BasicText("Early signal", style = type.caption.copy(color = colors.ochre))
        }
    }
}

@Composable
private fun EarlyChip(modifier: Modifier) {
    val colors = LocalOuraPalette.current
    BasicText(
        "Early signal",
        style = LocalOuraType.current.micro.copy(color = colors.ochre),
        modifier = modifier
            .border(OuraLabStroke.Hairline, colors.ochre, RoundedCornerShape(OuraLabRadius.Xs))
            .padding(horizontal = OuraLabSpace.S, vertical = OuraLabSpace.Xs),
    )
}

@Composable
private fun EmptyFrame(modifier: Modifier) {
    Box(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Inner))
            .background(LocalOuraPalette.current.sunken),
    )
}

@Composable
private fun RakedEmpty(modifier: Modifier) {
    val colors = LocalOuraPalette.current
    Column(modifier.padding(OuraLabSpace.TilePadding)) {
        repeat(4) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(OuraLabStroke.Hairline)
                    .background(colors.hairline),
            )
            Spacer(Modifier.height(OuraLabSpace.S))
        }
        Box(
            Modifier
                .size(OuraLabSpace.S2xl)
                .clip(CircleShape)
                .background(colors.clay),
        )
    }
}

internal fun kickerLine(snapshot: Snapshot): String {
    val iso = snapshot.blocks.firstNotNullOfOrNull { block -> block.days.lastOrNull() } ?: return "This week"
    val date = runCatching { LocalDate.parse(iso) }.getOrNull() ?: return "This week"
    val dow = listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[date.dayOfWeek.value - 1]
    val month = listOf(
        "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    )[date.monthValue - 1]
    return "This week · $dow ${date.dayOfMonth} $month"
}

internal fun labelFor(id: String): String = when (id) {
    "fatigue" -> "Recovery"
    "weight" -> "Weight"
    "stress_balance" -> "Balance"
    "forest" -> "Associations"
    "lagmap" -> "Lags"
    "bands" -> "Bands"
    else -> featureLabel(id)
}
