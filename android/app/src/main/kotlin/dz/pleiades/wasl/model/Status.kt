package dz.pleiades.wasl.model

/** The one-line truth shown at the top of a request. Mapped to wording and tone in the UI. */
enum class Headline {
    STORED, NEARBY, SMS_HANDED, SMS_REPORT, GATEWAY, PLATFORM, RESCUE_CLAIM,
    PLATFORM_CLAIM, IN_PROGRESS, PARTIAL, CLOSED, WITHDRAWN, NO_ROUTE, EXPIRED,
}

data class Derived(
    val headline: Headline,
    /** The step the headline comes from, with its carrier and time. */
    val source: StepEvent?,
    val withdrawalPending: Boolean,
    /** A request that is not terminal is still open for the person even after partial help. */
    val terminal: Boolean,
    /** True when the newest step is only a transport step although a stronger one exists. Used to explain ordering. */
    val laterTransportIgnored: Boolean,
)

object Status {
    /**
     * Rules from the UX flow:
     *  - the strongest step wins, regardless of arrival order;
     *  - an operator delivery report never counts as a platform receipt (different [StepKind]);
     *  - a withdrawal stays "requested" until a signed closure arrives;
     *  - with only the local step, no forwarding path and no time left, the answer is "no route" or "expired".
     */
    fun derive(r: SosRequest, now: Long, anyPathAvailable: Boolean = true): Derived {
        val strongest = r.events.maxWithOrNull(compareBy<StepEvent> { it.kind.rank }.thenBy { it.at })
        val newest = r.events.maxByOrNull { it.at }
        val closed = r.events.firstOrNull { it.kind == StepKind.VERIFIED_CLOSED || it.kind == StepKind.WITHDRAWAL_CLOSED }
        val ignored = strongest != null && newest != null &&
            newest.kind.authority == Authority.TRANSPORT && strongest.kind.rank > newest.kind.rank

        if (closed != null) {
            val h = if (closed.kind == StepKind.WITHDRAWAL_CLOSED) Headline.WITHDRAWN else Headline.CLOSED
            return Derived(h, closed, withdrawalPending = false, terminal = true, laterTransportIgnored = ignored)
        }
        val pending = r.withdrawalRequestedAt != null
        val expired = now > r.createdAt + r.ttlSeconds * 1000
        val reachedSomeone = strongest != null && strongest.kind.rank >= StepKind.NEARBY_CUSTODY.rank
        val headline = when (strongest?.kind) {
            null, StepKind.CREATED ->
                if (expired) Headline.EXPIRED else if (!anyPathAvailable) Headline.NO_ROUTE else Headline.STORED
            StepKind.NEARBY_CUSTODY -> if (expired) Headline.EXPIRED else Headline.NEARBY
            StepKind.SMS_SENT -> if (expired) Headline.EXPIRED else Headline.SMS_HANDED
            StepKind.SMS_DELIVERY_REPORT -> if (expired) Headline.EXPIRED else Headline.SMS_REPORT
            StepKind.GATEWAY_RECEIPT -> Headline.GATEWAY
            StepKind.PLATFORM_RECEIPT -> Headline.PLATFORM
            StepKind.RESCUE_CLAIM -> Headline.RESCUE_CLAIM
            StepKind.PLATFORM_CLAIM -> Headline.PLATFORM_CLAIM
            StepKind.IN_PROGRESS -> Headline.IN_PROGRESS
            StepKind.PARTIAL_HELP -> Headline.PARTIAL
            else -> Headline.STORED
        }
        return Derived(headline, strongest, pending, terminal = false, laterTransportIgnored = ignored && reachedSomeone)
    }

    /** Deterministic short reference such as "7F3A-C1B2"; derived from the id so it never changes. */
    fun refOf(id: String): String {
        val h = id.filter { it.isLetterOrDigit() }.uppercase().padEnd(8, '0')
        return h.substring(0, 4) + "-" + h.substring(4, 8)
    }
}
