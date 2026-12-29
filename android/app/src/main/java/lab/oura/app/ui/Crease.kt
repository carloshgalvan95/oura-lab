package lab.oura.app.ui

import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import lab.oura.design.OuraLabSpace

/** How the device is held. The fold decides where the crease ma sits. */
sealed interface Posture {
    /** A flat window. [hingeCenterX] is the vertical fold when the device has one, else null. */
    data class Flat(val hingeCenterX: Dp? = null, val hingeWidth: Dp = OuraLabSpace.S0) : Posture

    /** Half opened with a horizontal hinge: the screen above the hinge shows the finding. */
    data class Tabletop(val hingeTop: Dp, val hingeBottom: Dp) : Posture

    companion object {
        val Unfolded: Posture = Flat()
    }
}

/** Widths of the three regions of the expanded layout. */
data class PanePlan(
    val rail: Dp,
    val margin: Dp,
    val crease: Dp,
    val list: Dp,
    val detail: Dp,
)

/**
 * The expanded layout: the rail, a margin, the list pane, a crease ma centered on the fold, the
 * detail pane, and a margin. The list pane is `fold - crease / 2 - (rail + margin)` wide, so the
 * fold lands in the middle of the crease whatever the window width. A hinge adds its own width to
 * the crease so nothing is drawn under it.
 */
fun panePlan(windowWidth: Dp, posture: Posture): PanePlan {
    val rail = OuraLabSpace.RailWidth
    val margin = OuraLabSpace.MarginExpanded
    val hinge = (posture as? Posture.Flat)?.hingeWidth ?: OuraLabSpace.S0
    val crease = OuraLabSpace.CreaseMa + hinge
    val fold = (posture as? Posture.Flat)?.hingeCenterX ?: (windowWidth / 2f)
    val list = fold - crease / 2f - (rail + margin)
    val detail = windowWidth - (fold + crease / 2f) - margin
    return PanePlan(rail, margin, crease, list.coerceAtLeast(OuraLabSpace.S0), detail.coerceAtLeast(OuraLabSpace.S0))
}

/** Heights of the regions of the tabletop layout: the upper pane, the crease, the lower pane. */
data class TabletopPlan(val top: Dp, val crease: Dp, val bottom: Dp)

/**
 * With a horizontal hinge the crease turns horizontal. It is centered on the hinge and is the 48 dp
 * ma plus the hinge's own height, so nothing is drawn under the hinge.
 */
fun tabletopPlan(windowHeight: Dp, posture: Posture.Tabletop): TabletopPlan {
    val center = (posture.hingeTop + posture.hingeBottom) / 2f
    val crease = OuraLabSpace.CreaseMa + (posture.hingeBottom - posture.hingeTop)
    val top = (center - crease / 2f).coerceAtLeast(OuraLabSpace.S0)
    val bottom = (windowHeight - (center + crease / 2f)).coerceAtLeast(OuraLabSpace.S0)
    return TabletopPlan(top, crease, bottom)
}

/** Which fold the window reports, as plain numbers so the rule can be tested. */
fun postureFrom(
    halfOpened: Boolean,
    horizontal: Boolean,
    leftDp: Float,
    topDp: Float,
    rightDp: Float,
    bottomDp: Float,
): Posture = when {
    horizontal && halfOpened -> Posture.Tabletop(topDp.dp, bottomDp.dp)
    !horizontal -> Posture.Flat((leftDp + rightDp).dp / 2f, (rightDp - leftDp).dp)
    else -> Posture.Unfolded
}
