package lab.oura.app

import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.BriefScreenThemed
import java.io.File
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class BriefScreenshotTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneNormalLight() = shot("normal_day.json", 393, dark = false, "phone_normal_light")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneNormalDark() = shot("normal_day.json", 393, dark = true, "phone_normal_dark")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneQuietLight() = shot("quiet_day.json", 393, dark = false, "phone_quiet_light")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneQuietDark() = shot("quiet_day.json", 393, dark = true, "phone_quiet_dark")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneEarlyLight() = shot("early_signal.json", 393, dark = false, "phone_early_light")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneEarlyDark() = shot("early_signal.json", 393, dark = true, "phone_early_dark")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverNormalLight() = shot("normal_day.json", 475, dark = false, "cover_normal_light")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverNormalDark() = shot("normal_day.json", 475, dark = true, "cover_normal_dark")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverQuietLight() = shot("quiet_day.json", 475, dark = false, "cover_quiet_light")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverQuietDark() = shot("quiet_day.json", 475, dark = true, "cover_quiet_dark")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverEarlyLight() = shot("early_signal.json", 475, dark = false, "cover_early_light")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverEarlyDark() = shot("early_signal.json", 475, dark = true, "cover_early_dark")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitNormalLight() = shot("normal_day.json", 704, dark = false, "portrait_normal_light")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitNormalDark() = shot("normal_day.json", 704, dark = true, "portrait_normal_dark")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitQuietLight() = shot("quiet_day.json", 704, dark = false, "portrait_quiet_light")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitQuietDark() = shot("quiet_day.json", 704, dark = true, "portrait_quiet_dark")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitEarlyLight() = shot("early_signal.json", 704, dark = false, "portrait_early_light")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitEarlyDark() = shot("early_signal.json", 704, dark = true, "portrait_early_dark")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeNormalLight() = shot("normal_day.json", 933, dark = false, "landscape_normal_light")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeNormalDark() = shot("normal_day.json", 933, dark = true, "landscape_normal_dark")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeQuietLight() = shot("quiet_day.json", 933, dark = false, "landscape_quiet_light")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeQuietDark() = shot("quiet_day.json", 933, dark = true, "landscape_quiet_dark")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeEarlyLight() = shot("early_signal.json", 933, dark = false, "landscape_early_light")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeEarlyDark() = shot("early_signal.json", 933, dark = true, "landscape_early_dark")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneEmptyLight() = shot("empty_block.json", 393, dark = false, "phone_empty_light")

    @Test
    @Config(qualifiers = "w393dp-h852dp-mdpi")
    fun phoneEmptyDark() = shot("empty_block.json", 393, dark = true, "phone_empty_dark")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverEmptyLight() = shot("empty_block.json", 475, dark = false, "cover_empty_light")

    @Test
    @Config(qualifiers = "w475dp-h751dp-mdpi")
    fun coverEmptyDark() = shot("empty_block.json", 475, dark = true, "cover_empty_dark")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitEmptyLight() = shot("empty_block.json", 704, dark = false, "portrait_empty_light")

    @Test
    @Config(qualifiers = "w704dp-h933dp-mdpi")
    fun portraitEmptyDark() = shot("empty_block.json", 704, dark = true, "portrait_empty_dark")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeEmptyLight() = shot("empty_block.json", 933, dark = false, "landscape_empty_light")

    @Test
    @Config(qualifiers = "w933dp-h704dp-mdpi")
    fun landscapeEmptyDark() = shot("empty_block.json", 933, dark = true, "landscape_empty_dark")

    private fun shot(fixture: String, width: Int, dark: Boolean, name: String) {
        val snapshot = parseSnapshot(File("../../tests/fixtures/api/$fixture").readText())
        compose.setContent {
            BriefScreenThemed(snapshot = snapshot, widthDp = width, dark = dark, reducedMotion = true)
        }
        compose.onRoot().captureRoboImage(
            "src/test/snapshots/$name.png",
            RoborazziOptions(
                compareOptions = RoborazziOptions.CompareOptions(changeThreshold = 0.002f),
            ),
        )
    }
}
