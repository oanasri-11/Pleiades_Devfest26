package dz.pleiades.wasl.data

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.provider.Settings as AndroidSettings
import android.telephony.TelephonyManager
import androidx.core.content.ContextCompat
import dz.pleiades.wasl.model.Env

/** Reads link state only. It holds no policy: the layer selector decides what to do with it. */
object DeviceEnv {
    fun nearbyPermissions(): List<String> = buildList {
        if (Build.VERSION.SDK_INT >= 31) {
            add(Manifest.permission.BLUETOOTH_SCAN); add(Manifest.permission.BLUETOOTH_ADVERTISE); add(Manifest.permission.BLUETOOTH_CONNECT)
        } else add(Manifest.permission.ACCESS_FINE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.NEARBY_WIFI_DEVICES)
    }

    fun smsPermissions() = listOf(Manifest.permission.SEND_SMS, Manifest.permission.RECEIVE_SMS)
    fun locationPermissions() = listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)

    fun has(c: Context, p: String) = ContextCompat.checkSelfPermission(c, p) == PackageManager.PERMISSION_GRANTED
    fun hasAll(c: Context, ps: List<String>) = ps.all { has(c, it) }
    fun hasLocation(c: Context) = locationPermissions().any { has(c, it) }

    fun networkUp(c: Context): Boolean {
        val cm = c.getSystemService(ConnectivityManager::class.java) ?: return false
        val caps = cm.getNetworkCapabilities(cm.activeNetwork ?: return false) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }

    /** A phone in airplane mode, or without a usable SIM, has no cellular layer. Emergency-only states are not detected here. */
    fun cellularUp(c: Context): Boolean {
        val airplane = AndroidSettings.Global.getInt(c.contentResolver, AndroidSettings.Global.AIRPLANE_MODE_ON, 0) != 0
        if (airplane) return false
        val tm = c.getSystemService(TelephonyManager::class.java) ?: return false
        return tm.simState == TelephonyManager.SIM_STATE_READY
    }

    fun read(c: Context) = Env(
        network = networkUp(c),
        cellular = cellularUp(c),
        smsPermission = hasAll(c, smsPermissions()),
        nearbyPermission = hasAll(c, nearbyPermissions()),
    )
}
