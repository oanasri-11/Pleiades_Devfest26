package dz.pleiades.wasl.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class StatusTest {
    private val t0 = 1_000_000_000L
    private fun req(vararg e: StepEvent, withdrawal: Long? = null) = SosRequest(
        id = "7f3ac1b2", ref = "7F3A-C1B2", createdAt = t0, category = Category.WATER, urgency = Urgency.URGENT,
        people = 3, locationSource = LocationSource.LANDMARK, locationText = "x", lat = null, lon = null,
        accuracyM = null, locationAt = null, note = "", events = e.toList(), withdrawalRequestedAt = withdrawal,
    )
    private fun ev(k: StepKind, c: Carrier, at: Long) = StepEvent(k, c, at)

    @Test fun storedOnly() {
        val d = Status.derive(req(ev(StepKind.CREATED, Carrier.LOCAL, t0)), t0 + 1000)
        assertEquals(Headline.STORED, d.headline)
    }

    @Test fun smsHandedOffIsNotAConfirmation() {
        val d = Status.derive(req(ev(StepKind.CREATED, Carrier.LOCAL, t0), ev(StepKind.SMS_SENT, Carrier.SMS, t0 + 1)), t0 + 2)
        assertEquals(Headline.SMS_HANDED, d.headline)
    }

    @Test fun operatorReportNeverBecomesPlatformReceipt() {
        val d = Status.derive(req(ev(StepKind.SMS_SENT, Carrier.SMS, t0), ev(StepKind.SMS_DELIVERY_REPORT, Carrier.SMS, t0 + 5)), t0 + 10)
        assertEquals(Headline.SMS_REPORT, d.headline)
        assertFalse(d.headline == Headline.PLATFORM)
    }

    @Test fun lateTransportReceiptDoesNotOverwriteAResponse() {
        val d = Status.derive(
            req(
                ev(StepKind.PLATFORM_CLAIM, Carrier.NETWORK, t0 + 10),
                ev(StepKind.GATEWAY_RECEIPT, Carrier.NEARBY, t0 + 50), // arrives later but proves less
            ),
            t0 + 100,
        )
        assertEquals(Headline.PLATFORM_CLAIM, d.headline)
        assertTrue(d.laterTransportIgnored)
    }

    @Test fun rescueClaimIsProvisionalAndPlatformClaimOutranksIt() {
        val a = Status.derive(req(ev(StepKind.PLATFORM_RECEIPT, Carrier.NETWORK, t0), ev(StepKind.RESCUE_CLAIM, Carrier.NEARBY, t0 + 5)), t0 + 10)
        assertEquals(Headline.RESCUE_CLAIM, a.headline)
        assertEquals(Authority.FIELD, a.source!!.kind.authority)
        assertFalse(a.terminal)
        val b = Status.derive(req(ev(StepKind.RESCUE_CLAIM, Carrier.NEARBY, t0 + 5), ev(StepKind.PLATFORM_CLAIM, Carrier.NETWORK, t0 + 6)), t0 + 10)
        assertEquals(Headline.PLATFORM_CLAIM, b.headline)
    }

    @Test fun partialHelpKeepsTheRequestOpen() {
        val d = Status.derive(req(ev(StepKind.PARTIAL_HELP, Carrier.NETWORK, t0 + 5)), t0 + 10)
        assertEquals(Headline.PARTIAL, d.headline)
        assertFalse(d.terminal)
    }

    @Test fun withdrawalStaysRequestedUntilSignedClosure() {
        val pending = Status.derive(req(ev(StepKind.PLATFORM_RECEIPT, Carrier.NETWORK, t0), withdrawal = t0 + 20), t0 + 30)
        assertTrue(pending.withdrawalPending)
        assertFalse(pending.terminal)
        val closed = Status.derive(
            req(ev(StepKind.PLATFORM_RECEIPT, Carrier.NETWORK, t0), ev(StepKind.WITHDRAWAL_CLOSED, Carrier.NETWORK, t0 + 40), withdrawal = t0 + 20),
            t0 + 50,
        )
        assertEquals(Headline.WITHDRAWN, closed.headline)
        assertTrue(closed.terminal)
        assertFalse(closed.withdrawalPending)
    }

    @Test fun verifiedClosureIsTerminalEvenIfLaterStepsArrive() {
        val d = Status.derive(req(ev(StepKind.VERIFIED_CLOSED, Carrier.NETWORK, t0 + 5), ev(StepKind.GATEWAY_RECEIPT, Carrier.NEARBY, t0 + 9)), t0 + 20)
        assertEquals(Headline.CLOSED, d.headline)
        assertTrue(d.terminal)
    }

    @Test fun noRouteAndExpiry() {
        val only = req(ev(StepKind.CREATED, Carrier.LOCAL, t0))
        assertEquals(Headline.NO_ROUTE, Status.derive(only, t0 + 1000, anyPathAvailable = false).headline)
        assertEquals(Headline.EXPIRED, Status.derive(only, t0 + 86_400_001L).headline)
    }

    @Test fun platformOutcomeSurvivesTheForwardingTimeEnding() {
        val d = Status.derive(req(ev(StepKind.PLATFORM_RECEIPT, Carrier.NETWORK, t0 + 5)), t0 + 90_000_000L)
        assertEquals(Headline.PLATFORM, d.headline)
    }

    @Test fun refIsStableAndReadable() {
        assertEquals("7F3A-C1B2", Status.refOf("7f3ac1b2-0000"))
        assertEquals(Status.refOf("abc"), Status.refOf("abc"))
    }
}
