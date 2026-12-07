package lab.oura.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.trayDp
import lab.oura.design.OuraLabSizeClass
import java.io.File
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class DetailScreenshotTest {
    @get:Rule
    val compose = createComposeRule()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun details() {
        var request by mutableStateOf<DetailShot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            val size = OuraLabSizeClass.fromWidth(shot.size.widthDp.toFloat())
            OuraTheme(dark = shot.dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(
                    Modifier
                        .testTag("detail-shot")
                        .width(shot.size.width.trayDp())
                        .height(shot.size.height.trayDp()),
                ) {
                    DetailScreen(
                        block = shot.block,
                        verdict = shot.verdict,
                        widthDp = shot.size.widthDp,
                        stale = shot.stale,
                        onBack = {},
                        backLabel = shot.back,
                        previewReadout = shot.preview,
                        backPreview = shot.backPreview,
                        initialRange = shot.range,
                        generatedAt = shot.generatedAt,
                        now = shot.now,
                    )
                }
            }
        }
        val normal = load("normal_day.json")
        val hero = normal.blocks.first { it.id == "fatigue" }
        val line = hero.copy(id = "series")
        val columns = normal.blocks.first { it.type == "columns" }
        val sizes = listOf(
            DetailSize("phone", 393, 852, 393),
            DetailSize("cover", 475, 751, 475),
            DetailSize("portrait", 704, 933, 704),
            DetailSize("landscape", 419, 616, 933),
        )
        listOf("hero" to hero, "line" to line, "columns" to columns).forEach { (kind, block) ->
            sizes.forEach { size ->
                listOf(false, true).forEach { dark ->
                    val theme = if (dark) "dark" else "light"
                    request = DetailShot(block, normal.verdict.line, size, dark, false, "Today", true)
                    compose.waitForIdle()
                    capture("detail_${kind}_${size.name}_${theme}")
                }
            }
        }
        val early = load("early_signal.json").blocks.first { it.id == "fatigue" }
        val low = load("chart_short.json").blocks.first { it.id == "fatigue" }
        val empty = load("empty_block.json").blocks.first()
        val gaps = load("detail_gaps.json")
        val phone = sizes.first()
        listOf(
            "early" to early,
            "low" to low,
            "empty" to empty,
            "gaps" to gaps.blocks.first { it.id == "fatigue" },
            "columns_gaps" to gaps.blocks.first { it.type == "columns" },
        ).forEach { (name, block) ->
            listOf(false, true).forEach { dark ->
                val theme = if (dark) "dark" else "light"
                val verdict = if (name == "empty") "No points to draw." else "Synthetic index moved with the band."
                request = DetailShot(block, verdict, phone, dark, false, "Today")
                compose.waitForIdle()
                capture("detail_${name}_phone_${theme}")
            }
        }
        val at = (line.index.size - 8).coerceAtLeast(0)
        val missing = line.copy(index = line.index.mapIndexed { index, value -> if (index == at) null else value })
        listOf(false, true).forEach { dark ->
            val theme = if (dark) "dark" else "light"
            request = DetailShot(missing, normal.verdict.line, phone, dark, false, "Today", true)
            compose.waitForIdle()
            capture("detail_noreading_phone_$theme")
            request = DetailShot(line, normal.verdict.line, phone, dark, false, "Today", true, 1f)
            compose.waitForIdle()
            capture("detail_back_phone_$theme")
        }
    }

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun scatter() {
        var request by mutableStateOf<DetailShot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            val size = OuraLabSizeClass.fromWidth(shot.size.widthDp.toFloat())
            OuraTheme(dark = shot.dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(
                    Modifier.testTag("detail-shot").width(shot.size.width.trayDp()).height(shot.size.height.trayDp()),
                ) {
                    DetailScreen(
                        block = shot.block,
                        verdict = shot.verdict,
                        widthDp = shot.size.widthDp,
                        stale = false,
                        onBack = {},
                        backLabel = "Today",
                        previewReadout = shot.preview,
                        backPreview = shot.backPreview,
                        initialRange = shot.range,
                        generatedAt = shot.generatedAt,
                        now = shot.now,
                    )
                }
            }
        }
        val normal = load("normal_day.json")
        val weight = normal.blocks.first { it.id == "weight" }
        val sizes = listOf(
            DetailSize("phone", 393, 852, 393),
            DetailSize("cover", 475, 751, 475),
            DetailSize("portrait", 704, 933, 704),
            DetailSize("landscape", 419, 616, 933),
        )
        sizes.forEach { size ->
            listOf(false, true).forEach { dark ->
                request = DetailShot(weight, normal.verdict.line, size, dark, false, "Today", true)
                compose.waitForIdle()
                capture("detail_scatter_${size.name}_${if (dark) "dark" else "light"}")
            }
        }
        val phone = sizes.first()
        val early = load("early_signal.json").blocks.first { it.id == "weight" }
        val low = load("chart_short.json").blocks.first { it.id == "weight" }
        val empty = weight.copy(n = 0, kg = emptyList(), days = emptyList())
        listOf("early" to early, "low" to low, "empty" to empty, "gaps" to weight).forEach { (name, block) ->
            request = DetailShot(block, normal.verdict.line, phone, false, false, "Today")
            compose.waitForIdle()
            capture("detail_scatter_${name}_phone_light")
        }
    }

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun stacked() = shoot("bands", "stacked")

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun forest() = shoot("forest", "forest")

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun lagMap() = shoot("lagmap", "lagmap")

    private fun shoot(id: String, name: String) {
        var request by mutableStateOf<DetailShot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            val size = OuraLabSizeClass.fromWidth(shot.size.widthDp.toFloat())
            OuraTheme(dark = shot.dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(
                    Modifier.testTag("detail-shot").width(shot.size.width.trayDp()).height(shot.size.height.trayDp()),
                ) {
                    DetailScreen(
                        block = shot.block,
                        verdict = shot.verdict,
                        widthDp = shot.size.widthDp,
                        stale = false,
                        onBack = {},
                        backLabel = "Today",
                        previewReadout = shot.preview,
                        backPreview = shot.backPreview,
                        initialRange = shot.range,
                        generatedAt = shot.generatedAt,
                        now = shot.now,
                    )
                }
            }
        }
        val normal = load("normal_day.json")
        val block = normal.blocks.first { it.id == id }
        val sizes = listOf(
            DetailSize("phone", 393, 852, 393),
            DetailSize("cover", 475, 751, 475),
            DetailSize("portrait", 704, 933, 704),
            DetailSize("landscape", 419, 616, 933),
        )
        sizes.forEach { size ->
            listOf(false, true).forEach { dark ->
                request = DetailShot(block, normal.verdict.line, size, dark, false, "Today", true)
                compose.waitForIdle()
                capture("detail_${name}_${size.name}_${if (dark) "dark" else "light"}")
            }
        }
        val phone = sizes.first()
        val early = load("early_signal.json").blocks.first { it.id == id }
        val low = load("chart_short.json").blocks.first { it.id == id }
        val empty = block.copy(n = 0, series = emptyList(), tests = emptyList(), cells = emptyList(), kg = emptyList())
        listOf("early" to early, "low" to low, "empty" to empty).forEach { (state, item) ->
            request = DetailShot(item, normal.verdict.line, phone, false, false, "Today")
            compose.waitForIdle()
            capture("detail_${name}_${state}_phone_light")
        }
    }

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun derived() {
        var request by mutableStateOf<DetailShot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            val size = OuraLabSizeClass.fromWidth(shot.size.widthDp.toFloat())
            OuraTheme(dark = shot.dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(
                    Modifier.testTag("detail-shot").width(shot.size.width.trayDp()).height(shot.size.height.trayDp()),
                ) {
                    DetailScreen(
                        block = shot.block,
                        verdict = shot.verdict,
                        widthDp = shot.size.widthDp,
                        stale = false,
                        onBack = {},
                        backLabel = "Today",
                        previewReadout = false,
                        initialRange = shot.range,
                        generatedAt = shot.generatedAt,
                        now = shot.now,
                    )
                }
            }
        }
        val sizes = listOf(
            DetailSize("phone", 393, 852, 393),
            DetailSize("cover", 475, 751, 475),
            DetailSize("portrait", 704, 933, 704),
            DetailSize("landscape", 419, 616, 933),
        )
        val fixtures = listOf(
            Triple("detail_derived", "detail_derived.json", "1 mo"),
            Triple("detail_early", "detail_derived_early.json", "1 mo"),
            Triple("detail_long", "detail_long_90.json", "3 mo"),
            Triple("detail_sparse", "detail_sparse.json", "1 mo"),
        )
        fixtures.forEach { (prefix, file, range) ->
            val snapshot = load(file)
            val blocks = listOf(
                "hero" to snapshot.blocks.first { it.id == "fatigue" },
                "line" to snapshot.blocks.first { it.id == "series" },
                "columns" to snapshot.blocks.first { it.id == "stress_balance" },
                "scatter" to snapshot.blocks.first { it.id == "weight" },
            )
            blocks.forEach { (kind, block) ->
                sizes.forEach { size ->
                    listOf(false, true).forEach { dark ->
                        val theme = if (dark) "dark" else "light"
                        request = DetailShot(block, snapshot.verdict.line, size, dark, false, "Today", range = range)
                        compose.waitForIdle()
                        capture("${prefix}_${kind}_${size.name}_$theme")
                    }
                }
            }
        }
    }

    @Test
    @Config(qualifiers = "w1000dp-h1200dp-mdpi")
    fun labels() {
        var request by mutableStateOf<DetailShot?>(null)
        compose.setContent {
            val shot = request ?: return@setContent
            val size = OuraLabSizeClass.fromWidth(shot.size.widthDp.toFloat())
            OuraTheme(dark = shot.dark, typeBase = size.typeBase, reducedMotion = true) {
                Box(
                    Modifier.testTag("detail-shot").width(shot.size.width.trayDp()).height(shot.size.height.trayDp()),
                ) {
                    DetailScreen(
                        block = shot.block,
                        verdict = shot.verdict,
                        widthDp = shot.size.widthDp,
                        stale = shot.stale,
                        onBack = {},
                        backLabel = "Today",
                        initialRange = shot.range,
                        generatedAt = shot.generatedAt,
                        now = shot.now,
                    )
                }
            }
        }
        val sizes = listOf(
            DetailSize("phone", 393, 852, 393),
            DetailSize("cover", 475, 751, 475),
            DetailSize("portrait", 704, 933, 704),
            DetailSize("landscape", 419, 616, 933),
        )
        val clock = java.time.Instant.parse("2024-06-28T14:00:00Z")
        listOf(
            Triple("detail_derived", "detail_derived.json", "1 mo"),
            Triple("detail_early", "detail_derived_early.json", "1 mo"),
            Triple("detail_long", "detail_long_90.json", "3 mo"),
            Triple("detail_sparse", "detail_sparse.json", "1 mo"),
        ).forEach { (prefix, file, range) ->
            val snapshot = load(file)
            listOf("forest" to "forest", "lag" to "lagmap", "stacked" to "bands").forEach { (kind, id) ->
                val block = snapshot.blocks.first { it.id == id }
                sizes.forEach { size ->
                    listOf(false, true).forEach { dark ->
                        val theme = if (dark) "dark" else "light"
                        request = DetailShot(
                            block,
                            snapshot.verdict.line,
                            size,
                            dark,
                            false,
                            "Today",
                            range = range,
                            generatedAt = snapshot.generatedAt,
                            now = clock,
                        )
                        compose.waitForIdle()
                        capture("${prefix}_${kind}_${size.name}_$theme")
                    }
                }
            }
        }
        val staleSource = load("detail_derived.json")
        val phone = sizes.first()
        listOf(false, true).forEach { dark ->
            val theme = if (dark) "dark" else "light"
            request = DetailShot(
                staleSource.blocks.first { it.id == "fatigue" },
                staleSource.verdict.line,
                phone,
                dark,
                true,
                "Today",
                generatedAt = staleSource.generatedAt,
                now = clock,
            )
            compose.waitForIdle()
            capture("detail_stale_phone_$theme")
        }
    }

    private fun capture(name: String) {
        compose.onNodeWithTag("detail-shot").captureRoboImage(
            "src/test/snapshots/$name.png",
            options,
        )
    }

    private fun load(name: String): lab.oura.app.snapshot.Snapshot =
        parseSnapshot(File("../../tests/fixtures/api/$name").readText())
}

private data class DetailSize(val name: String, val width: Int, val height: Int, val widthDp: Int)

private data class DetailShot(
    val block: ChartBlock,
    val verdict: String,
    val size: DetailSize,
    val dark: Boolean,
    val stale: Boolean,
    val back: String,
    val preview: Boolean = false,
    val backPreview: Float = 0f,
    val range: String = "1 mo",
    val generatedAt: String? = null,
    val now: java.time.Instant = java.time.Instant.parse("2024-06-28T14:00:00Z"),
)
