package lab.oura.app.ui

import androidx.compose.ui.unit.Dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CreaseTest {
    @Test
    fun theFold8CreaseIsCenteredOnTheFold() {
        val plan = panePlan(Dp(933f), Posture.Flat(Dp(466.5f), Dp(0f)))
        assertEquals(48f, plan.crease.value, 1e-3f)
        assertEquals(338.5f, plan.list.value, 1e-3f)
        assertEquals(418.5f, plan.detail.value, 1e-3f)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(466.5f, creaseCenter, 1e-3f)
    }

    @Test
    fun aHingeWidensTheCreaseAndTheListGivesWay() {
        val plan = panePlan(Dp(933f), Posture.Flat(Dp(466.5f), Dp(20f)))
        assertEquals(68f, plan.crease.value, 1e-3f)
        assertEquals(328.5f, plan.list.value, 1e-3f)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(466.5f, creaseCenter, 1e-3f)
    }

    @Test
    fun withoutAFoldTheCreaseSitsInTheMiddleOfTheWindow() {
        val plan = panePlan(Dp(1000f), Posture.Unfolded)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(500f, creaseCenter, 1e-3f)
        assertTrue(plan.list.value > 0f && plan.detail.value > 0f)
    }

    @Test
    fun aPaneNeverGoesNegativeInANarrowWindow() {
        val plan = panePlan(Dp(60f), Posture.Unfolded)
        assertEquals(0f, plan.list.value, 0f)
        assertEquals(0f, plan.detail.value, 0f)
    }

    @Test
    fun theWindowFoldDecidesThePosture() {
        val tabletop = postureFrom(true, true, 0f, 350f, 933f, 354f)
        assertEquals(Posture.Tabletop(Dp(350f), Dp(354f)), tabletop)
        val book = postureFrom(false, false, 466f, 0f, 467f, 704f)
        assertTrue(book is Posture.Flat && book.hingeCenterX!!.value == 466.5f)
        assertEquals(Posture.Unfolded, postureFrom(false, true, 0f, 350f, 933f, 354f))
    }

    @Test
    fun theTabletopCreaseIsHorizontalAndCenteredOnTheHinge() {
        val plan = tabletopPlan(Dp(704f), Posture.Tabletop(Dp(350f), Dp(354f)))
        assertEquals(52f, plan.crease.value, 1e-3f)
        assertEquals(326f, plan.top.value, 1e-3f)
        assertEquals(326f, plan.bottom.value, 1e-3f)
        assertEquals(704f, plan.top.value + plan.crease.value + plan.bottom.value, 1e-3f)
    }
}
