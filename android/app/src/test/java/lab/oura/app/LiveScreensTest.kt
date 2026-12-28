package lab.oura.app

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import lab.oura.app.live.LiveState
import lab.oura.app.snapshot.Snapshot
import lab.oura.app.ui.AccountEntry
import lab.oura.app.ui.AccountSheet
import lab.oura.app.ui.LiveActions
import lab.oura.app.ui.LiveStatusScreen
import lab.oura.app.ui.OuraTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w393dp-h852dp-mdpi")
class LiveScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private val calls = mutableListOf<String>()
    private val actions = LiveActions(
        signIn = { calls += "signIn" },
        connectOura = { calls += "connect" },
        refresh = { calls += "refresh" },
        disconnectOura = { calls += "disconnect" },
        deleteMyData = { calls += "delete" },
        signOut = { calls += "signOut" },
        acceptConsent = { calls += "acceptConsent" },
    )

    private fun status(state: LiveState, busy: Boolean = false) = compose.setContent {
        OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
            LiveStatusScreen(state, busy, actions)
        }
    }

    @Test
    fun signedOutShowsOneSignInButton() {
        status(LiveState.SignedOut("Your session ended. Sign in again."))
        compose.onNodeWithTag("sign-in").assertIsDisplayed().performClick()
        compose.onNodeWithText("Your session ended. Sign in again.").assertIsDisplayed()
        assertEquals(listOf("signIn"), calls)
    }

    @Test
    fun signInIsDisabledWhileBusy() {
        status(LiveState.SignedOut(), busy = true)
        compose.onNodeWithTag("sign-in").assertIsNotEnabled()
    }

    @Test
    fun needsOuraOffersConnectAndRefresh() {
        status(LiveState.NeedsOura(needsReauth = true))
        compose.onNodeWithTag("connect-oura").performClick()
        compose.onNodeWithTag("refresh").performClick()
        assertEquals(listOf("connect", "refresh"), calls)
    }

    @Test
    fun consentNeededOffersAgreeAndNoConnect() {
        status(LiveState.ConsentNeeded())
        compose.onNodeWithTag("live-consent").assertIsDisplayed()
        assertEquals(0, compose.onAllNodesWithTag("connect-oura").fetchSemanticsNodes().size)
        compose.onNodeWithTag("consent-accept").performClick()
        assertEquals(listOf("acceptConsent"), calls)
    }

    @Test
    fun consentAgreeIsDisabledWhileBusy() {
        status(LiveState.ConsentNeeded(), busy = true)
        compose.onNodeWithTag("consent-accept").assertIsNotEnabled()
    }

    @Test
    fun accountSheetRunsItsActionsAndGuardsDeleteBehindAConfirm() {
        var open by mutableStateOf(true)
        compose.setContent {
            OuraTheme(dark = false, typeBase = 16f, reducedMotion = true) {
                Box(Modifier.fillMaxSize()) {
                    AccountEntry { open = true }
                    if (open) {
                        AccountSheet(
                            state = LiveState.Ready(Snapshot(schemaVersion = "1"), notice = "Oura is disconnected."),
                            busy = false,
                            actions = actions,
                            onClose = { open = false },
                        )
                    }
                }
            }
        }
        compose.onNodeWithText("Oura is disconnected.").assertIsDisplayed()
        compose.onNodeWithTag("delete-data").performClick()
        assertEquals(emptyList<String>(), calls)
        compose.onNodeWithTag("delete-cancel").performClick()
        compose.onNodeWithTag("sign-out").performClick()
        assertEquals(listOf("signOut"), calls)
        compose.onNodeWithTag("account-entry").performClick()
        compose.onNodeWithTag("delete-data").performClick()
        compose.onNodeWithTag("delete-confirm").performClick()
        assertEquals(listOf("signOut", "delete"), calls)
    }
}
