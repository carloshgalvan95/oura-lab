package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import lab.oura.app.live.ConsentText
import lab.oura.app.live.LiveState
import lab.oura.design.OuraLabChart
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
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

/** Every state of live mode that is not the feed itself. */
@Composable
fun LiveStatusScreen(state: LiveState, busy: Boolean, actions: LiveActions) {
    when (state) {
        LiveState.Loading -> LoadingScreen()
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
            title = if (state.needsReauth) "Update your Oura permissions" else "Waiting for your first brief",
            body = if (state.needsReauth) {
                "Oura needs two more read-only permissions before those charts can sync. Your current charts stay until then."
            } else {
                "Oura is connected. Your first brief appears after the next sync."
            },
            notice = state.notice,
            tag = "live-needs-oura",
            sections = if (state.needsReauth) {
                listOf(
                    "Daytime heart rate" to "Awake heart rate through the day, used for the Heart rate charts.",
                    "Workouts" to "Workout and session summaries, used for the Workouts charts.",
                )
            } else {
                emptyList()
            },
            brand = state.needsReauth,
        ) {
            if (state.needsReauth) {
                OuraButton(
                    "Reconnect Oura",
                    primary = true,
                    enabled = !busy,
                    onClick = actions.connectOura,
                    tag = "connect-oura",
                )
            }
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
            brand = true,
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

/**
 * A feed-shaped skeleton: well blocks with a pulse, steady when motion is reduced. It keeps the
 * geometry the ready feed has, the title row, the bar clearance and a placeholder for the bar
 * itself, so the move to the ready feed does not shift anything.
 */
@Composable
fun LoadingScreen(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    BoxWithConstraints(modifier.fillMaxSize().background(palette.ground).testTag("live-loading")) {
        val margin = OuraLabSizeClass.marginFor(maxWidth.value)
        Column(
            Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(start = margin, end = margin, top = OuraLabSpace.S, bottom = feedBottomPadding(false, navigationBarBottom())),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
        ) {
            TodayTitle()
            StoryCard(description = "Loading your brief.") {
                SkeletonLine(0.3f)
                SkeletonLine(0.55f)
                SkeletonWell(OuraLabChart.RecoveryHeight)
            }
            StoryCard(description = null) {
                SkeletonLine(0.4f)
                SkeletonWell(OuraLabChart.MiniHeight)
            }
        }
        NavBarSkeleton(Modifier.align(Alignment.BottomCenter))
    }
}

/** The 76 dp bar as four pulsing pills, so the bar's height is already taken while loading. */
@Composable
private fun NavBarSkeleton(modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val alpha = skeletonAlpha()
    Box(
        modifier
            .fillMaxWidth()
            .background(palette.tile)
            .drawBehind { drawLine(palette.hairline, Offset.Zero, Offset(size.width, 0f), OuraLabStroke.Hairline.toPx()) }
            .testTag("loading-bar"),
    ) {
        Row(Modifier.navigationBarsPadding().height(OuraLabSpace.NavHeight).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            repeat(Destination.entries.size) {
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(
                        Modifier
                            .size(width = OuraLabSpace.S5xl, height = OuraLabSpace.S3xl)
                            .graphicsLayer { this.alpha = alpha }
                            .clip(RoundedCornerShape(OuraLabRadius.Full))
                            .background(palette.sand),
                    )
                }
            }
        }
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
    brand: Boolean = false,
    actions: @Composable () -> Unit,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    BoxWithConstraints(
        Modifier
            .fillMaxSize()
            .background(palette.ground)
            .statusBarsPadding()
            .navigationBarsPadding()
            .testTag(tag),
    ) {
        val margin = OuraLabSizeClass.marginFor(maxWidth.value)
        Column(
            modifier = Modifier
                .align(Alignment.Center)
                .widthIn(max = OuraLabSpace.S5xl * 8)
                .fillMaxWidth()
                .then(if (brand) Modifier.fillMaxSize() else Modifier.verticalScroll(rememberScrollState()))
                .padding(horizontal = margin, vertical = OuraLabSpace.L)
                .padding(bottom = if (brand) OuraLabSpace.S2xl else OuraLabSpace.S0),
        ) {
            Column(
                modifier = if (brand) Modifier.weight(1f).verticalScroll(rememberScrollState()) else Modifier,
            ) {
                StoryCard {
                    if (brand) BrandMark(size = lab.oura.design.OuraLabSize.BrandMarkConsent)
                    Kicker(kicker)
                    BasicText(title, style = type.titleScreen.copy(color = palette.ink), modifier = Modifier.semantics { heading() })
                    if (body != null) BasicText(body, style = type.body.copy(color = palette.ink2))
                    if (notice != null) {
                        BasicText(notice, style = type.caption.copy(color = palette.ochre), modifier = Modifier.testTag("live-notice"))
                    }
                    sections.forEach { (heading, text) ->
                        Column(verticalArrangement = Arrangement.spacedBy(OuraLabSpace.Xs)) {
                            BasicText(heading, style = type.bodyStrong.copy(color = palette.ink))
                            BasicText(text, style = type.body.copy(color = palette.ink2))
                        }
                    }
                    if (footnote != null) BasicText(footnote, style = type.caption.copy(color = palette.ink3))
                    if (!brand) {
                        Spacer(Modifier.height(OuraLabSpace.S))
                        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) { actions() }
                    }
                }
            }
            if (brand) {
                Spacer(Modifier.height(OuraLabSpace.S))
                Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) { actions() }
            }
        }
    }
}
