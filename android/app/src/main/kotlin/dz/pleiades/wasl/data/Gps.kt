package dz.pleiades.wasl.data

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationManager
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import androidx.core.util.Consumer

object Gps {
    const val TIMEOUT_MS = 20_000L

    /** One fix or null. Null covers: provider off, no fix within the timeout, permission revoked mid-way. The caller then offers a landmark or "unknown". */
    @SuppressLint("MissingPermission")
    fun once(c: Context, onResult: (Location?) -> Unit) {
        val lm = c.getSystemService(LocationManager::class.java)
        val provider = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER).firstOrNull { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        if (provider == null) { onResult(null); return }
        val signal = CancellationSignal()
        var done = false
        val main = Handler(Looper.getMainLooper())
        fun finish(l: Location?) { if (!done) { done = true; main.post { onResult(l) } } }
        main.postDelayed({ if (!done) { signal.cancel(); finish(null) } }, TIMEOUT_MS)
        runCatching {
            LocationManagerCompat.getCurrentLocation(lm, provider, signal, ContextCompat.getMainExecutor(c), Consumer { finish(it) })
        }.onFailure { finish(null) }
    }
}
