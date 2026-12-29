package lab.oura.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import lab.oura.app.live.ConsentText
import lab.oura.app.live.LiveState
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** What the live screens can ask for. The activity wires these to the controller. */
class LiveActions(
    val signIn: () -> Unit,
    val connectOura: () -> Unit,
    val refresh: () -> Unit,
    val disconnectOura: () -> Unit,
    val deleteMyData: () -> Unit,
    val signOut: () -> Unit,
    val acceptConsent: () -> Unit,
)

/** Every state of live mode that is not the brief itself. */
@Composable
fun LiveStatusScreen(state: LiveState, busy: Boolean, actions: LiveActions) {
    when (state) {
        LiveState.Loading -> StatusFrame(
            kicker = "Oura Lab",
            title = "Loading",
            body = null,
            notice = null,
            tag = "live-loading",
        ) {}
        is LiveState.SignedOut -> StatusFrame(
            kicker = "Oura Lab",
            title = "Read-only charts from your Oura data",
            body = "Sign in to see your brief. Nothing is written back to your ring or your account.",
            notice = state.notice,
            tag = "live-signed-out",
        ) {
            OuraButton("Sign in", primary = true, enabled = !busy, onClick = actions.signIn, tag = "sign-in")
        }
        is LiveState.NeedsOura -> StatusFrame(
            kicker = "Oura Lab",
            title = if (state.needsReauth) "Connect your Oura account" else "Waiting for your first brief",
            body = if (state.needsReauth) {
                "You authorize read-only access on Oura, then return here. Your brief appears after the next sync."
            } else {
                "Oura is connected. Your first brief appears after the next sync."
            },
            notice = state.notice,
            tag = "live-needs-oura",
        ) {
            OuraButton(
                "Connect Oura",
                primary = state.needsReauth,
                enabled = !busy,
                onClick = actions.connectOura,
                tag = "connect-oura",
            )
            OuraButton("Refresh", primary = !state.needsReauth, enabled = !busy, onClick = actions.refresh, tag = "refresh")
            OuraButton("Sign out", primary = false, enabled = !busy, onClick = actions.signOut, tag = "sign-out")
        }
        is LiveState.ConsentNeeded -> StatusFrame(
            kicker = "Oura Lab",
            title = ConsentText.TITLE,
            body = ConsentText.INTRO,
            notice = state.notice,
            tag = "live-consent",
            sections = ConsentText.SECTIONS,
            footnote = ConsentText.VERSION_LINE,
        ) {
            OuraButton("I agree", primary = true, enabled = !busy, onClick = actions.acceptConsent, tag = "consent-accept")
            OuraButton("Sign out", primary = false, enabled = !busy, onClick = actions.signOut, tag = "sign-out")
        }
        is LiveState.Failure -> StatusFrame(
            kicker = "Oura Lab",
            title = "Your brief is not available",
            body = state.notice,
            notice = null,
            tag = "live-failure",
        ) {
            OuraButton("Refresh", primary = true, enabled = !busy, onClick = actions.refresh, tag = "refresh")
            OuraButton("Sign out", primary = false, enabled = !busy, onClick = actions.signOut, tag = "sign-out")
        }
        is LiveState.Ready -> Unit
    }
}

@Composable
private fun StatusFrame(
    kicker: String,
    title: String,
    body: String?,
    notice: String?,
    tag: String,
    sections: List<Pair<String, String>> = emptyList(),
    footnote: String? = null,
    actions: @Composable () -> Unit,
) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Box(
        Modifier
            .fillMaxSize()
            .background(colors.ground)
            .statusBarsPadding()
            .navigationBarsPadding()
            .testTag(tag),
    ) {
        Column(
            modifier = Modifier
                .align(Alignment.Center)
                .widthIn(max = OuraLabSpace.S5xl * 8)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = OuraLabSpace.S2xl),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.M),
        ) {
            BasicText(kicker, style = type.caption.copy(color = colors.ink3))
            BasicText(title, style = type.titleScreen.copy(color = colors.ink))
            if (body != null) BasicText(body, style = type.body.copy(color = colors.ink2))
            if (notice != null) {
                BasicText(notice, style = type.caption.copy(color = colors.ochre), modifier = Modifier.testTag("live-notice"))
            }
            sections.forEach { (heading, text) ->
                Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                    BasicText(heading, style = type.label.copy(color = colors.ink))
                    BasicText(text, style = type.body.copy(color = colors.ink2))
                }
            }
            if (footnote != null) BasicText(footnote, style = type.caption.copy(color = colors.ink3))
            Spacer(Modifier.height(OuraLabSpace.S))
            Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) { actions() }
        }
    }
}

@Composable
fun OuraButton(
    label: String,
    primary: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    tag: String,
    modifier: Modifier = Modifier,
) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    val shape = RoundedCornerShape(OuraLabRadius.Full)
    val fill = if (primary) colors.moss else Color.Transparent
    val ink = if (primary) colors.ground else colors.ink
    Box(
        modifier
            .fillMaxWidth()
            .heightIn(min = OuraLabSpace.S4xl)
            .clip(shape)
            .background(fill)
            .let { if (primary) it else it.border(OuraLabStroke.Hairline, colors.hairline, shape) }
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .testTag(tag),
        contentAlignment = Alignment.Center,
    ) {
        BasicText(
            label,
            style = type.bodyStrong.copy(color = if (enabled) ink else ink.copy(alpha = 0.5f)),
            modifier = Modifier.padding(horizontal = OuraLabSpace.L, vertical = OuraLabSpace.S),
        )
    }
}

/**
 * The discreet account entry in the empty status band above the kicker. It overlays the tray and
 * moves no tile, so [BriefGeometry] is untouched.
 */
@Composable
fun BoxScope.AccountEntry(onOpen: () -> Unit) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    Box(
        Modifier
            .align(Alignment.TopEnd)
            .statusBarsPadding()
            .padding(end = OuraLabSpace.Xl)
            .heightIn(min = OuraLabSpace.S4xl)
            .clickable(role = Role.Button, onClick = onOpen)
            .testTag("account-entry"),
        contentAlignment = Alignment.CenterEnd,
    ) {
        BasicText("Account", style = type.label.copy(color = colors.ink3))
    }
}

@Composable
fun BoxScope.AccountSheet(
    state: LiveState.Ready,
    busy: Boolean,
    actions: LiveActions,
    onClose: () -> Unit,
) {
    val colors = LocalOuraPalette.current
    val type = LocalOuraType.current
    var confirmDelete by remember { mutableStateOf(false) }
    BackHandler { if (confirmDelete) confirmDelete = false else onClose() }
    Box(
        Modifier
            .fillMaxSize()
            .background(colors.scrim)
            .clickable(onClick = onClose)
            .testTag("account-scrim"),
    )
    val sheetShape = RoundedCornerShape(topStart = OuraLabRadius.Sheet, topEnd = OuraLabRadius.Sheet)
    Column(
        Modifier
            .align(Alignment.BottomCenter)
            .widthIn(max = OuraLabSpace.S5xl * 9)
            .fillMaxWidth()
            .clip(sheetShape)
            .background(colors.tile)
            .pointerInput(Unit) { detectTapGestures {} }
            .navigationBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(OuraLabSpace.S2xl)
            .testTag("account-sheet"),
        verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S),
    ) {
        BasicText("Account", style = type.titleSection.copy(color = colors.ink))
        if (state.offline) {
            BasicText("Showing the last saved brief. The network did not answer.", style = type.caption.copy(color = colors.ochre))
        }
        if (state.notice != null) {
            BasicText(state.notice, style = type.caption.copy(color = colors.ink2), modifier = Modifier.testTag("live-notice"))
        }
        Spacer(Modifier.height(OuraLabSpace.Xs))
        if (confirmDelete) {
            BasicText(
                "This deletes your stored data and your account. It cannot be undone.",
                style = type.body.copy(color = colors.ink2),
            )
            OuraButton("Delete everything", primary = true, enabled = !busy, tag = "delete-confirm", onClick = {
                confirmDelete = false
                onClose()
                actions.deleteMyData()
            })
            OuraButton("Cancel", primary = false, enabled = true, tag = "delete-cancel", onClick = { confirmDelete = false })
        } else {
            OuraButton("Refresh", primary = true, enabled = !busy, tag = "refresh", onClick = {
                onClose()
                actions.refresh()
            })
            OuraButton(
                if (state.needsReauth) "Reconnect Oura" else "Connect Oura",
                primary = false,
                enabled = !busy,
                tag = "connect-oura",
                onClick = {
                    onClose()
                    actions.connectOura()
                },
            )
            if (!state.needsReauth) {
                OuraButton("Disconnect Oura", primary = false, enabled = !busy, tag = "disconnect-oura", onClick = {
                    onClose()
                    actions.disconnectOura()
                })
            }
            OuraButton("Sign out", primary = false, enabled = !busy, tag = "sign-out", onClick = {
                onClose()
                actions.signOut()
            })
            OuraButton("Delete my data", primary = false, enabled = !busy, tag = "delete-data", onClick = { confirmDelete = true })
            OuraButton("Close", primary = false, enabled = true, tag = "account-close", onClick = onClose)
        }
    }
}
