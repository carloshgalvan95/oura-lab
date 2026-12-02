package lab.oura.app

import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.SnapshotMeta
import lab.oura.app.snapshot.SnapshotVerdict
import lab.oura.app.ui.BriefGeometry
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.placedTiles
import lab.oura.app.ui.trayCanvas
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class TrayBoundsTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun tableMatchesTheMockHtml() {
        assertSlot(BriefGeometry.phoneNormal[0], "hero", 20, 176, 320, 320)
        assertSlot(BriefGeometry.phoneNormal[1], "cell", 20, 512, 152, 152)
        assertSlot(BriefGeometry.phoneEarly[0], "band", 20, 192, 320, 124)
        assertSlot(BriefGeometry.phoneEarly[1], "line", 20, 332, 320, 184)
        assertSlot(BriefGeometry.phoneEarly[2], "cell", 20, 532, 152, 152)
        assertSlot(BriefGeometry.cover[0], "hero", 20, 172, 434, 209)
        assertSlot(BriefGeometry.cover[1], "cell", 20, 397, 209, 209)
        assertSlot(BriefGeometry.cover[2], "cell", 245, 397, 209, 209)
        assertSlot(BriefGeometry.portrait[0], "hero", 24, 140, 656, 302)
        assertSlot(BriefGeometry.portrait[4], "cell", 528, 490, 152, 152)
        assertSlot(BriefGeometry.portrait[5], "wide", 24, 658, 320, 152)
        assertSlot(BriefGeometry.portrait[6], "wide", 360, 658, 320, 152)
        assertSlot(BriefGeometry.landscape[0], "hero", 24, 172, 418, 201)
        assertSlot(BriefGeometry.landscape[1], "cell", 24, 389, 201, 201)
        assertSlot(BriefGeometry.landscape[2], "cell", 241, 389, 201, 201)
        assertSlot(BriefGeometry.landscapeDetail, "detail", 490, 48, 419, 616)
        val gap = BriefGeometry.portrait[1].y - (BriefGeometry.portrait[0].y + BriefGeometry.portrait[0].h)
        assertEquals(48, gap)
        val hinge = BriefGeometry.landscapeDetail.x - (BriefGeometry.landscape[0].x + BriefGeometry.landscape[0].w)
        assertEquals(48, hinge)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneUsesTheArtboardTiles() = expect(393, 6, early = false, shown = 2)

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverUsesTheMockTiles() = expect(475, 6, early = false, shown = 3)

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitUsesCompositionA() = expect(704, 6, early = false, shown = 6)

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeUsesCompositionA() = expect(933, 6, early = false, shown = 4)

    private fun expect(width: Int, blocks: Int, early: Boolean, shown: Int) {
        val snapshot = sample(blocks, early)
        val expected = placedTiles(trayCanvas(width), blocks, early && width < 450)
        assertEquals(shown, expected.size)
        compose.setContent {
            BriefScreenThemed(snapshot, width, dark = false, reducedMotion = true)
        }
        expected.forEachIndexed { index, slot ->
            val bounds = compose.onNodeWithTag("tile-$index").getUnclippedBoundsInRoot()
            assertEquals(slot.x.toFloat(), bounds.left.value, 0.5f)
            assertEquals(slot.y.toFloat(), bounds.top.value, 0.5f)
            assertEquals(slot.w.toFloat(), bounds.right.value - bounds.left.value, 0.5f)
            assertEquals(slot.h.toFloat(), bounds.bottom.value - bounds.top.value, 0.5f)
        }
    }

    private fun sample(count: Int, early: Boolean): Snapshot {
        val ids = listOf("fatigue", "weight", "stress_balance", "forest", "lagmap", "bands")
        return Snapshot(
            schemaVersion = "1",
            meta = SnapshotMeta(slot = "weekday_morning", quiet = false),
            verdict = SnapshotVerdict(mode = "hold", line = "Synthetic index moved with the band."),
            blocks = ids.take(count).map { id ->
                ChartBlock(type = "line", id = id, n = 28, early = early, days = listOf("2024-06-28"))
            },
        )
    }

    private fun assertSlot(slot: lab.oura.app.ui.TraySlot, role: String, x: Int, y: Int, w: Int, h: Int) {
        assertEquals(role, slot.role)
        assertEquals(x, slot.x)
        assertEquals(y, slot.y)
        assertEquals(w, slot.w)
        assertEquals(h, slot.h)
    }
}
