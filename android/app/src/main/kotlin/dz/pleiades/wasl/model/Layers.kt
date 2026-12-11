package dz.pleiades.wasl.model

enum class Layer { NETWORK, SMS, MESH }

enum class Block {
    /** Eligible. */
    NONE,
    NO_NETWORK,
    NO_CELLULAR, NO_CONSENT, NO_INGRESS_NUMBER, NO_SMS_PERMISSION,
    RELAY_OFF, RELAY_PAUSED, NO_NEARBY_PERMISSION,
}

data class Env(
    val network: Boolean,
    val cellular: Boolean,
    val smsPermission: Boolean,
    val nearbyPermission: Boolean,
)

data class LayerState(val layer: Layer, val block: Block) {
    val eligible get() = block == Block.NONE
}

/** What the delivery plan means for the request being sent. */
data class Plan(
    val layers: List<LayerState>,
    /** Layers to try right now. For a life-threatening request that is every eligible layer at once. */
    val sendNow: List<Layer>,
    /** Layers kept for escalation when no verified confirmation arrives in time. */
    val escalateTo: List<Layer>,
) {
    val anyEligible get() = layers.any { it.eligible }
}

object LayerSelector {
    /**
     * The ladder is direct network, then SMS to the ingress phone, with the mesh armed alongside while relay mode is on.
     * Being available is not being delivered: the caller escalates when no verified confirmation comes back.
     */
    fun plan(s: Settings, env: Env, urgency: Urgency): Plan {
        val network = LayerState(Layer.NETWORK, if (env.network) Block.NONE else Block.NO_NETWORK)
        val sms = LayerState(
            Layer.SMS,
            when {
                !s.smsConsent -> Block.NO_CONSENT
                s.ingressNumber.isBlank() -> Block.NO_INGRESS_NUMBER
                !env.smsPermission -> Block.NO_SMS_PERMISSION
                !env.cellular -> Block.NO_CELLULAR
                else -> Block.NONE
            },
        )
        val mesh = LayerState(
            Layer.MESH,
            when {
                !s.relayOn -> Block.RELAY_OFF
                !env.nearbyPermission -> Block.NO_NEARBY_PERMISSION
                s.relayPaused -> Block.RELAY_PAUSED
                else -> Block.NONE
            },
        )
        val all = listOf(network, sms, mesh)
        val eligible = all.filter { it.eligible }.map { it.layer }
        // The mesh is armed in the background whenever relay mode is on, so it is always part of "now".
        val now = if (urgency == Urgency.LIFE_THREATENING) eligible
        else buildList {
            eligible.firstOrNull { it != Layer.MESH }?.let { add(it) }
            if (Layer.MESH in eligible) add(Layer.MESH)
        }
        return Plan(all, now, eligible - now.toSet())
    }
}
