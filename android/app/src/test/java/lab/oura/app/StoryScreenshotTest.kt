package lab.oura.app

import androidx.compose.runtime.Composable
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Dp
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import lab.oura.app.live.LiveState
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.story.Freshness
import lab.oura.app.story.StoryBuilder
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.VitalMetric
import lab.oura.app.story.freshnessOf
import lab.oura.app.ui.AppShell
import lab.oura.app.ui.Destination
import lab.oura.app.ui.DetailKind
import lab.oura.app.ui.HighlightFilter
import lab.oura.app.ui.LiveAccount
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.LiveStatusScreen
import lab.oura.app.ui.OuraTheme
import lab.oura.app.ui.Posture
import lab.oura.app.ui.ThemePreference
import lab.oura.design.OuraLabSizeClass
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Goldens for the Story feed. Time, zone and motion are fixed, so two runs of one commit draw the
 * same pixels. Data comes from the synthetic fixtures in tests/fixtures/api.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class StoryScreenshotTest {
    @get:Rule
    val compose = createComposeRule()

    private val options = RoborazziOptions(
        compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
    )
    private val actions = LiveActions({}, {}, {}, {}, {}, {}, {})
    private val generated = Instant.parse("2024-06-28T06:30:00Z")

    private fun snapshot(name: String): Snapshot = parseSnapshot(File("../../tests/fixtures/api/$name").readText())

    private fun feedOf(name: String): Pair<Snapshot, StoryFeed> {
        val snapshot = snapshot(name)
        return snapshot to StoryBuilder.from(snapshot).copy(generatedAt = generated)
    }

    private fun freshness(snapshot: Snapshot, feed: StoryFeed, hours: Long = 2): Freshness =
        freshnessOf(snapshot, feed, generated.plusSeconds(hours * 3600))

    private fun themed(dark: Boolean, width: Dp, content: @Composable () -> Unit) {
        compose.setContent {
            OuraTheme(dark = dark, sizeClass = OuraLabSizeClass.fromWidth(width.value), reducedMotion = true, content = content)
        }
        compose.waitForIdle()
    }

    private fun shell(
        name: String,
        dark: Boolean,
        width: Dp,
        file: String = "normal_day.json",
        at: Destination = Destination.Today,
        detail: DetailKind? = null,
        day: LocalDate? = null,
        filter: HighlightFilter = HighlightFilter.All,
        hours: Long = 2,
        posture: Posture = Posture.Unfolded,
        live: Boolean = false,
        vital: VitalMetric = VitalMetric.Hrv,
        capture: Boolean = true,
        edit: (StoryFeed) -> StoryFeed = { it },
    ) {
        val (snapshot, built) = feedOf(file)
        val feed = edit(built)
        themed(dark, width) {
            AppShell(
                feed = feed,
                freshness = freshness(snapshot, feed, hours),
                zone = ZoneOffset.UTC,
                theme = ThemePreference.System,
                onTheme = {},
                live = if (live) LiveAccount(LiveState.Ready(snapshot), false, actions) else null,
                refreshing = false,
                onRefresh = {},
                windowWidth = width,
                posture = posture,
                startAt = at,
                startDetail = detail,
                startDay = day,
                startFilter = filter,
                startVital = vital,
            )
        }
        if (capture) compose.onRoot().captureRoboImage("src/test/snapshots/$name.png", options)
    }

    private fun status(name: String, dark: Boolean, state: LiveState, width: Dp = Dp(393f)) {
        themed(dark, width) { LiveStatusScreen(state, busy = false, actions = actions) }
        compose.onRoot().captureRoboImage("src/test/snapshots/$name.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun homePhoneLight() = shell("d3_home_phone_light", dark = false, width = Dp(393f))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun homePhoneDark() = shell("d3_home_phone_dark", dark = true, width = Dp(393f))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun stalePhoneLight() = shell("d3_stale_phone_light", dark = false, width = Dp(393f), hours = 40)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsPhoneLight() = shell("d3_highlights_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun nightsPhoneLight() = shell("d3_nights_phone_light", dark = false, width = Dp(393f), at = Destination.Nights)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun accountPhoneLight() = shell("d3_account_phone_light", dark = false, width = Dp(393f), at = Destination.Account, live = true)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun consentPhoneLight() = status("d3_consent_phone_light", false, LiveState.ConsentNeeded())

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun loadingPhoneLight() = status("d3_loading_phone_light", false, LiveState.Loading)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun emptyPhoneLight() = status("d3_empty_phone_light", false, LiveState.NeedsOura(needsReauth = false))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun errorPhoneLight() = status("d3_error_phone_light", false, LiveState.Failure("Could not load your brief. Check the connection and refresh."))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun calibratingPhoneLight() = shell("d3_calibrating_phone_light", dark = false, width = Dp(393f)) { feed ->
        clipToCalibrating(feed)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailRecoveryPhoneLight() = shell("d3_detail_recovery_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Recovery)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailAssociationsPhoneLight() =
        shell("d3_detail_associations_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Associations)

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun fold8CoverLight() = shell("d3_fold8_cover_light", dark = false, width = Dp(475f))

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8UnfoldedLight() = shell(
        "d3_fold8_unfolded_light", dark = false, width = Dp(933f), posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8UnfoldedDark() = shell(
        "d3_fold8_unfolded_dark", dark = true, width = Dp(933f), posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8TabletopLight() = shell(
        "d3_fold8_tabletop_light", dark = false, width = Dp(933f), posture = Posture.Tabletop(Dp(350f), Dp(354f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailScrubPhoneLight() {
        shell("d3_detail_scrub_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Recovery, capture = false)
        compose.onRoot().performTouchInput { down(Offset(220f, 330f)); up() }
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/d3_detail_scrub_phone_light.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun homePullingPhoneLight() {
        shell("d3_home_pulling_phone_light", dark = false, width = Dp(393f), capture = false)
        compose.onRoot().performTouchInput {
            down(Offset(centerX, 300f))
            moveBy(Offset(0f, 60f))
            moveBy(Offset(0f, 120f))
            moveBy(Offset(0f, 400f))
        }
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/d3_home_pulling_phone_light.png", options)
    }

    @Test
    @Config(qualifiers = "w412dp-h915dp-mdpi")
    fun homeTallPhoneLight() = shell("d3_home_tall_phone_light", dark = false, width = Dp(412f))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun homePickedDayPhoneLight() =
        shell("d3_home_picked_day_phone_light", dark = false, width = Dp(393f), day = LocalDate.of(2024, 6, 24))

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun nightsPickedPhoneDark() =
        shell("d3_nights_picked_phone_dark", dark = true, width = Dp(393f), at = Destination.Nights)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailWeightPhoneLight() = shell("d3_detail_weight_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Weight)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailBalancePhoneLight() = shell("d3_detail_balance_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Balance)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailRecoveryPhoneDark() = shell("d3_detail_recovery_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.Recovery)

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8NightsUnfoldedLight() = shell(
        "d3_fold8_nights_unfolded_light", dark = false, width = Dp(933f), at = Destination.Nights,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8AccountUnfoldedLight() = shell(
        "d3_fold8_account_unfolded_light", dark = false, width = Dp(933f), at = Destination.Account, live = true,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailSleepPhoneLight() = shell("d3_detail_sleep_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Sleep)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailSleepPhoneDark() = shell("d3_detail_sleep_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.Sleep)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailSleepScrubPhoneLight() {
        shell("d3_detail_sleep_scrub_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Sleep, capture = false)
        compose.onNodeWithTag("hypnogram").performTouchInput { down(Offset(width * 0.45f, height * 0.5f)); up() }
        compose.waitForIdle()
        compose.onRoot().captureRoboImage("src/test/snapshots/d3_detail_sleep_scrub_phone_light.png", options)
    }

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsSleepFilterPhoneLight() = shell(
        "d3_highlights_sleep_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights,
        filter = HighlightFilter.Sleep,
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8SleepDetailUnfoldedLight() = shell(
        "d3_fold8_sleep_detail_unfolded_light", dark = false, width = Dp(933f), detail = DetailKind.Sleep,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailNightVitalsPhoneLight() = shell(
        "d3_detail_night_vitals_phone_light", dark = false, width = Dp(393f), detail = DetailKind.NightVitals, vital = VitalMetric.Hrv,
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailNightVitalsPhoneDark() = shell(
        "d3_detail_night_vitals_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.NightVitals, vital = VitalMetric.NightHr,
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailNightVitalsTemperaturePhoneLight() = shell(
        "d3_detail_night_vitals_temperature_phone_light", dark = false, width = Dp(393f), detail = DetailKind.NightVitals,
        vital = VitalMetric.Temperature,
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsHeartFilterPhoneLight() = shell(
        "d3_highlights_heart_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights,
        filter = HighlightFilter.Heart,
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun nightsVitalsChipsPhoneLight() = shell(
        "d3_nights_vitals_chips_phone_light", dark = false, width = Dp(393f), at = Destination.Nights, file = "detail_sparse.json",
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8NightVitalsUnfoldedLight() = shell(
        "d3_fold8_night_vitals_unfolded_light", dark = false, width = Dp(933f), detail = DetailKind.NightVitals,
        vital = VitalMetric.NightHr, posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailActivityPhoneLight() = shell("d3_detail_activity_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Activity)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailActivityPhoneDark() = shell("d3_detail_activity_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.Activity)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailStressPhoneLight() = shell("d3_detail_stress_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Stress)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailStressPhoneDark() = shell("d3_detail_stress_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.Stress)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsActivityFilterPhoneLight() = shell(
        "d3_highlights_activity_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights,
        filter = HighlightFilter.Activity,
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsStressFilterPhoneLight() = shell(
        "d3_highlights_stress_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights,
        filter = HighlightFilter.Stress,
    )

    @Test
    @Config(qualifiers = "w393dp-h1700dp-mdpi")
    fun homeLongPhoneLight() = shell("d3_home_long_phone_light", dark = false, width = Dp(393f))

    @Test
    @Config(qualifiers = "w393dp-h1700dp-mdpi")
    fun homeLongPhoneDark() = shell("d3_home_long_phone_dark", dark = true, width = Dp(393f))

    @Test
    @Config(qualifiers = "w393dp-h1700dp-mdpi")
    fun homeActivityOnlyLongPhoneLight() = shell(
        "d3_home_activity_only_long_phone_light", dark = false, width = Dp(393f), file = "detail_sparse.json",
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8ActivityUnfoldedLight() = shell(
        "d3_fold8_activity_unfolded_light", dark = false, width = Dp(933f), detail = DetailKind.Activity,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8StressUnfoldedLight() = shell(
        "d3_fold8_stress_unfolded_light", dark = false, width = Dp(933f), detail = DetailKind.Stress,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailHeartPhoneLight() = shell("d3_detail_heart_phone_light", dark = false, width = Dp(393f), detail = DetailKind.HeartRate)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailHeartPhoneDark() = shell("d3_detail_heart_phone_dark", dark = true, width = Dp(393f), detail = DetailKind.HeartRate)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun detailWorkoutsPhoneLight() = shell("d3_detail_workouts_phone_light", dark = false, width = Dp(393f), detail = DetailKind.Workouts)

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun highlightsWorkoutsFilterPhoneLight() = shell(
        "d3_highlights_workouts_phone_light", dark = false, width = Dp(393f), at = Destination.Highlights,
        filter = HighlightFilter.Workouts,
    )

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun fold8HeartUnfoldedLight() = shell(
        "d3_fold8_heart_unfolded_light", dark = false, width = Dp(933f), detail = DetailKind.HeartRate,
        posture = Posture.Flat(Dp(466.5f), Dp(0f)),
    )

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun consentUpdatePhoneLight() = status(
        "d3_consent_update_phone_light",
        false,
        LiveState.NeedsOura(needsReauth = true, notice = lab.oura.app.live.ConsentText.RECONNECT),
    )
}

/** Four nights in every domain, so calibrating cards share the same provisional n. */
private fun clipToCalibrating(feed: StoryFeed, keep: Int = 4): StoryFeed {
    val recovery = feed.recovery?.let { story ->
        val nights = story.nights.takeLast(keep)
        val present = nights.count { it.index != null }
        story.copy(
            nights = nights,
            n = present,
            early = true,
            latest = nights.lastOrNull { it.index != null },
            weeklyChange = null,
        )
    }
    val sleep = feed.sleep?.let { story ->
        val nights = story.nights.takeLast(keep)
        story.copy(nights = nights, n = nights.count { it.hasReading }, early = true)
    }
    val vitals = feed.vitals?.let { story ->
        val nights = story.nights.takeLast(keep)
        story.copy(nights = nights, n = nights.count { it.hasReading }, early = true, bands = emptyMap())
    }
    val activity = feed.activity?.let { story ->
        val days = story.days.takeLast(keep)
        story.copy(days = days, n = days.count { it.hasActivity }, early = true)
    }
    val heart = feed.heart?.let { story ->
        val days = story.days.takeLast(keep)
        val first = days.firstOrNull()?.date
        story.copy(
            days = days,
            workouts = if (first == null) emptyList() else story.workouts.filter { !it.date.isBefore(first) },
            sessions = if (first == null) emptyList() else story.sessions.filter { !it.date.isBefore(first) },
            n = days.count { it.avgAwakeBpm != null },
            early = true,
        )
    }
    val weight = feed.weight?.let { story ->
        val dates = story.dates.takeLast(keep)
        val kg = story.kg.takeLast(keep)
        story.copy(dates = dates, kg = kg, last = kg.lastOrNull { it != null }, n = kg.count { it != null }, early = true)
    }
    val balance = feed.balance?.let { story ->
        val dates = story.dates.takeLast(keep)
        val values = story.values.takeLast(keep)
        story.copy(dates = dates, values = values, last = values.lastOrNull { it != null }, n = values.count { it != null }, early = true)
    }
    return feed.copy(
        recovery = recovery,
        sleep = sleep,
        vitals = vitals,
        activity = activity,
        heart = heart,
        weight = weight,
        balance = balance,
    )
}
