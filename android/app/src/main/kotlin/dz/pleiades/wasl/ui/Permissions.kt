package dz.pleiades.wasl.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberUpdatedState

/** Asks for a group of permissions and reports whether every one was granted. A denial leaves the caller's data untouched. */
@Composable
fun rememberPermissionRequest(permissions: List<String>, onResult: (granted: Boolean) -> Unit): () -> Unit {
    val cb = rememberUpdatedState(onResult)
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { r ->
        cb.value(permissions.all { r[it] == true })
    }
    return { launcher.launch(permissions.toTypedArray()) }
}

fun openAppSettings(c: Context) {
    c.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", c.packageName, null)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

/** Opens the dialer with the number filled in. Nothing is dialled until the person presses call. */
fun dial(c: Context, number: String) {
    c.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$number")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}
