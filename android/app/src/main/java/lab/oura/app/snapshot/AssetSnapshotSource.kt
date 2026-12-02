package lab.oura.app.snapshot

import android.content.res.AssetManager

class AssetSnapshotSource(
    private val assets: AssetManager,
) : SnapshotSource {
    override fun load(name: String): Snapshot {
        val text = assets.open(name).bufferedReader().use { it.readText() }
        return parseSnapshot(text)
    }
}
