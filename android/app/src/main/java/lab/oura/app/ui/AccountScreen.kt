package lab.oura.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import java.time.ZoneId
import androidx.compose.ui.unit.Dp
import lab.oura.app.live.LiveState
import lab.oura.app.story.Freshness
import lab.oura.app.story.StoryFeed
import lab.oura.app.story.StoryFormat
import lab.oura.design.OuraLabRadius
import lab.oura.design.OuraLabSizeClass
import lab.oura.design.OuraLabSpace
import lab.oura.design.OuraLabStroke

/** The live side of the account: the state, whether work is running, and the actions. Null in fixture mode. */
class LiveAccount(val state: LiveState.Ready, val busy: Boolean, val actions: LiveActions)

/** The cached nights count: nights the snapshot holds a reading for. */
fun cachedNights(feed: StoryFeed): Int = feed.recovery?.nights?.count { it.index != null } ?: 0

@Composable
fun ThemeSelector(selected: ThemePreference, onSelect: (ThemePreference) -> Unit, modifier: Modifier = Modifier) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(OuraLabSpace.S)) {
        ThemePreference.entries.forEach { option ->
            val on = option == selected
            val shape = RoundedCornerShape(OuraLabRadius.Full)
            Row(
                Modifier
                    .weight(1f)
                    .height(OuraLabSpace.TouchTarget)
                    .clip(shape)
                    .background(if (on) palette.moss else palette.tile)
                    .border(OuraLabStroke.Hairline, if (on) palette.moss else palette.hairline, shape)
                    .selectable(selected = on, role = Role.RadioButton) { onSelect(option) }
                    .testTag("theme-${option.name.lowercase()}"),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                BasicText(option.label, style = type.bodyStrong.copy(color = if (on) palette.ctaOnMoss else palette.ink))
            }
        }
    }
}

/** Account: what the app holds, the theme, and the live actions when signed in. */
@Composable
fun AccountScreen(
    feed: StoryFeed,
    freshness: Freshness,
    zone: ZoneId,
    theme: ThemePreference,
    onTheme: (ThemePreference) -> Unit,
    live: LiveAccount?,
    modifier: Modifier = Modifier,
    onActed: () -> Unit = {},
    inPane: Boolean = false,
    marginOverride: Dp? = null,
) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    var confirmDelete by remember { mutableStateOf(false) }
    BoxWithConstraints(modifier.fillMaxSize().testTag("account")) {
        val margin = marginOverride ?: OuraLabSizeClass.marginFor(maxWidth.value)
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = PaddingValues(
                start = margin,
                end = margin,
                top = statusBarTop(),
                bottom = feedBottomPadding(inPane = inPane, navInset = navigationBarBottom()),
            ),
            verticalArrangement = Arrangement.spacedBy(OuraLabSpace.CardGap),
        ) {
            item(key = "title") { ScreenTitle("Account") }
            item(key = "brief") {
                StoryCard {
                    Kicker("Your brief")
                    AccountLine("Last sync", freshness.lastSync?.let { StoryFormat.stamp(it, zone) } ?: "not recorded", "last-sync")
                    AccountLine("Nights in this brief", cachedNights(feed).toString(), "cached-nights")
                    if (live?.state?.offline == true) {
                        BasicText(OfflineNotice, style = type.caption.copy(color = palette.ochre))
                    }
                    live?.state?.notice?.let {
                        BasicText(it, style = type.caption.copy(color = palette.ink2), modifier = Modifier.testTag("live-notice"))
                    }
                }
            }
            item(key = "theme") {
                StoryCard {
                    Kicker("Appearance")
                    ThemeSelector(theme, onTheme)
                }
            }
            if (live != null) {
                item(key = "actions") {
                    StoryCard {
                        Kicker("Oura connection")
                        val busy = live.busy
                        val actions = live.actions
                        if (confirmDelete) {
                            BasicText(
                                "This deletes your stored data and your account. It cannot be undone.",
                                style = type.body.copy(color = palette.ink2),
                            )
                            OuraButton("Delete everything", primary = false, destructive = true, enabled = !busy, tag = "delete-confirm", onClick = {
                                confirmDelete = false
                                onActed()
                                actions.deleteMyData()
                            })
                            OuraButton("Cancel", primary = false, enabled = true, tag = "delete-cancel", onClick = { confirmDelete = false })
                        } else {
                            OuraButton("Refresh", primary = true, enabled = !busy, tag = "refresh", onClick = {
                                onActed()
                                actions.refresh()
                            })
                            if (live.state.needsReauth) {
                                OuraButton(
                                    "Reconnect Oura",
                                    primary = false,
                                    enabled = !busy,
                                    tag = "connect-oura",
                                    onClick = {
                                        onActed()
                                        actions.connectOura()
                                    },
                                )
                            } else {
                                OuraButton("Disconnect Oura", primary = false, enabled = !busy, tag = "disconnect-oura", onClick = {
                                    onActed()
                                    actions.disconnectOura()
                                })
                            }
                            OuraButton("Sign out", primary = false, enabled = !busy, tag = "sign-out", onClick = {
                                onActed()
                                actions.signOut()
                            })
                            OuraButton("Delete my data", primary = false, destructive = true, enabled = !busy, tag = "delete-data", onClick = { confirmDelete = true })
                        }
                    }
                }
            }
        }
        StatusBarScrim(Modifier.align(Alignment.TopCenter))
    }
}

@Composable
private fun AccountLine(label: String, value: String, tag: String) {
    val palette = LocalOuraPalette.current
    val type = LocalOuraType.current
    Row(Modifier.fillMaxWidth().padding(vertical = OuraLabSpace.Xs), horizontalArrangement = Arrangement.SpaceBetween) {
        BasicText(label, style = type.body.copy(color = palette.ink2))
        BasicText(value, style = type.bodyStrong.copy(color = palette.ink), modifier = Modifier.testTag(tag))
    }
}

/** What the app says when the network did not answer and the cached brief is shown. */
const val OfflineNotice = "Showing the last saved brief. The network did not answer."
