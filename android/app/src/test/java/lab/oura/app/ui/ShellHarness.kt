package lab.oura.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.Dp
import java.io.File
import java.time.Instant
import java.time.ZoneOffset
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.story.StoryBuilder
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.freshnessOf
import lab.oura.design.OuraLabSizeClass

/** The synthetic fixture feed and a themed shell, shared by the tests that drive the app frame. */
internal object ShellHarness {
    private val generated = Instant.parse("2024-06-28T06:30:00Z")

    fun feed(file: String = "normal_day.json"): Pair<lab.oura.app.snapshot.Snapshot, StoryFeed> {
        val snapshot = parseSnapshot(File("../../tests/fixtures/api/$file").readText())
        return snapshot to StoryBuilder.from(snapshot).copy(generatedAt = generated)
    }

    @Composable
    fun Shell(
        width: Dp,
        posture: Posture = Posture.Unfolded,
        startAt: Destination = Destination.Today,
        startDetail: DetailKind? = null,
        file: String = "normal_day.json",
        startFilter: HighlightFilter = HighlightFilter.All,
        startVital: VitalMetric = VitalMetric.Hrv,
        edit: (StoryFeed) -> StoryFeed = { it },
    ) {
        val (snapshot, built) = feed(file)
        val feed = edit(built)
        OuraTheme(dark = false, sizeClass = OuraLabSizeClass.fromWidth(width.value), reducedMotion = true) {
            AppShell(
                feed = feed,
                freshness = freshnessOf(snapshot, feed, generated.plusSeconds(7200)),
                zone = ZoneOffset.UTC,
                theme = ThemePreference.System,
                onTheme = {},
                live = null,
                refreshing = false,
                onRefresh = {},
                windowWidth = width,
                posture = posture,
                startAt = startAt,
                startDetail = startDetail,
                startFilter = startFilter,
                startVital = startVital,
            )
        }
    }
}
