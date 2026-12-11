package dz.pleiades.wasl.data

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationManager
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import androidx.core.util.Consumer

object Gps {
    const val TIMEOUT_MS = 20_000L
    private const val MAX_SOS_FIX_AGE_NS = 120_000_000_000L

    @SuppressLint("MissingPermission")
    fun recent(c: Context): Location? {
        val lm = c.getSystemService(LocationManager::class.java) ?: return null
        val now = SystemClock.elapsedRealtimeNanos()
        return listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .mapNotNull { provider ->
                runCatching { if (lm.isProviderEnabled(provider)) lm.getLastKnownLocation(provider) else null }.getOrNull()
            }
            .filter { now - it.elapsedRealtimeNanos in 0..MAX_SOS_FIX_AGE_NS }
            .maxByOrNull { it.elapsedRealtimeNanos }
    }

    /** One fix or null. Null covers: provider off, no fix within the timeout, permission revoked mid-way. The caller then offers a landmark or "unknown". */
    @SuppressLint("MissingPermission")
    fun once(c: Context, onResult: (Location?) -> Unit): () -> Unit {
        val lm = c.getSystemService(LocationManager::class.java)
        val provider = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER).firstOrNull { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        if (provider == null) { onResult(null); return {} }
        val signal = CancellationSignal()
        var done = false
        val main = Handler(Looper.getMainLooper())
        lateinit var timeout: Runnable
        fun finish(l: Location?) {
            if (done) return
            done = true
            main.removeCallbacks(timeout)
            main.post { if (!signal.isCanceled) onResult(l) }
        }
        timeout = Runnable {
            if (!done) { signal.cancel(); done = true; onResult(null) }
        }
        main.postDelayed(timeout, TIMEOUT_MS)
        runCatching {
            LocationManagerCompat.getCurrentLocation(lm, provider, signal, ContextCompat.getMainExecutor(c), Consumer { finish(it) })
        }.onFailure { finish(null) }
        return {
            done = true
            main.removeCallbacks(timeout)
            signal.cancel()
        }
    }
}
