package lab.oura.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import java.io.File
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.snapshot.parseSnapshot
import lab.oura.app.ui.BriefScreenThemed
import lab.oura.app.ui.DetailScreen
import lab.oura.app.ui.OuraTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

private fun fixture(name: String): Snapshot =
    parseSnapshot(File("../../tests/fixtures/api/$name").readText())

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class AssociationsDetailBehaviorTest {
    @get:Rule
    val compose = createComposeRule()

    private fun detail(file: String, back: String? = "Today") {
        val snapshot = fixture(file)
        compose.setContent {
            OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
                Box(Modifier.fillMaxSize()) {
                    DetailScreen(
                        block = snapshot.blocks.first { it.id == "forest" },
                        verdict = snapshot.verdict.line,
                        widthDp = 393,
                        stale = false,
                        onBack = {},
                        backLabel = back,
                    )
                }
            }
        }
        compose.waitForIdle()
    }

    @Test
    fun pillListsOutcomesByTheirNames() {
        detail("associations_long.json")
        compose.onNodeWithTag("detail-range").assertIsDisplayed()
        compose.onAllNodesWithText("High stress minutes")[0].assertIsDisplayed()
        compose.onAllNodesWithText("Sleep latency")[0].assertIsDisplayed()
    }

    @Test
    fun noKeyReachesTheScreenAsSnakeCase() {
        detail("associations_long.json")
        compose.onAllNodes(hasText("_", substring = true)).assertCountEquals(0)
    }

    @Test
    fun pillIsLeftOutWhenThereIsNothingToChoose() {
        detail("associations_unusual.json")
        compose.onAllNodesWithTag("detail-range").assertCountEquals(0)
        compose.onAllNodes(hasText("_", substring = true)).assertCountEquals(0)
    }

    @Test
    fun noBackLinkWhenThereIsNowhereToGo() {
        detail("associations_long.json", back = null)
        compose.onAllNodesWithTag("detail-back").assertCountEquals(0)
    }

    @Test
    fun longSubtitleIsNotCutToOneLine() {
        detail("associations_long.json")
        compose.onNodeWithText("Early signal, an association and not a cause.", substring = true).assertIsDisplayed()
        val full = "Observed associations between daily exposures and outcomes over the last 28 days. " +
            "Early signal, an association and not a cause."
        compose.onNodeWithText(full).assertIsDisplayed()
    }
}

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w841dp-h701dp-mdpi")
class UnfoldedPaneBehaviorTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun backNamesWhereItGoes() {
        val snapshot = fixture("normal_day.json")
        compose.setContent { BriefScreenThemed(snapshot, 841, dark = false, reducedMotion = true) }
        compose.waitForIdle()

        compose.onAllNodesWithTag("detail-back").assertCountEquals(0)

        compose.onNodeWithTag("tile-2").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("‹ Today").assertIsDisplayed()

        compose.onNodeWithTag("tile-0").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("‹ Balance").assertIsDisplayed()

        compose.onNodeWithTag("detail-back").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("‹ Today").assertIsDisplayed()

        compose.onNodeWithTag("detail-back").performClick()
        compose.waitForIdle()
        compose.onAllNodesWithTag("detail-back").assertCountEquals(0)
        compose.onAllNodesWithText("‹ Recovery").assertCountEquals(0)
    }

    @Test
    fun paneContentStaysInsideTheWindow() {
        val snapshot = fixture("normal_day.json")
        compose.setContent { BriefScreenThemed(snapshot, 841, dark = false, reducedMotion = true) }
        compose.waitForIdle()
        listOf("detail-back", "detail-range", "detail-chart").forEach { tag ->
            val bounds = compose.onAllNodesWithTag(tag).fetchSemanticsNodes().map { it.boundsInRoot }
            bounds.forEach {
                org.junit.Assert.assertTrue("$tag right ${it.right}", it.right <= 841f - 8f)
            }
        }
    }
}

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w915dp-h412dp-mdpi")
class RotationBehaviorTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    private fun rotate(qualifiers: String) {
        RuntimeEnvironment.setQualifiers(qualifiers)
        compose.activityRule.scenario.recreate()
        compose.waitForIdle()
    }

    @Test
    fun openDetailFollowsTheWindowAcrossRotations() {
        compose.onNodeWithTag("tile-2").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("‹ Today").assertIsDisplayed()

        rotate("w393dp-h852dp-mdpi")
        compose.onNodeWithTag("detail").assertIsDisplayed()
        compose.onNodeWithTag("detail-back").assertIsDisplayed()
        compose.onNodeWithText("‹ Today").assertIsDisplayed()
        compose.onAllNodesWithText("Balance").assertCountEquals(1)

        rotate("w915dp-h412dp-mdpi")
        compose.onNodeWithTag("tray").assertIsDisplayed()
        compose.onNodeWithText("‹ Today").assertIsDisplayed()
        compose.onAllNodesWithText("Balance").assertCountEquals(2)

        rotate("w393dp-h852dp-mdpi")
        compose.onNodeWithTag("detail").assertIsDisplayed()
        compose.onAllNodesWithText("Balance").assertCountEquals(1)
    }

    @Test
    fun briefStaysTheBriefWhenNothingWasOpen() {
        compose.onNodeWithTag("tray").assertIsDisplayed()
        rotate("w393dp-h852dp-mdpi")
        compose.onNodeWithTag("tray").assertIsDisplayed()
        compose.onAllNodesWithTag("detail").assertCountEquals(0)
    }
}
