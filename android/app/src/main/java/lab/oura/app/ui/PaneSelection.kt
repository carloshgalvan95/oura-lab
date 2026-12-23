package lab.oura.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

private const val HISTORY_LIMIT = 8

/**
 * Which tile the expanded pane shows, and the tiles it showed before. Back returns to the
 * previous one, so the link can name it. It is saved with the instance state, so a rotation keeps it.
 */
@Stable
class PaneSelection(initialId: String, initialHistory: List<String> = emptyList()) {
    var selectedId: String by mutableStateOf(initialId)
        private set

    private var past: List<String> by mutableStateOf(initialHistory)

    /** The tile back returns to, or null when the pane is on its first tile. */
    val backTarget: String? get() = past.lastOrNull()

    fun select(id: String) {
        if (id == selectedId) return
        past = (past + selectedId).takeLast(HISTORY_LIMIT)
        selectedId = id
    }

    fun back(): Boolean {
        val previous = past.lastOrNull() ?: return false
        past = past.dropLast(1)
        selectedId = previous
        return true
    }

    /** Opens [id] as the only tile, with nothing to go back to. */
    fun reset(id: String) {
        past = emptyList()
        selectedId = id
    }

    companion object {
        val Saver: Saver<PaneSelection, Any> = listSaver(
            save = { listOf(it.selectedId) + it.past },
            restore = { PaneSelection(it.first(), it.drop(1)) },
        )
    }
}

@Composable
fun rememberPaneSelection(initialId: String): PaneSelection =
    rememberSaveable(saver = PaneSelection.Saver) { PaneSelection(initialId) }
