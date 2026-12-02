package lab.oura.app

import lab.oura.app.chart.OneByOneType

/**
 * Chart-body size measured from the tile at mdpi, after the header.
 * [TileBodyTest] checks the live tile still has these sizes.
 */
data class ColumnTileBody(
    val name: String,
    val width: Float,
    val height: Float,
    val type: OneByOneType,
)

private val compact = OneByOneType(listOf(34f, 26f, 16f), listOf(72.1f, 54f, 28.3f), 20f, 58f)
private val medium = OneByOneType(listOf(36f, 28f, 18f), listOf(77.2f, 59.2f, 30.9f), 22f, 62.5f)
private val expanded = OneByOneType(listOf(38f, 28f, 20f), listOf(82.4f, 61.8f, 33.5f), 22f, 67f)

fun columnTileBodies(): List<ColumnTileBody> = listOf(
    ColumnTileBody("phone_early", 112f, 54f, compact),
    ColumnTileBody("cover_normal", 169f, 145f, compact),
    ColumnTileBody("cover_early", 169f, 125f, compact),
    ColumnTileBody("portrait_normal", 112f, 71f, medium),
    ColumnTileBody("portrait_early", 112f, 49f, medium),
    ColumnTileBody("landscape_normal", 161f, 134f, expanded),
    ColumnTileBody("landscape_early", 161f, 111f, expanded),
)
