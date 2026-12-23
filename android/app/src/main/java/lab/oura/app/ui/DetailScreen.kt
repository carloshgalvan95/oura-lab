package lab.oura.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.input.pointer.pointerInput
import dev.chrisbanes.haze.HazeState
import dev.chrisbanes.haze.hazeSource
import dev.chrisbanes.haze.rememberHazeState
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Density
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.drawscope.clipPath
import kotlinx.coroutines.launch
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import lab.oura.app.chart.CALIBRATION_NIGHTS
import lab.oura.app.chart.DetailCanvas
import lab.oura.app.chart.ChartBody
import lab.oura.app.chart.calloutLeft
import lab.oura.app.chart.columnsCallout
import lab.oura.app.chart.columnsMinuteCallout
import lab.oura.app.chart.forestCallout
import lab.oura.app.chart.TileOrigin
import lab.oura.app.chart.bloomClip
import lab.oura.app.chart.lagHitIndex
import lab.oura.app.chart.lagReadout
import lab.oura.app.chart.lagReferenceIndex
import lab.oura.app.chart.lineCallout
import lab.oura.app.chart.markCenter
import lab.oura.app.chart.referenceReadoutIndex
import lab.oura.app.chart.rollingMean
import lab.oura.app.chart.scatterCallout
import lab.oura.app.chart.scatterReadoutIndex
import lab.oura.app.chart.shortDay
import lab.oura.app.chart.snapToIndex
import lab.oura.app.chart.stackedCallout
import lab.oura.app.chart.ColumnsFootprint
import lab.oura.app.chart.DetailPlot
import lab.oura.app.chart.LagInput
import lab.oura.app.chart.LagVariant
import lab.oura.app.chart.detailLabelGap
import lab.oura.app.chart.forestCountLeft
import lab.oura.app.chart.forestSelectionPad
import lab.oura.app.chart.forestTileHeight
import lab.oura.app.chart.formatWeeklySlope
import lab.oura.app.chart.groupForest
import lab.oura.app.chart.lagBodyHeight
import lab.oura.app.chart.layoutLagMap
import lab.oura.app.chart.pebbleRowTop
import lab.oura.app.chart.stoneRadii
import lab.oura.app.chart.LagSlotView
import lab.oura.app.chart.lagLabel
import lab.oura.app.chart.lagSlots
import lab.oura.app.chart.strongestLagPair
import lab.oura.app.chart.layoutSlope
import lab.oura.app.chart.stackedDetailNights
import lab.oura.app.chart.HeaderSignalChip
import lab.oura.app.chart.RakedChart
import lab.oura.app.chart.countZones
import lab.oura.app.chart.cumulativeCrossesZero
import lab.oura.app.chart.cumulativeFigure
import lab.oura.app.chart.detailHeading
import lab.oura.app.chart.detailNote
import lab.oura.app.chart.showsBlockCaption
import lab.oura.app.chart.drawsEwma
import lab.oura.app.chart.forestExposureLabel
import lab.oura.app.chart.forestOutcomeLabel
import lab.oura.app.chart.ForestLabelFit
import lab.oura.app.chart.FOREST_LABEL_LINES
import lab.oura.app.chart.FOREST_LABEL_MIN_DP
import lab.oura.app.chart.fitForestLabels
import lab.oura.app.chart.forestLabelCap
import lab.oura.app.chart.forestOutcomeOptions
import lab.oura.app.chart.forestRowExtra
import lab.oura.app.chart.showsOutcomePill
import lab.oura.app.chart.freshnessLabel
import lab.oura.app.chart.layoutRangeShare
import lab.oura.app.chart.lagDisplay
import lab.oura.app.chart.orderSeries
import lab.oura.app.chart.percentLevel
import lab.oura.app.chart.rangeShares
import lab.oura.app.chart.seriesDisplayName
import lab.oura.app.chart.windowNightCount
import lab.oura.app.chart.detailCanvas
import lab.oura.app.chart.detailMetrics
import lab.oura.app.chart.detailPlotHeight
import lab.oura.app.chart.detailRangeCount
import lab.oura.app.chart.formatMark
import lab.oura.app.chart.lastNightPlace
import lab.oura.app.chart.plotDomain
import lab.oura.app.chart.rangeChoices
import lab.oura.app.chart.showsDerivedWindow
import lab.oura.app.chart.weekdayStyle
import lab.oura.app.chart.zoneName
import java.time.Instant
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.ForestTest
import lab.oura.app.snapshot.StackedSeries
import lab.oura.design.OuraLabDarkColors
import lab.oura.design.OuraLabLightColors
import lab.oura.design.OuraLabMotion
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

@Composable
fun DetailScreen(
    block: ChartBlock,
    verdict: String,
    widthDp: Int,
    stale: Boolean,
    onBack: () -> Unit,
    backLabel: String?,
    modifier: Modifier = Modifier,
    previewReadout: Boolean = false,
    backPreview: Float = 0f,
    pane: Boolean = false,
    paneWidth: Float? = null,
    origin: TileOrigin? = null,
    initialRange: String = "1 mo",
    generatedAt: String? = null,
    now: Instant = Instant.now(),
) {
    val haze = rememberHazeState()
    val reduced = LocalReducedMotion.current
    val bloom = remember { Animatable(if (origin == null || reduced) 1f else 0f) }
    LaunchedEffect(origin, reduced) {
        if (origin != null && !reduced && bloom.value < 1f) {
            bloom.animateTo(1f, OuraLabMotion.inkBloom(false))
        }
    }
    val scope = rememberCoroutineScope()
    fun closeDetail() {
        if (pane || origin == null || reduced) {
            onBack()
        } else {
            scope.launch {
                bloom.animateTo(0f, OuraLabMotion.bloomClose())
                onBack()
            }
        }
    }
    var gesture by remember { androidx.compose.runtime.mutableFloatStateOf(0f) }
    if (!pane && backPreview == 0f) {
        androidx.activity.compose.PredictiveBackHandler { events ->
            try {
                events.collect { gesture = it.progress }
                closeDetail()
            } finally {
                gesture = 0f
            }
        }
    }
    val canvas = detailCanvas(widthDp)
    val metrics = detailMetrics(canvas).let { base ->
        if (pane && paneWidth != null) base.copy(contentWidth = paneWidth) else base
    }
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val hero = block.type == "line" && block.id == "fatigue"
    val early = block.early || (block.n in 1 until CALIBRATION_NIGHTS)
    val low = block.n in 1 until 5
    val empty = detailEmpty(block)
    var range by rememberSaveable(block.id, initialRange) { mutableStateOf(initialRange) }
    var outcome by rememberSaveable(block.id) { mutableStateOf("All") }
    val lagOutcomes = block.cells.map { it.outcome }.distinct()
    val forestGroups = if (block.type == "bars") groupForest(block.tests) else emptyList()
    val forestShown = if (outcome == "All") forestGroups else forestGroups.filter { it.first == outcome }
    val forestOptions = forestOutcomeOptions(forestGroups)
    val source = detailSeries(block)
    val count = detailRangeCount(range, source.size)
    val bodyWidth = (metrics.contentWidth - OuraLabSpace.TilePadding.value * 2).coerceAtLeast(80f)
    val stackedNights = stackedDetailNights(canvas, block.series.firstOrNull()?.values?.size ?: 0, bodyWidth)
    val stackedHave = block.series.firstOrNull()?.values?.size ?: 0
    val folded = block.type == "stacked" && stackedNights < minOf(7, stackedHave)
    val shown = if (block.type == "stacked") stackedBlock(block, stackedNights) else rangedBlock(block, count)
    var readout by remember(block.id, previewReadout, shown.days.size, range) {
        mutableStateOf(if (previewReadout) previewIndex(shown) else null)
    }
    val tappedLag = readout?.let { block.cells.getOrNull(it) }
    val lagPair = if (block.type == "heatmap" && tappedLag != null) {
        tappedLag.predictor to tappedLag.outcome
    } else {
        strongestLagPair(block.cells)
    }
    val last = source.lastOrNull { it != null }
    val held = maxOf(backPreview, gesture)
    val scrim = if (colors.ink.red < 0.5f) OuraLabLightColors.Scrim else OuraLabDarkColors.Scrim
    val bloomFrom = origin?.takeIf { !reduced && bloom.value < 1f }
    Box(
        modifier
            .fillMaxSize()
            .then(
                if (bloomFrom == null) {
                    Modifier
                } else {
                    Modifier.graphicsLayer { alpha = bloom.value }.drawWithContent {
                        val frame = bloomClip(
                            bloomFrom,
                            size.width,
                            size.height,
                            bloom.value,
                            OuraLabRadius.Tile.toPx(),
                        )
                        val path = androidx.compose.ui.graphics.Path().apply {
                            addRoundRect(
                                androidx.compose.ui.geometry.RoundRect(
                                    frame.left,
                                    frame.top,
                                    frame.right,
                                    frame.bottom,
                                    androidx.compose.ui.geometry.CornerRadius(frame.radius),
                                ),
                            )
                        }
                        val content = this
                        clipPath(path) { content.drawContent() }
                    }
                },
            )
            .background(if (held > 0f) scrim else colors.ground)
            .graphicsLayer {
                if (held > 0f) {
                    val scale = androidx.compose.ui.util.lerp(1f, lab.oura.design.OuraLabMotion.BackScaleMin, held)
                    scaleX = scale
                    scaleY = scale
                    clip = true
                    shape = RoundedCornerShape(OuraLabRadius.Tile)
                }
            }
            .background(colors.ground),
    ) {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = metrics.margin.trayDp())
                .testTag("detail"),
        ) {
            if (canvas != DetailCanvas.LANDSCAPE) {
                Spacer(Modifier.height(OuraLabSpace.ScreenTopMa))
            }
            Row(Modifier.fillMaxWidth().height(OuraLabSpace.S4xl), verticalAlignment = Alignment.CenterVertically) {
                if (backLabel != null) {
                    BasicText(
                        "‹ $backLabel",
                        style = type.label.copy(color = colors.ink2),
                        modifier = Modifier.clickable(
                            interactionSource = MutableInteractionSource(),
                            indication = null,
                            onClick = { closeDetail() },
                        ).testTag("detail-back"),
                    )
                }
                if (metrics.controlInTopBar && !empty && block.type == "bars") {
                    if (showsOutcomePill(forestOptions)) {
                        Spacer(Modifier.weight(1f))
                        OutcomePill(forestOptions, outcome) {
                            outcome = it
                            readout = null
                        }
                    }
                } else if (metrics.controlInTopBar && !empty && !early && !low && showsRange(block)) {
                    Spacer(Modifier.weight(1f))
                    ControlPill(rangeChoices(source.size), range) {
                        range = it
                        readout = null
                    }
                }
            }
            val stackedRange = if (block.type == "stacked" && stackedNights <= 7) "1 wk" else range
            val kicker = detailKicker(block, hero, stackedRange, early, folded)
            val age = freshnessLabel(stale, generatedAt, now)
            BasicText(
                if (age != null) "$kicker · $age" else kicker,
                style = type.micro.copy(color = if (stale) colors.ochre else colors.ink3),
            )
            Spacer(Modifier.height(OuraLabSpace.Xs))
            val title = detailHeading(hero, verdict, block.title, labelFor(block.id))
            val showCaption = showsBlockCaption(hero, block.caption, block.n)
            val titleStyle = (if (hero) type.titleSection else type.titleScreen).copy(color = colors.ink)
            if (early && !empty) {
                BasicText(title, style = titleStyle, modifier = Modifier.fillMaxWidth())
                if (showCaption) {
                    BasicText(block.caption, style = type.caption.copy(color = colors.ink2))
                }
                Spacer(Modifier.height(OuraLabSpace.Xs))
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    HeaderSignalChip()
                    Spacer(Modifier.width(OuraLabSpace.S))
                    BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
                }
            } else {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        BasicText(title, style = titleStyle)
                        if (showCaption) {
                            BasicText(block.caption, style = type.caption.copy(color = colors.ink2))
                        }
                    }
                    BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink3))
                }
            }
            val numbered = block.type == "line" || block.type == "columns" || block.type == "scatter"
            if (!empty && !metrics.controlInTopBar && block.type == "bars" && showsOutcomePill(forestOptions)) {
                Spacer(Modifier.height(OuraLabSpace.S))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    OutcomePill(forestOptions, outcome) {
                        outcome = it
                        readout = null
                    }
                }
            }
            if (!empty && !metrics.controlInTopBar && block.type == "heatmap" && canvas != DetailCanvas.PORTRAIT && lagOutcomes.isNotEmpty()) {
                Spacer(Modifier.height(OuraLabSpace.S))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    ControlPill(listOf("All") + lagOutcomes.map { lagDisplay(it, true, block.labels) }, if (outcome == "All") "All" else lagDisplay(outcome, true, block.labels)) { picked ->
                        outcome = if (picked == "All") "All" else lagOutcomes.first { lagDisplay(it, true, block.labels) == picked }
                        readout = null
                    }
                }
            }
            if (!empty && !metrics.controlInTopBar && numbered) {
                Spacer(Modifier.height(OuraLabSpace.S))
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
                    Column(Modifier.weight(1f)) {
                        if (last != null && !low) {
                            BasicText(formatMark(last), style = type.metricXl.copy(color = colors.ink))
                            BasicText(numeralCaption(hero, block, last), style = type.caption.copy(color = colors.ink2))
                        }
                    }
                    if (!early && !low && showsRange(block)) {
                        ControlPill(rangeChoices(source.size), range) {
                            range = it
                            readout = null
                        }
                    }
                }
            }
            Spacer(Modifier.height(OuraLabSpace.M))
            val plot = detailPlotHeight(bodyWidth, metrics.plotAspect)
            val forestRows = forestShown.sumOf { it.second.size }
            val measurer = rememberTextMeasurer()
            val density = LocalDensity.current.density
            val forestFlat = forestShown.flatMap { it.second }
            val forestFit = fitForestLabels(
                measurer = measurer,
                labels = forestFlat.map { forestExposureLabel(it) },
                style = type.label,
                density = density,
                minWidth = FOREST_LABEL_MIN_DP,
                cap = forestLabelCap(bodyWidth, FOREST_LABEL_MIN_DP),
            )
            val forestExtra = forestFit.lines.sumOf { forestRowExtra(it, type.label.lineHeight.value).toDouble() }.toFloat()
            val forestHeadings = forestShown.count { (key, rows) -> forestOutcomeLabel(rows, key).isNotBlank() }
            val lagContent = if (block.type == "heatmap" && !empty) {
                val variant = if (bodyWidth >= 480f) LagVariant.MATRIX else LagVariant.FULL_STRIP
                val model = layoutLagMap(
                    cells = shown.cells.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
                    width = bodyWidth,
                    height = 640f,
                    variant = variant,
                    names = block.labels,
                )
                lagBodyHeight(model)
            } else {
                0f
            }
            val showLane = readout != null && !empty && !folded &&
                block.type != "line" && block.type != "columns"
            val chartDp = when {
                block.type == "bars" && !empty -> forestTileHeight(forestHeadings, forestRows, forestExtra)
                block.type == "heatmap" && !empty -> lagContent + OuraLabSpace.TilePadding.value * 2f
                else -> plot + OuraLabSpace.TilePadding.value * 2
            } + if (showLane) OuraLabSpace.S3xl.value else 0f
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(chartDp.trayDp())
                    .clip(RoundedCornerShape(OuraLabRadius.Tile))
                    .background(colors.tile)
                    .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
                    .padding(OuraLabSpace.TilePadding)
                    .testTag("detail-chart")
                    .pointerInput(block.id, shown, outcome) {
                        detectTapGestures { offset ->
                            readout = if (block.type == "heatmap") {
                                lagReadoutAt(
                                    shown,
                                    outcome,
                                    offset.x,
                                    offset.y,
                                    size.width.toFloat(),
                                    size.height.toFloat(),
                                    readout != null,
                                    type.micro.fontSize.value,
                                    type.micro.lineHeight.value,
                                )
                            } else {
                                snapToIndex(offset.x, seriesCount(shown), 0f, size.width.toFloat())
                            }
                        }
                    }
                    .pointerInput(block.id, shown, outcome) {
                        detectHorizontalDragGestures { change, _ ->
                            readout = if (block.type == "heatmap") {
                                lagReadoutAt(
                                    shown,
                                    outcome,
                                    change.position.x,
                                    change.position.y,
                                    size.width.toFloat(),
                                    size.height.toFloat(),
                                    readout != null,
                                    type.micro.fontSize.value,
                                    type.micro.lineHeight.value,
                                )
                            } else {
                                snapToIndex(change.position.x, seriesCount(shown), 0f, size.width.toFloat())
                            }
                        }
                    },
            ) {
                val text = if (empty || folded) null else readout?.let { calloutFor(shown, it) }
                Box(
                    Modifier
                        .fillMaxSize()
                        .padding(top = if (text != null && showLane) OuraLabSpace.S3xl else 0f.trayDp())
                        .hazeSource(haze),
                ) {
                    if (empty) {
                        RakedChart(Modifier.fillMaxSize(), emptySentence(block))
                    } else if (block.type == "bars") {
                        if (forestShown.isEmpty()) {
                            BasicText(
                                "No balance rows yet.",
                                style = LocalOuraType.current.body.copy(color = colors.ink2),
                            )
                        } else {
                            ForestBody(forestShown, readout, forestFit)
                        }
                    } else if (block.type == "line" || block.type == "columns") {
                        DetailPlot(shown, hero, Modifier.fillMaxSize(), selected = readout)
                    } else {
                        val chartBlock = if (block.type == "heatmap" && outcome != "All") {
                            shown.copy(cells = shown.cells.filter { it.outcome == outcome })
                        } else {
                            shown
                        }
                        ChartBody(
                            chartBlock,
                            Modifier.fillMaxSize(),
                            hero = false,
                            sparkline = false,
                            footprint = ColumnsFootprint.DETAIL,
                            selected = readout,
                        )
                    }
                }
                if (text != null) {
                    CalloutChip(text, haze, colors, readout ?: 0, seriesCount(shown), bodyWidth)
                }
            }
            if (canvas == DetailCanvas.PORTRAIT) {
                Spacer(Modifier.height(OuraLabSpace.CreaseMa))
            }
            if (!empty && !low && hero) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                ZoneTile(shown.index, shown.modes)
            }
            val onWindow = !empty && !low && showsDerivedWindow(seriesCount(shown), seriesCount(block))
            if (!empty && !low && !hero && block.type == "line") {
                val place = lastNightPlace(shown.index)
                if (place != null) {
                    Spacer(Modifier.height(OuraLabSpace.Gutter))
                    LastNightTile(place)
                }
            }
            if (onWindow && block.type == "columns" && block.cumulative.isNotEmpty()) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                RunningTotalTile(block.cumulative)
            }
            if (onWindow && block.type == "columns" && block.weekdayMean.size == 7 && block.weekdayN.size == 7) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                WeekdayTile(block.weekdayMean, block.weekdayN)
            }
            if (!empty && block.type == "scatter" && !low && block.weeklySlope != null && block.slopeLow != null && block.slopeHigh != null) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                SlopeTile(block.slopeLow, block.slopeHigh, block.weeklySlope, block.ciLevel)
            }
            if (!empty && (block.type == "line" || block.type == "columns")) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                NightsTile(shown.index.ifEmpty { shown.balance })
            }
            if (!empty && block.type == "scatter") {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                ReadingsTile(shown.kg)
            }
            if (!empty && block.type == "bars" && forestShown.isNotEmpty()) {
                val flat = forestShown.flatMap { it.second }
                val focus = flat.getOrNull(readout ?: 0) ?: flat.first()
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                ForestFocusTile(focus)
            }
            if (!empty && block.type == "heatmap" && lagPair != null) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                LagPairTile(lagSlots(block.cells, lagPair.first, lagPair.second))
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                LagKeyTile()
            }
            val shares = if (!empty && !low && block.type == "stacked") {
                rangeShares(block.series, block.total, block.rampOrder)
            } else {
                null
            }
            if (shares != null) {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                RangeShareTile(shares)
            }
            if (!empty && block.type == "stacked") {
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                BandLinesTile(orderSeries(shown.series, shown.rampOrder))
                Spacer(Modifier.height(OuraLabSpace.Gutter))
                NightsTile(stackedPresence(shown))
            }
            Spacer(Modifier.height(OuraLabSpace.M))
            BasicText(
                detailNote(hero, block),
                style = type.annotation.copy(color = colors.ink2, fontStyle = FontStyle.Italic),
            )
            Spacer(Modifier.height(OuraLabSpace.SectionGap))
        }
        if (!pane) StatusBarScrim(Modifier.align(Alignment.TopStart))
    }
}

@Composable
private fun CalloutChip(
    text: String,
    haze: HazeState,
    colors: OuraPalette,
    index: Int,
    count: Int,
    width: Float,
) {
    val center = markCenter(index, count.coerceAtLeast(1), 0f, width)
    val left = calloutLeft(center, text.length * 7f, 0f, width)
    GlassCallout(
        text = text,
        hazeState = haze,
        fill = if (colors.ink.red < 0.5f) OuraLabLightColors.GlassDense else OuraLabDarkColors.GlassDense,
        border = if (colors.ink.red < 0.5f) OuraLabLightColors.GlassBorder else OuraLabDarkColors.GlassBorder,
        ink = colors.ink,
        style = LocalOuraType.current.label,
        modifier = Modifier.offset(left.trayDp()),
    )
}

private fun Density.lagReadoutAt(
    block: ChartBlock,
    outcome: String,
    xPx: Float,
    yPx: Float,
    widthPx: Float,
    heightPx: Float,
    lane: Boolean,
    fontSize: Float,
    labelLine: Float,
): Int? {
    val lanePx = if (lane) OuraLabSpace.S3xl.toPx() else 0f
    val x = xPx / density
    val y = (yPx - lanePx) / density
    if (y < 0f) return null
    val drawn = if (outcome == "All") block.cells else block.cells.filter { it.outcome == outcome }
    val width = widthPx / density
    val height = (heightPx - lanePx) / density
    val variant = if (width >= 480f) LagVariant.MATRIX else LagVariant.FULL_STRIP
    val model = layoutLagMap(
        cells = drawn.map { LagInput(it.predictor, it.outcome, it.lag, it.n, it.rho, it.early) },
        width = width,
        height = height,
        variant = variant,
        fontSize = fontSize,
        labelLine = labelLine,
        well = OuraLabSpace.S2xl.value,
        gap = OuraLabSpace.Xs.value,
        pebble = OuraLabStroke.Pebble.value,
        inset = OuraLabSpace.S2xs.value,
        floorDiameter = OuraLabSpace.S.value,
        names = block.labels,
    )
    return lagHitIndex(block.cells, model.wells, x, y)
}

private fun seriesCount(block: ChartBlock): Int = when (block.type) {
    "scatter" -> block.kg.size
    "stacked" -> block.series.firstOrNull()?.values?.size ?: 0
    "bars" -> block.tests.size
    "heatmap" -> block.cells.size
    "columns" -> block.balance.size
    else -> block.index.size
}

private fun previewIndex(block: ChartBlock): Int = when (block.type) {
    "scatter" -> scatterReadoutIndex(block.kg)
    "bars" -> groupForest(block.tests).flatMap { it.second }
        .indexOfFirst { it.exposure == "habit-a" && it.outcome == "index" }
        .let { if (it < 0) 0 else it }
    "heatmap" -> lagReferenceIndex(block.cells)
    else -> referenceReadoutIndex(block.type, seriesCount(block))
}

private fun calloutFor(block: ChartBlock, index: Int): String? {
    val day = shortDay(block.days.getOrNull(index))
    return when (block.type) {
        "columns" -> if (block.stressMin.isNotEmpty() || block.recoveryMin.isNotEmpty()) {
            columnsMinuteCallout(
                day,
                block.balance.getOrNull(index),
                block.stressMin.getOrNull(index),
                block.recoveryMin.getOrNull(index),
            )
        } else {
            columnsCallout(day, block.balance.getOrNull(index))
        }
        "scatter" -> block.kg.getOrNull(index)?.let { scatterCallout(shortDay(block.days.getOrNull(index)), it) }
        "stacked" -> stackedCallout(
            day,
            orderSeries(block.series, block.rampOrder).map { seriesDisplayName(it) to it.values.getOrNull(index) },
        )
        "bars" -> groupForest(block.tests).flatMap { it.second }.getOrNull(index)?.let {
            forestCallout(it.g, it.ciLow, it.ciHigh, it.nWith, it.nWithout, block.ciLevel)
        }
        "heatmap" -> block.cells.getOrNull(index)?.let { lagReadout(it) }
        else -> {
            val smoothed = drawsEwma(block.index, block.ewma)
            val mean = if (smoothed) block.ewma.getOrNull(index) else rollingMean(block.index).getOrNull(index)
            lineCallout(day, block.index.getOrNull(index), mean, smoothed)
        }
    }
}

private fun showsRange(block: ChartBlock): Boolean =
    block.type == "line" || block.type == "columns" || block.type == "scatter" || block.type == "stacked"

/** Picks one outcome of the associations. The rows keep the key, the pill shows the label. */
@Composable
private fun OutcomePill(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    val labelOf = options.toMap()
    val keyOf = options.associate { (key, label) -> label to key }
    ControlPill(
        labels = listOf("All") + options.map { it.second },
        selected = labelOf[selected] ?: "All",
    ) { picked -> onSelect(keyOf[picked] ?: "All") }
}

/** A row of choices. It scrolls sideways when the choices are wider than the room it has. */
@Composable
private fun ControlPill(labels: List<String>, selected: String, onSelect: (String) -> Unit) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val scroll = rememberScrollState()
    Row(
        Modifier
            .clip(RoundedCornerShape(OuraLabRadius.Full))
            .background(colors.sunken)
            .drawWithContent {
                drawContent()
                val fade = OuraLabSpace.L.toPx()
                if (scroll.canScrollForward) {
                    drawRect(
                        Brush.horizontalGradient(
                            listOf(Color.Transparent, colors.sunken),
                            startX = size.width - fade,
                            endX = size.width,
                        ),
                        topLeft = Offset(size.width - fade, 0f),
                        size = Size(fade, size.height),
                    )
                }
                if (scroll.canScrollBackward) {
                    drawRect(
                        Brush.horizontalGradient(
                            listOf(colors.sunken, Color.Transparent),
                            startX = 0f,
                            endX = fade,
                        ),
                        size = Size(fade, size.height),
                    )
                }
            }
            .horizontalScroll(scroll)
            .padding(OuraLabSpace.Xs)
            .testTag("detail-range"),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S2xs),
    ) {
        labels.forEach { label ->
            val on = label == selected
            BasicText(
                label,
                style = type.label.copy(color = if (on) colors.ink else colors.ink2, fontWeight = if (on) FontWeight.SemiBold else FontWeight.Medium),
                maxLines = 1,
                softWrap = false,
                modifier = Modifier
                    .clip(RoundedCornerShape(OuraLabRadius.Full))
                    .background(if (on) colors.tile else colors.sunken)
                    .clickable(
                        interactionSource = MutableInteractionSource(),
                        indication = null,
                        onClick = { onSelect(label) },
                    )
                    .padding(horizontal = OuraLabSpace.M, vertical = OuraLabSpace.Xs),
            )
        }
    }
}

@Composable
private fun NightsTile(values: List<Float?>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-nights"),
    ) {
        BasicText("Nights", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
            values.take(28).forEach { value ->
                val filled = value != null
                Box(
                    Modifier
                        .width(OuraLabStroke.Pebble)
                        .height(OuraLabStroke.Pebble)
                        .background(if (filled) colors.ink2 else colors.tile, CircleShape)
                        .border(OuraLabStroke.Hairline, if (filled) colors.ink2 else colors.stone, CircleShape),
                )
            }
        }
    }
}

@Composable
private fun LastNightTile(place: lab.oura.app.chart.NightPlace) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-last-night"),
    ) {
        BasicText("Where last night sits", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText(
            "low ${formatMark(place.low)} · last ${formatMark(place.last)} · high ${formatMark(place.high)}",
            style = type.caption.copy(color = colors.ink),
        )
    }
}

@Composable
private fun RunningTotalTile(values: List<Float?>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-running-total"),
    ) {
        BasicText("Running total", style = type.label.copy(color = colors.ink2))
        val figure = cumulativeFigure(values)
        if (figure != null) {
            Spacer(Modifier.height(OuraLabSpace.Xs))
            BasicText(figure, style = type.caption.copy(color = colors.ink), modifier = Modifier.testTag("detail-running-figure"))
        }
        Spacer(Modifier.height(OuraLabSpace.S))
        val crosses = cumulativeCrossesZero(values)
        val curveDomain = plotDomain(values, includeZero = crosses)
        Canvas(Modifier.fillMaxWidth().height(OuraLabSpace.S3xl * 2)) {
            val present = values.mapIndexedNotNull { index, value -> value?.let { index to it } }
            if (present.isEmpty()) return@Canvas
            val span = (curveDomain.second - curveDomain.first).coerceAtLeast(0.2f)
            fun yOf(value: Float) = size.height - (value - curveDomain.first) / span * size.height
            fun xOf(index: Int) = size.width * index / (values.size - 1).coerceAtLeast(1)
            if (crosses) {
                val zero = yOf(0f)
                drawLine(colors.stone, Offset(0f, zero), Offset(size.width, zero), OuraLabStroke.Hairline.toPx())
            }
            var previous: Offset? = null
            present.forEach { (index, value) ->
                val point = Offset(xOf(index), yOf(value))
                previous?.let { drawLine(colors.moss, it, point, OuraLabStroke.DataPrimary.toPx()) }
                previous = point
            }
        }
    }
}

@Composable
private fun WeekdayTile(means: List<Float?>, counts: List<Int>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val letters = listOf("M", "T", "W", "T", "F", "S", "S")
    val domain = plotDomain(means, includeZero = true)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-weekday"),
    ) {
        BasicText("By weekday", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            means.forEachIndexed { index, mean ->
                val count = counts.getOrNull(index) ?: 0
                val style = weekdayStyle(index, count)
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Canvas(Modifier.width(OuraLabSpace.M).height(OuraLabSpace.S3xl)) {
                        val span = (domain.second - domain.first).coerceAtLeast(0.2f)
                        val value = mean ?: 0f
                        val y = size.height - (value - domain.first) / span * size.height
                        val top = minOf(y, size.height)
                        val bottom = maxOf(y, size.height)
                        val height = (bottom - top).coerceAtLeast(1f)
                        val dash = PathEffect.dashPathEffect(floatArrayOf(4f, 3f))
                        if (style == "hollow" || mean == null) {
                            drawRect(
                                colors.stone,
                                Offset(0f, top),
                                Size(size.width, height),
                                style = Stroke(OuraLabStroke.Hairline.toPx(), pathEffect = dash),
                            )
                        } else {
                            drawRect(if (value >= 0f) colors.moss else colors.clay, Offset(0f, top), Size(size.width, height))
                            if (style == "hatched") {
                                drawLine(colors.stone, Offset(0f, top), Offset(size.width, top + height), OuraLabStroke.Hairline.toPx())
                            }
                        }
                    }
                    BasicText(letters[index], style = type.micro.copy(color = colors.ink3))
                    BasicText(count.toString(), style = type.micro.copy(color = colors.ink2))
                }
            }
        }
    }
}

@Composable
private fun ZoneTile(values: List<Float?>, modes: List<String?> = emptyList()) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val counts = countZones(values, modes)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-zones"),
    ) {
        BasicText("Nights by zone", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        listOf("recover" to counts.recover, "hold" to counts.hold, "push" to counts.push).forEach { (name, count) ->
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                BasicText(name, style = type.micro.copy(color = colors.ink3), modifier = Modifier.width(OuraLabSpace.S5xl))
                Row(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                    repeat(count.coerceAtMost(18)) {
                        val color = when (name) {
                            "recover" -> colors.recover
                            "push" -> colors.push
                            else -> colors.hold
                        }
                        Box(Modifier.width(OuraLabStroke.Pebble).height(OuraLabStroke.Pebble).background(color, CircleShape))
                    }
                }
                BasicText("$count", style = type.micro.copy(color = colors.ink))
            }
            Spacer(Modifier.height(OuraLabSpace.Xs))
        }
    }
}

private fun detailKicker(block: ChartBlock, hero: Boolean, range: String, early: Boolean, folded: Boolean): String {
    if (hero) return "Today's finding"
    val kind = when (block.type) {
        "columns" -> "Columns"
        "scatter" -> "Scatter"
        "stacked" -> "Stacked"
        "bars" -> "Forest"
        "heatmap" -> "Heatmap"
        else -> "Line"
    }
    if (folded) return "$kind · weekly means"
    if (block.type == "bars") {
        val nights = windowNightCount(block.windowStart, block.windowEnd)
        return if (nights != null) "$kind · nights in the last $nights days" else kind
    }
    if (block.type == "heatmap") {
        val days = block.windowDays
        return if (days != null && days > 0) "$kind · last $days days" else kind
    }
    if (early) return kind
    val window = when (range) {
        "1 wk" -> "last 7 days"
        "3 mo" -> "last 90 days"
        else -> "last 28 days"
    }
    return "$kind · $window"
}

private fun numeralCaption(hero: Boolean, block: ChartBlock, last: Float): String {
    if (hero) return "${block.unit.ifBlank { "index" }} today, ${zoneName(last)} zone"
    if (block.type == "scatter") {
        val name = block.unit.ifBlank { "kg" }
        return "$name, last reading"
    }
    if (block.type == "columns" && block.stressMin.isNotEmpty()) return "min, last night"
    return "last night"
}

private fun detailSeries(block: ChartBlock): List<Float?> = when (block.type) {
    "columns" -> block.balance
    "scatter" -> block.kg
    else -> block.index
}

private fun detailEmpty(block: ChartBlock): Boolean = when (block.type) {
    "scatter" -> block.n == 0 || block.kg.isEmpty()
    "stacked" -> block.n == 0 || block.series.isEmpty()
    "bars" -> block.n == 0 || block.tests.isEmpty()
    "heatmap" -> block.n == 0 || block.cells.isEmpty()
    "columns" -> block.n == 0 || block.balance.isEmpty()
    else -> block.n == 0 || block.index.isEmpty()
}

private fun stackedBlock(block: ChartBlock, count: Int): ChartBlock {
    if (count <= 0) return block
    return block.copy(
        days = block.days.takeLast(count),
        series = block.series.map { series -> series.copy(values = series.values.takeLast(count)) },
    )
}

private fun stackedPresence(block: ChartBlock): List<Float?> {
    val count = block.series.maxOfOrNull { it.values.size } ?: 0
    return List(count) { index ->
        if (block.series.any { it.values.getOrNull(index) != null }) 1f else null
    }
}

private fun rangedBlock(block: ChartBlock, count: Int): ChartBlock {
    if (count >= detailSeries(block).size && block.type != "scatter") return block
    val days = block.days.takeLast(count)
    return when (block.type) {
        "scatter" -> block.copy(n = count.coerceAtMost(block.kg.size), days = days, kg = block.kg.takeLast(count))
        "columns" -> block.copy(
            n = count,
            days = days,
            balance = block.balance.takeLast(count),
            stressMin = block.stressMin.takeLast(count),
            recoveryMin = block.recoveryMin.takeLast(count),
            cumulative = block.cumulative.takeLast(count),
        )
        else -> block.copy(
            n = count,
            days = days,
            index = block.index.takeLast(count),
            ewma = block.ewma.takeLast(count),
            modes = block.modes.takeLast(count),
        )
    }
}

private fun emptySentence(block: ChartBlock): String = when (block.type) {
    "columns" -> "No balance yet. Columns start after the first day."
    "scatter" -> "No readings yet. Points appear after the first weigh in."
    "stacked" -> "No bands yet. Columns start after the first night."
    "bars" -> "No associations yet. Each habit needs nights with and without it."
    "heatmap" -> "No lag readings yet."
    else -> "No readings yet. The chart starts after the first night."
}

@Composable
private fun RangeShareTile(shares: List<lab.oura.app.chart.BandShare>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val density = LocalDensity.current
    val measurer = rememberTextMeasurer()
    val label = type.micro.copy(color = colors.ink)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-range-share"),
    ) {
        BasicText("Range share", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val texts = shares.map { "${it.label} ${it.percent}%" }
            val textWidths = texts.map { measurer.measure(it, label).size.width / density.density }
            val segments = layoutRangeShare(shares, maxWidth.value, textWidths)
            val inks = listOf(colors.ink, colors.stone, colors.sand)
            Column {
                Canvas(Modifier.fillMaxWidth().height(OuraLabSpace.L)) {
                    segments.forEachIndexed { index, segment ->
                        val left = segment.left * this.density
                        val span = segment.width * this.density
                        if (index == segments.lastIndex) {
                            drawRect(colors.tile, Offset(left, 0f), Size(span, size.height))
                            drawRect(
                                colors.ink,
                                Offset(left, 0f),
                                Size(span, size.height),
                                style = Stroke(OuraLabStroke.Hairline.toPx()),
                            )
                        } else {
                            drawRect(inks[index % inks.size], Offset(left, 0f), Size(span, size.height))
                        }
                    }
                }
                Spacer(Modifier.height(OuraLabSpace.Xs))
                Box(Modifier.fillMaxWidth().height(OuraLabSpace.Xl)) {
                    segments.forEach { segment ->
                        BasicText(
                            segment.text,
                            style = label,
                            maxLines = 1,
                            modifier = Modifier.offset(x = segment.textLeft.dp),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun SlopeTile(low: Float, high: Float, slope: Float?, level: Float?) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-slope"),
    ) {
        BasicText("Weekly slope", style = type.label.copy(color = colors.ink2))
        if (slope != null) {
            val levelText = percentLevel(level)?.let { "$it interval" }
            BasicText(
                listOfNotNull(formatWeeklySlope(slope), levelText).joinToString(" · "),
                style = type.micro.copy(color = colors.ink),
            )
        }
        Spacer(Modifier.height(OuraLabSpace.S))
        Canvas(Modifier.fillMaxWidth().height(OuraLabSpace.S4xl)) {
            val mark = layoutSlope(low, high, size.width / density)
            val y = mark.y * density
            drawLine(colors.stone, Offset(28f * density, y), Offset(size.width - 28f * density, y), OuraLabStroke.Hairline.toPx())
            drawLine(
                colors.moss,
                Offset(mark.lowX * density, y),
                Offset(mark.highX * density, y),
                OuraLabStroke.DataPrimary.toPx(),
                cap = StrokeCap.Round,
            )
            drawCircle(colors.ink, OuraLabStroke.Point.toPx() / 2f, Offset(mark.zeroX * density, y))
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            BasicText("down", style = type.micro.copy(color = colors.ink3), modifier = Modifier.weight(1f))
            BasicText("0", style = type.micro.copy(color = colors.ink))
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterEnd) {
                BasicText("up", style = type.micro.copy(color = colors.ink3))
            }
        }
    }
}

@Composable
private fun ForestBody(groups: List<Pair<String, List<ForestTest>>>, selected: Int?, fit: ForestLabelFit) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val low = groups.minOf { pair -> pair.second.minOf { minOf(it.ciLow, it.g) } }.coerceAtMost(0f)
    val high = groups.maxOf { pair -> pair.second.maxOf { maxOf(it.ciHigh, it.g) } }.coerceAtLeast(0f)
    Column(Modifier.fillMaxSize()) {
        groups.forEach { (outcome, rows) ->
            val heading = forestOutcomeLabel(rows, outcome)
            if (heading.isNotBlank()) {
                BasicText(heading, style = type.micro.copy(color = colors.ink3), maxLines = 1)
            }
            rows.forEach { row ->
                val on = selected != null && groups.flatMap { it.second }.indexOf(row) == selected
                Row(
                    Modifier
                        .fillMaxWidth()
                        .then(
                            if (on) {
                                Modifier.border(
                                    OuraLabStroke.DataSecondary,
                                    colors.ink,
                                    RoundedCornerShape(OuraLabRadius.Xs),
                                )
                            } else {
                                Modifier
                            },
                        )
                        .padding(horizontal = forestSelectionPad().trayDp()),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    BasicText(
                        forestExposureLabel(row),
                        style = type.label.copy(color = colors.ink2),
                        maxLines = FOREST_LABEL_LINES,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.width(fit.width.trayDp()).testTag("detail-forest-label"),
                    )
                    Canvas(Modifier.weight(1f).height(OuraLabSpace.Xl)) {
                        val span = (high - low).coerceAtLeast(0.2f)
                        fun xOf(value: Float) = ((value - low) / span).coerceIn(0f, 1f) * size.width
                        val y = size.height / 2f
                        val hollow = row.nWith < 5 || row.nWithout < 5
                        drawLine(colors.ink, Offset(xOf(row.ciLow), y), Offset(xOf(row.ciHigh), y), OuraLabStroke.DataSecondary.toPx())
                        val radius = OuraLabSpace.S.toPx() / 2f
                        if (hollow) {
                            drawCircle(colors.tile, radius, Offset(xOf(row.g), y))
                            drawCircle(colors.moss, radius, Offset(xOf(row.g), y), style = androidx.compose.ui.graphics.drawscope.Stroke(OuraLabStroke.DataSecondary.toPx()))
                        } else {
                            drawCircle(colors.moss, radius, Offset(xOf(row.g), y))
                        }
                    }
                    Spacer(Modifier.width(forestCountLeft(0f).trayDp()))
                    BasicText(
                        "n ${row.nWith}·${row.nWithout}",
                        style = type.micro.copy(color = colors.ink3),
                    )
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            BasicText("less", style = type.micro.copy(color = colors.ink3))
            BasicText("0", style = type.micro.copy(color = colors.ink))
            BasicText("more", style = type.micro.copy(color = colors.ink3))
        }
    }
}

@Composable
private fun ForestFocusTile(row: ForestTest) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-forest-focus"),
    ) {
        BasicText(forestExposureLabel(row), style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Canvas(Modifier.weight(1f).height(OuraLabSpace.S3xl)) {
                val low = minOf(row.ciLow, row.g, 0f)
                val high = maxOf(row.ciHigh, row.g, 0f)
                val span = (high - low).coerceAtLeast(0.2f)
                fun xOf(value: Float) = ((value - low) / span).coerceIn(0f, 1f) * size.width
                val y = size.height / 2f
                drawLine(colors.ink, Offset(xOf(row.ciLow), y), Offset(xOf(row.ciHigh), y), OuraLabStroke.DataSecondary.toPx())
                drawCircle(colors.moss, OuraLabSpace.S.toPx() / 2f, Offset(xOf(row.g), y))
            }
            Spacer(Modifier.width(detailLabelGap().trayDp()))
            BasicText(formatMark(row.g), style = type.metricXl.copy(color = colors.ink))
        }
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText("Nights with", style = type.micro.copy(color = colors.ink3))
        Spacer(Modifier.height(pebbleRowTop(0f).trayDp()))
        PebbleCount(row.nWith, colors.moss)
        Spacer(Modifier.height(OuraLabSpace.S))
        BasicText("Nights without", style = type.micro.copy(color = colors.ink3))
        Spacer(Modifier.height(pebbleRowTop(0f).trayDp()))
        PebbleCount(row.nWithout, colors.ink3)
    }
}

@Composable
private fun LagPairTile(slots: List<LagSlotView>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-lag-pair"),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            slots.forEach { slot ->
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.size(OuraLabSpace.S3xl)) {
                        Canvas(Modifier.matchParentSize()) {
                            val radius = OuraLabRadius.Xs.toPx()
                            drawRoundRect(
                                colors.sunken,
                                cornerRadius = androidx.compose.ui.geometry.CornerRadius(radius),
                            )
                            val rho = slot.rho
                            if (slot.paired && rho != null) {
                                val (rx, ry) = stoneRadii(
                                    rho,
                                    slot.n,
                                    size.minDimension - OuraLabSpace.Xs.toPx(),
                                    OuraLabStroke.Pebble.toPx(),
                                    OuraLabSpace.S.toPx(),
                                )
                                val paint = if (rho >= 0f) colors.moss else colors.clay
                                drawOval(
                                    paint,
                                    topLeft = Offset(size.width / 2f - rx, size.height / 2f - ry),
                                    size = androidx.compose.ui.geometry.Size(rx * 2f, ry * 2f),
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(OuraLabSpace.Xs))
                    BasicText(slot.word, style = type.micro.copy(color = colors.ink3))
                    BasicText(
                        if (!slot.paired || slot.rho == null) "not paired" else formatMark(slot.rho),
                        style = type.label.copy(color = colors.ink),
                    )
                    if (slot.paired) {
                        BasicText("n ${slot.n}", style = type.micro.copy(color = colors.ink3))
                    }
                }
            }
        }
    }
}

@Composable
private fun LagKeyTile() {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-lag-key"),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Canvas(Modifier.size(OuraLabSpace.S)) {
                drawCircle(colors.moss, size.minDimension / 2f)
            }
            Spacer(Modifier.width(OuraLabSpace.Xs))
            BasicText("together", style = type.micro.copy(color = colors.ink2))
        }
        Spacer(Modifier.height(OuraLabSpace.Xs))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Canvas(Modifier.width(OuraLabSpace.L).height(OuraLabSpace.Xs)) {
                drawOval(colors.clay)
            }
            Spacer(Modifier.width(OuraLabSpace.Xs))
            BasicText("opposite", style = type.micro.copy(color = colors.ink2))
        }
        Spacer(Modifier.height(OuraLabSpace.Xs))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Canvas(Modifier.width(OuraLabSpace.S3xl).height(OuraLabSpace.M)) {
                val radii = listOf(2f, 3.2f, 4.6f)
                radii.forEachIndexed { index, radius ->
                    drawCircle(colors.ink2, radius * density, Offset((6f + index * 12f) * density, size.height / 2f))
                }
            }
            Spacer(Modifier.width(OuraLabSpace.Xs))
            BasicText("stronger", style = type.micro.copy(color = colors.ink2))
        }
    }
}

@Composable
private fun PebbleCount(count: Int, color: androidx.compose.ui.graphics.Color) {
    Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
        repeat(count.coerceAtMost(16)) {
            Box(Modifier.width(OuraLabStroke.Pebble).height(OuraLabStroke.Pebble).background(color, CircleShape))
        }
    }
}

@Composable
private fun BandLinesTile(series: List<StackedSeries>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val inks = listOf(colors.ink, colors.stone, colors.sand, colors.ink3)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-bands"),
    ) {
        BasicText("Each band on its own", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Canvas(Modifier.fillMaxWidth().height(OuraLabSpace.S5xl)) {
            series.take(4).forEachIndexed { index, item ->
                val ink = inks[index % inks.size]
                val present = item.values.mapIndexedNotNull { at, value -> value?.let { at to it } }
                if (present.size < 2) return@forEachIndexed
                val last = present.last().first.coerceAtLeast(1)
                present.zipWithNext().forEach { (start, end) ->
                    if (end.first != start.first + 1) return@forEach
                    val x0 = size.width * start.first / last
                    val x1 = size.width * end.first / last
                    val y0 = size.height * (1f - (start.second / 0.5f).coerceIn(0f, 1f))
                    val y1 = size.height * (1f - (end.second / 0.5f).coerceIn(0f, 1f))
                    drawLine(ink, Offset(x0, y0), Offset(x1, y1), OuraLabStroke.Sparkline.toPx())
                }
            }
        }
    }
}

@Composable
private fun ReadingsTile(values: List<Float?>) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding)
            .testTag("detail-readings"),
    ) {
        BasicText("Readings", style = type.label.copy(color = colors.ink2))
        Spacer(Modifier.height(OuraLabSpace.S))
        Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
            values.take(28).filterNotNull().forEach { _ ->
                Box(
                    Modifier
                        .width(OuraLabStroke.Pebble)
                        .height(OuraLabStroke.Pebble)
                        .background(colors.ink2, CircleShape),
                )
            }
        }
    }
}
