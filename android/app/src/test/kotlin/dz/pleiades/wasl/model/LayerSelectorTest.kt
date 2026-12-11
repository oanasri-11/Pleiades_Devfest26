package dz.pleiades.wasl.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LayerSelectorTest {
    private val allOn = Env(network = true, cellular = true, smsPermission = true, nearbyPermission = true)
    private val consent = Settings(relayOn = true, smsConsent = true, ingressNumber = "0555000000")

    @Test fun lifeThreateningUsesEveryEligibleLayerAtOnce() {
        val p = LayerSelector.plan(consent, allOn, Urgency.LIFE_THREATENING)
        assertEquals(setOf(Layer.NETWORK, Layer.SMS, Layer.MESH), p.sendNow.toSet())
        assertTrue(p.escalateTo.isEmpty())
    }

    @Test fun normalUsesTheLadderAndKeepsTheRestForEscalation() {
        val p = LayerSelector.plan(consent, allOn, Urgency.NORMAL)
        assertEquals(listOf(Layer.NETWORK, Layer.MESH), p.sendNow)
        assertEquals(listOf(Layer.SMS), p.escalateTo)
    }

    @Test fun smsNeedsConsentNumberPermissionAndCellular() {
        fun block(s: Settings, e: Env) = LayerSelector.plan(s, e, Urgency.URGENT).layers.first { it.layer == Layer.SMS }.block
        assertEquals(Block.NO_CONSENT, block(consent.copy(smsConsent = false), allOn))
        assertEquals(Block.NO_INGRESS_NUMBER, block(consent.copy(ingressNumber = " "), allOn))
        assertEquals(Block.NO_SMS_PERMISSION, block(consent, allOn.copy(smsPermission = false)))
        assertEquals(Block.NO_CELLULAR, block(consent, allOn.copy(cellular = false)))
        assertEquals(Block.NONE, block(consent, allOn))
    }

    @Test fun meshIsOnlyEligibleWhileRelayIsOnAndNotPaused() {
        fun block(s: Settings, e: Env = allOn) = LayerSelector.plan(s, e, Urgency.URGENT).layers.first { it.layer == Layer.MESH }.block
        assertEquals(Block.RELAY_OFF, block(consent.copy(relayOn = false)))
        assertEquals(Block.NO_NEARBY_PERMISSION, block(consent, allOn.copy(nearbyPermission = false)))
        assertEquals(Block.RELAY_PAUSED, block(consent.copy(relayPaused = true)))
        assertEquals(Block.NONE, block(consent))
    }

    @Test fun nothingEligibleMeansNoPlan() {
        val p = LayerSelector.plan(Settings(), Env(false, false, false, false), Urgency.LIFE_THREATENING)
        assertFalse(p.anyEligible)
        assertTrue(p.sendNow.isEmpty())
    }
}
