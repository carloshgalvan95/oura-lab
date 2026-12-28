package lab.oura.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import java.io.File
import lab.oura.app.live.LiveState
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.AccountSheet
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.OuraOverlayTheme
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.PaneSelection
import lab.oura.app.ui.paneBackLabel
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSizeClass
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Goldens for the Android polish pass: long real-world labels, the unusual associations payload,
 * the expanded pane on a Pixel Fold sized window, the verdict headline, and the account sheet.
 * Every value comes from the synthetic fixtures.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PolishScreenshotTest {
    @get:Rule
    val compose = createComposeRule()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    private val actions = LiveActions({}, {}, {}, {}, {}, {}, {})

    private var frame by mutableStateOf<(@Composable () -> Unit)?>(null)
    private var shots by mutableIntStateOf(0)
    private var hosted = false

    /** The rule accepts one setContent per test, so each shot swaps the frame it hosts. */
    private fun show(content: @Composable () -> Unit) {
        if (!hosted) {
            hosted = true
            compose.setContent { key(shots) { frame?.invoke() } }
        }
        shots += 1
        frame = content
        compose.waitForIdle()
    }

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun associationsTileInPortrait() {
        val long = load("associations_long.json")
        tray(long, 704, "polish_assoc_tile_cell_long_light")
        val reordered = long.copy(blocks = long.blocks.sortedBy { if (it.id == "forest") 1 else 0 })
        tray(reordered, 704, "polish_assoc_tile_wide_long_light")
    }

    @Test
    @Config(qualifiers = "w1000dp-h1500dp-mdpi")
    fun associationsDetail() {
        val long = load("associations_long.json")
        val unusual = load("associations_unusual.json")
        val sizes = listOf(
            Triple("phone", 393, 1300),
            Triple("cover", 475, 1300),
            Triple("portrait", 704, 1200),
        )
        sizes.forEach { (name, width, height) ->
            detail(long, "forest", width, height, "polish_assoc_detail_${name}_long_light")
        }
        detail(unusual, "forest", 393, 900, "polish_assoc_detail_phone_unusual_light")
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun verdictOnPhone() = tray(load("associations_long.json"), 393, "polish_verdict_phone_long_light")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun verdictOnCover() = tray(load("associations_long.json"), 475, "polish_verdict_cover_long_light")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun verdictOnPortrait() = tray(load("associations_long.json"), 704, "polish_verdict_portrait_long_light")

    @Test
    @Config(qualifiers = "w841dp-h701dp-mdpi")
    fun unfoldedPane() {
        val normal = load("normal_day.json")
        val hero = normal.blocks.first().id
        tray(normal, 841, "polish_unfolded_hero_light")

        val balance = PaneSelection(hero).apply { select("stress_balance") }
        tray(normal, 841, "polish_unfolded_balance_light", balance)

        val bands = PaneSelection(hero).apply {
            select("stress_balance")
            select("bands")
        }
        tray(normal, 841, "polish_unfolded_bands_after_balance_light", bands)

        val long = load("associations_long.json")
        tray(long, 841, "polish_unfolded_assoc_long_light", PaneSelection(hero).apply { select("forest") })

        val unusual = load("associations_unusual.json")
        tray(unusual, 841, "polish_unfolded_assoc_unusual_light", PaneSelection(hero).apply { select("forest") })
    }

    @Test
    @Config(qualifiers = "w915dp-h412dp-mdpi")
    fun phoneLandscapePane() {
        val normal = load("normal_day.json")
        val selection = PaneSelection(normal.blocks.first().id).apply { select("stress_balance") }
        tray(normal, 915, "polish_landscape_phone_balance_light", selection)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun accountOnPhone() {
        val normal = load("normal_day.json")
        account(normal, LiveState.Ready(normal), 393, "polish_account_phone_light")
        val notice = LiveState.Ready(
            snapshot = normal,
            needsReauth = true,
            offline = true,
            notice = "Could not reach the service just now. The last saved brief is shown, and a new " +
                "sync will run when the connection returns.",
        )
        account(normal, notice, 393, "polish_account_notice_phone_light")
        compose.onNodeWithTag("delete-data").performClick()
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/polish_account_confirm_phone_light.png", options)
    }

    @Test
    @Config(qualifiers = "w915dp-h412dp-mdpi")
    fun accountOnPhoneLandscape() {
        val normal = load("normal_day.json")
        account(normal, LiveState.Ready(normal, needsReauth = true), 915, "polish_account_landscape_phone_light")
    }

    @Test
    @Config(qualifiers = "w841dp-h701dp-mdpi")
    fun accountUnfolded() {
        val normal = load("normal_day.json")
        account(normal, LiveState.Ready(normal), 841, "polish_account_unfolded_light")
    }

    @Test
    @Config(qualifiers = "w841dp-h701dp-mdpi")
    fun unfoldedPaneDark() {
        val normal = load("normal_day.json")
        val hero = normal.blocks.first().id
        tray(normal, 841, "polish_unfolded_hero_dark", dark = true)
        val balance = PaneSelection(hero).apply { select("stress_balance") }
        tray(normal, 841, "polish_unfolded_balance_dark", balance, dark = true)
        val long = load("associations_long.json")
        tray(long, 841, "polish_unfolded_assoc_long_dark", PaneSelection(hero).apply { select("forest") }, dark = true)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun accountOnPhoneDark() {
        val normal = load("normal_day.json")
        account(normal, LiveState.Ready(normal), 393, "polish_account_phone_dark", dark = true)
        val notice = LiveState.Ready(
            snapshot = normal,
            needsReauth = true,
            offline = true,
            notice = "Could not reach the service just now. The last saved brief is shown, and a new " +
                "sync will run when the connection returns.",
        )
        account(normal, notice, 393, "polish_account_notice_phone_dark", dark = true)
        compose.onNodeWithTag("delete-data").performClick()
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/polish_account_confirm_phone_dark.png", options)
    }

    @Test
    @Config(qualifiers = "w841dp-h701dp-mdpi")
    fun accountUnfoldedDark() {
        val normal = load("normal_day.json")
        account(normal, LiveState.Ready(normal), 841, "polish_account_unfolded_dark", dark = true)
    }

    @Test
    @Config(qualifiers = "w1000dp-h1500dp-mdpi")
    fun associationsDetailDark() {
        detail(load("associations_long.json"), "forest", 393, 1300, "polish_assoc_detail_phone_long_dark", dark = true)
        detail(load("associations_unusual.json"), "forest", 393, 900, "polish_assoc_detail_phone_unusual_dark", dark = true)
    }

    private fun tray(
        snapshot: Snapshot,
        width: Int,
        name: String,
        selection: PaneSelection? = null,
        dark: Boolean = false,
    ) {
        show {
            if (selection == null) {
                BriefScreenThemed(snapshot = snapshot, widthDp = width, dark = dark, reducedMotion = true)
            } else {
                BriefScreenThemed(
                    snapshot = snapshot,
                    widthDp = width,
                    dark = dark,
                    reducedMotion = true,
                    selection = selection,
                )
            }
        }
        compose.onRoot().captureRoboImage("src/test/snapshots/$name.png", options)
    }

    private fun detail(
        snapshot: Snapshot,
        id: String,
        width: Int,
        height: Int,
        name: String,
        dark: Boolean = false,
    ) {
        val block = snapshot.blocks.first { it.id == id }
        val size = OuraLabSizeClass.fromWidth(width.toFloat())
        show {
            OuraTheme(dark = dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(Modifier.testTag("detail-shot").width(width.trayDp()).height(height.trayDp())) {
                    DetailScreen(
                        block = block,
                        verdict = snapshot.verdict.line,
                        widthDp = width,
                        stale = false,
                        onBack = {},
                        backLabel = paneBackLabel("fatigue", "fatigue"),
                    )
                }
            }
        }
        compose.onNodeWithTag("detail-shot").captureRoboImage("src/test/snapshots/$name.png", options)
    }

    private fun account(
        snapshot: Snapshot,
        state: LiveState.Ready,
        width: Int,
        name: String,
        dark: Boolean = false,
    ) {
        val size = OuraLabSizeClass.fromWidth(width.toFloat())
        show {
            Box(Modifier.fillMaxSize()) {
                BriefScreenThemed(snapshot = snapshot, widthDp = width, dark = dark, reducedMotion = true)
                OuraOverlayTheme(dark = dark, typeBase = size.typeBase, reducedMotion = true) {
                    Box(Modifier.fillMaxSize()) {
                        AccountSheet(state = state, busy = false, actions = actions, onClose = {})
                    }
                }
            }
        }
        compose.onRoot().captureRoboImage("src/test/snapshots/$name.png", options)
    }

    private fun load(name: String): Snapshot =
        parseSnapshot(File("../../tests/fixtures/api/$name").readText())
}
