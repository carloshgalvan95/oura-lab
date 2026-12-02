package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.Snapshot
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
) {
    val size = OuraLabSizeClass.fromWidth(widthDp.toFloat())
    OuraTheme(dark = dark, typeBase = size.typeBase, reducedMotion = reducedMotion) {
        BriefTray(snapshot = snapshot, widthDp = widthDp)
    }
}

@Composable
private fun BriefTray(snapshot: Snapshot, widthDp: Int) {
    val size = OuraLabSizeClass.fromWidth(widthDp.toFloat())
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        Modifier
            .fillMaxSize()
            .padding(horizontal = size.margin, vertical = OuraLabSpace.ScreenTopMa),
    ) {
        BasicText(
            text = snapshot.verdict.line,
            style = type.titleScreen.copy(color = colors.ink),
            maxLines = 3,
        )
        Spacer(Modifier.height(OuraLabSpace.TitleGap))
        if (snapshot.meta.quiet) {
            RakedEmpty()
            return@Column
        }
        when (size) {
            OuraLabSizeClass.COMPACT -> CompactTray(snapshot, cover = widthDp >= 450)
            OuraLabSizeClass.MEDIUM -> MediumTray(snapshot)
            OuraLabSizeClass.EXPANDED -> ExpandedTray(snapshot)
        }
    }
}

@Composable
private fun CompactTray(snapshot: Snapshot, cover: Boolean) {
    val blocks = snapshot.blocks
    val hero = blocks.firstOrNull()
    if (hero != null) {
        Tile(hero, Modifier.fillMaxWidth(), tall = true)
    }
    Spacer(Modifier.height(OuraLabSpace.Gutter))
    Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Gutter)) {
        val next = blocks.getOrNull(1)
        if (next != null) {
            Tile(next, Modifier.weight(1f), tall = false)
        }
        if (!cover) {
            NoteCell(Modifier.weight(1f))
        } else {
            val third = blocks.getOrNull(2)
            if (third != null) {
                Tile(third, Modifier.weight(1f), tall = false)
            }
        }
    }
}

@Composable
private fun MediumTray(snapshot: Snapshot) {
    val blocks = snapshot.blocks
    val hero = blocks.firstOrNull()
    if (hero != null) {
        Tile(hero, Modifier.fillMaxWidth(), tall = true)
    }
    Spacer(Modifier.height(OuraLabSpace.CreaseMa))
    Row(horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.Gutter)) {
        snapshot.blocks.drop(1).take(4).forEach { block ->
            Tile(block, Modifier.weight(1f), tall = false)
        }
    }
}

@Composable
private fun ColumnScope.ExpandedTray(snapshot: Snapshot) {
    val blocks = snapshot.blocks
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(
        Modifier.fillMaxWidth().weight(1f),
        horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.CreaseMa),
    ) {
        Column(
            Modifier.weight(1f).fillMaxHeight(),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Gutter),
        ) {
            blocks.take(3).forEachIndexed { index, block ->
                Tile(
                    block,
                    Modifier.fillMaxWidth().weight(if (index == 0) 2f else 1f),
                    tall = index == 0,
                    flexible = true,
                )
            }
        }
        Column(Modifier.weight(1f).fillMaxHeight()) {
            val selected = blocks.firstOrNull()
            val title = if (selected == null) "Detail" else "Detail, ${labelFor(selected.id)}"
            BasicText(title, style = type.titleTile.copy(color = colors.ink))
            Spacer(Modifier.height(OuraLabSpace.S))
            EmptyFrame(Modifier.fillMaxWidth().weight(1f))
        }
    }
}

@Composable
private fun Tile(block: ChartBlock, modifier: Modifier, tall: Boolean, flexible: Boolean = false) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Column(
        modifier
            .clip(RoundedCornerShape(OuraLabRadius.Tile))
            .background(colors.tile)
            .border(OuraLabStroke.Hairline, colors.hairline, RoundedCornerShape(OuraLabRadius.Tile))
            .padding(OuraLabSpace.TilePadding),
    ) {
        BasicText(
            labelFor(block.id),
            style = type.label.copy(color = colors.ink),
            maxLines = 1,
        )
        BasicText("n ${block.n}", style = type.micro.copy(color = colors.ink2))
        if (block.early) {
            Spacer(Modifier.height(OuraLabSpace.Xs))
            BasicText("Early signal", style = type.caption.copy(color = colors.ochre))
        }
        Spacer(Modifier.height(OuraLabSpace.S))
        val body = if (tall) OuraLabSpace.S5xl * 3 else OuraLabSpace.S5xl * 2
        val frame = if (flexible) {
            Modifier.fillMaxWidth().weight(1f)
        } else {
            Modifier.fillMaxWidth().height(body)
        }
        EmptyFrame(frame)
    }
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
private fun NoteCell(modifier: Modifier) {
    BasicText(
        text = "An association, not a cause.",
        style = LocalOuraType.current.body.copy(color = LocalOuraPalette.current.ink2),
        modifier = modifier.padding(OuraLabSpace.S),
    )
}

@Composable
private fun RakedEmpty() {
    val colors = LocalOuraPalette.current
    Column(Modifier.fillMaxWidth().padding(OuraLabSpace.TilePadding)) {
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
                .width(OuraLabSpace.S2xl)
                .height(OuraLabSpace.S2xl)
                .clip(CircleShape)
                .background(colors.clay),
        )
    }
}

private fun labelFor(id: String): String = when (id) {
    "fatigue" -> "Recovery"
    "weight" -> "Weight"
    "stress_balance" -> "Balance"
    "forest" -> "Associations"
    "lagmap" -> "Lags"
    "bands" -> "Bands"
    else -> id
}
