package lab.oura.app.ui

import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CreaseTest {
    @Test
    fun theFold8CreaseIsCenteredOnTheFold() {
        val plan = panePlan(933.dp, Posture.Flat(466.5.dp, 0.dp))
        assertEquals(48f, plan.crease.value, 1e-3f)
        assertEquals(338.5f, plan.list.value, 1e-3f)
        assertEquals(418.5f, plan.detail.value, 1e-3f)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(466.5f, creaseCenter, 1e-3f)
    }

    @Test
    fun aHingeWidensTheCreaseAndTheListGivesWay() {
        val plan = panePlan(933.dp, Posture.Flat(466.5.dp, 20.dp))
        assertEquals(68f, plan.crease.value, 1e-3f)
        assertEquals(328.5f, plan.list.value, 1e-3f)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(466.5f, creaseCenter, 1e-3f)
    }

    @Test
    fun withoutAFoldTheCreaseSitsInTheMiddleOfTheWindow() {
        val plan = panePlan(1000.dp, Posture.Unfolded)
        val creaseCenter = plan.rail.value + plan.margin.value + plan.list.value + plan.crease.value / 2f
        assertEquals(500f, creaseCenter, 1e-3f)
        assertTrue(plan.list.value > 0f && plan.detail.value > 0f)
    }

    @Test
    fun aPaneNeverGoesNegativeInANarrowWindow() {
        val plan = panePlan(60.dp, Posture.Unfolded)
        assertEquals(0f, plan.list.value, 0f)
        assertEquals(0f, plan.detail.value, 0f)
    }

    @Test
    fun theWindowFoldDecidesThePosture() {
        val tabletop = postureFrom(true, true, 0f, 350f, 933f, 354f)
        assertEquals(Posture.Tabletop(350.dp, 354.dp), tabletop)
        val book = postureFrom(false, false, 466f, 0f, 467f, 704f)
        assertTrue(book is Posture.Flat && book.hingeCenterX!!.value == 466.5f)
        assertEquals(Posture.Unfolded, postureFrom(false, true, 0f, 350f, 933f, 354f))
    }
}
