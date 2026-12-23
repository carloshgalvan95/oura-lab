package lab.oura.app.ui

import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * Footprints read from the mock HTML, in dp.
 *
 * Phone artboard is 360 by 780 (`design/mocks/src/01_phone_brief_light.html` and
 * `03_phone_early_light.html`). Cover, portrait A, and landscape A use the same
 * canvas as their mocks. A slot past the block count is omitted.
 */
data class TraySlot(
    val role: String,
    val x: Int,
    val y: Int,
    val w: Int,
    val h: Int,
)

enum class TrayCanvas {
    PHONE,
    COVER,
    PORTRAIT,
    LANDSCAPE,
}

fun trayCanvas(widthDp: Int): TrayCanvas = when {
    widthDp >= 840 -> TrayCanvas.LANDSCAPE
    widthDp >= 600 -> TrayCanvas.PORTRAIT
    widthDp >= 450 -> TrayCanvas.COVER
    else -> TrayCanvas.PHONE
}

fun Int.trayDp(): Dp = this.dp

fun Float.trayDp(): Dp = this.dp

object BriefGeometry {
    val phoneNormal: List<TraySlot> = listOf(
        TraySlot("hero", 20, 176, 320, 320),
        TraySlot("cell", 20, 512, 152, 152),
    )

    val phoneEarly: List<TraySlot> = listOf(
        TraySlot("band", 20, 192, 320, 124),
        TraySlot("line", 20, 332, 320, 184),
        TraySlot("cell", 20, 532, 152, 152),
    )

    val cover: List<TraySlot> = listOf(
        TraySlot("hero", 20, 172, 434, 209),
        TraySlot("cell", 20, 397, 209, 209),
        TraySlot("cell", 245, 397, 209, 209),
    )

    val portrait: List<TraySlot> = listOf(
        TraySlot("hero", 24, 140, 656, 302),
        TraySlot("cell", 24, 490, 152, 152),
        TraySlot("cell", 192, 490, 152, 152),
        TraySlot("cell", 360, 490, 152, 152),
        TraySlot("cell", 528, 490, 152, 152),
        TraySlot("wide", 24, 658, 320, 152),
        TraySlot("wide", 360, 658, 320, 152),
    )

    val landscape: List<TraySlot> = listOf(
        TraySlot("hero", 24, 172, 418, 201),
        TraySlot("cell", 24, 389, 201, 201),
        TraySlot("cell", 241, 389, 201, 201),
    )

    val landscapeDetail: TraySlot = TraySlot("detail", 490, 48, 419, 616)

    private const val LANDSCAPE_EDGE = 24
    private const val PANE_MIN_WIDTH = 280
    private const val PANE_MIN_HEIGHT = 240

    /**
     * The expanded pane inside the room the tray really has. It keeps the drawn 419 by 616 when the
     * room allows it and gives up width, then height, before it crosses the edge of the window.
     */
    fun landscapePane(availableWidth: Float, availableHeight: Float): TraySlot {
        val drawn = landscapeDetail
        val width = (availableWidth - drawn.x - LANDSCAPE_EDGE).toInt().coerceIn(PANE_MIN_WIDTH, drawn.w)
        val height = (availableHeight - drawn.y - LANDSCAPE_EDGE).toInt().coerceIn(PANE_MIN_HEIGHT, drawn.h)
        return drawn.copy(w = width, h = height)
    }

    val phoneKicker: TraySlot = TraySlot("kicker", 20, 52, 320, 20)
    val phoneTitle: TraySlot = TraySlot("title", 20, 80, 320, 88)
    val coverKicker: TraySlot = TraySlot("kicker", 20, 52, 435, 20)
    val coverTitle: TraySlot = TraySlot("title", 20, 80, 435, 84)
    val portraitKicker: TraySlot = TraySlot("kicker", 24, 52, 656, 20)
    val portraitTitle: TraySlot = TraySlot("title", 24, 80, 656, 52)
    val landscapeKicker: TraySlot = TraySlot("kicker", 24, 48, 418, 20)
    val landscapeTitle: TraySlot = TraySlot("title", 24, 76, 418, 88)
    val phoneNote: TraySlot = TraySlot("note", 190, 516, 148, 120)
    val phoneEarlyNote: TraySlot = TraySlot("note", 190, 536, 148, 120)
    val phoneEarlyChip: TraySlot = TraySlot("chip", 20, 152, 160, 24)
}

/** A 1x1 cell footprint. The scrolled landscape extras are wider than these. */
fun oneByOneTile(role: String, width: Int): Boolean =
    role == "cell" && (width == 152 || width == 201 || width == 209)

fun placedTiles(canvas: TrayCanvas, blockCount: Int, earlyPhone: Boolean): List<TraySlot> {
    val template = when (canvas) {
        TrayCanvas.PHONE -> if (earlyPhone) BriefGeometry.phoneEarly else BriefGeometry.phoneNormal
        TrayCanvas.COVER -> BriefGeometry.cover
        TrayCanvas.PORTRAIT -> BriefGeometry.portrait
        TrayCanvas.LANDSCAPE -> BriefGeometry.landscape
    }
    val filled = template.take(blockCount)
    return if (canvas == TrayCanvas.LANDSCAPE && blockCount > 0) {
        filled + BriefGeometry.landscapeDetail
    } else {
        filled
    }
}
