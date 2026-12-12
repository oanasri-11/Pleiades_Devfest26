package dz.pleiades.wasl.mesh

import android.annotation.SuppressLint
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.ParcelUuid
import dz.pleiades.wasl.data.DeviceEnv
import kotlin.random.Random

interface PeerLink {
    val address: String
    val role: String           // "central" (we connected) or "peripheral" (they connected)
    val mtu: Int
    fun send(frag: ByteArray)  // queued; written one at a time
    fun close()
}

interface MeshHost {
    fun onLinkReady(link: PeerLink)
    fun onFragment(link: PeerLink, data: ByteArray)
    fun onLinkClosed(link: PeerLink, reason: String)
    fun onStatus(msg: String)
    fun onPeers(discovered: Map<String, Long>, connected: String?)
}

enum class BleAvail { OK, NO_BLE, NO_PERMISSION, BLUETOOTH_OFF, NO_ADVERTISER }

/**
 * Native BLE GATT mesh transport (no Play Services). Each phone is simultaneously:
 *  - GATT server with service WASL (RX: write, TX: notify) + advertiser, and
 *  - scanner + GATT client.
 * One active connection at a time. All state is touched on the main thread only.
 * Duplicate connections are avoided by a deterministic rule: the phone with the lower random alias initiates;
 * the other side only initiates after a grace period if it never got connected to.
 */
@SuppressLint("MissingPermission")
private const val MAX_MTU = 247

class BleMesh(private val ctx: Context, private val cfg: MeshConfig, private val alias: ByteArray, private val host: MeshHost) {
    private val main = Handler(Looper.getMainLooper())
    private val mgr = ctx.getSystemService(BluetoothManager::class.java)
    private val adapter: BluetoothAdapter? get() = mgr?.adapter
    private var server: BluetoothGattServer? = null
    private var scanner: BluetoothLeScanner? = null
    private var advertiser: BluetoothLeAdvertiser? = null
    private var running = false
    private var active: Conn? = null
    private val discovered = LinkedHashMap<String, Long>()
    private val firstSeen = HashMap<String, Long>()
    private val cooldownUntil = HashMap<String, Long>()
    private val failures = HashMap<String, Int>()
    private var pendingJitter = false

    fun availability(): BleAvail {
        if (!ctx.packageManager.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE)) return BleAvail.NO_BLE
        if (!DeviceEnv.hasAll(ctx, DeviceEnv.nearbyPermissions().filter { it != "android.permission.NEARBY_WIFI_DEVICES" })) return BleAvail.NO_PERMISSION
        val a = adapter ?: return BleAvail.NO_BLE
        if (!a.isEnabled) return BleAvail.BLUETOOTH_OFF
        if (!a.isMultipleAdvertisementSupported || a.bluetoothLeAdvertiser == null) return BleAvail.NO_ADVERTISER
        return BleAvail.OK
    }

    fun start(): BleAvail {
        val av = availability()
        if (av != BleAvail.OK || running) return av
        running = true
        val srv = mgr.openGattServer(ctx, serverCb)
        if (srv == null) { running = false; host.onStatus("openGattServer failed"); return BleAvail.NO_BLE }
        server = srv
        val svc = BluetoothGattService(Wasl.SERVICE_UUID, BluetoothGattService.SERVICE_TYPE_PRIMARY)
        svc.addCharacteristic(BluetoothGattCharacteristic(Wasl.RX_UUID, BluetoothGattCharacteristic.PROPERTY_WRITE, BluetoothGattCharacteristic.PERMISSION_WRITE))
        val tx = BluetoothGattCharacteristic(Wasl.TX_UUID, BluetoothGattCharacteristic.PROPERTY_NOTIFY, 0)
        tx.addDescriptor(BluetoothGattDescriptor(Wasl.CCCD_UUID, BluetoothGattDescriptor.PERMISSION_READ or BluetoothGattDescriptor.PERMISSION_WRITE))
        svc.addCharacteristic(tx)
        srv.addService(svc)   // advertising + scanning start in onServiceAdded
        return BleAvail.OK
    }

    fun stop() {
        running = false
        runCatching { scanner?.stopScan(scanCb) }; runCatching { advertiser?.stopAdvertising(advCb) }
        active?.let { it.closeNow("stopped") }
        runCatching { server?.close() }
        server = null; scanner = null; advertiser = null; active = null
        main.removeCallbacksAndMessages(null)
        host.onPeers(discovered, null)
    }

    private fun startRadio() {
        val a = adapter ?: return
        advertiser = a.bluetoothLeAdvertiser
        val settings = AdvertiseSettings.Builder().setAdvertiseMode(AdvertiseSettings.ADVERTISE_MODE_BALANCED)
            .setConnectable(true).setTimeout(0).setTxPowerLevel(AdvertiseSettings.ADVERTISE_TX_POWER_MEDIUM).build()
        val data = AdvertiseData.Builder().setIncludeDeviceName(false).addServiceUuid(ParcelUuid(Wasl.SERVICE_UUID)).build()
        val scanResp = AdvertiseData.Builder().setIncludeDeviceName(false).addManufacturerData(Wasl.MANUFACTURER_ID, alias).build()
        advertiser?.startAdvertising(settings, data, scanResp, advCb)
        scanner = a.bluetoothLeScanner
        val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(Wasl.SERVICE_UUID)).build()
        scanner?.startScan(listOf(filter), ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), scanCb)
        host.onStatus("advertising + scanning")
    }

    private val advCb = object : AdvertiseCallback() {
        override fun onStartFailure(errorCode: Int) { main.post { host.onStatus("advertise failed: $errorCode") } }
    }

    private val scanCb = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, r: ScanResult) { main.post { onPeerSeen(r) } }
        override fun onScanFailed(errorCode: Int) { main.post { host.onStatus("scan failed: $errorCode") } }
    }

    // ---- discovery and connection policy ----
    private fun onPeerSeen(r: ScanResult) {
        if (!running) return
        val addr = r.device.address; val now = System.currentTimeMillis()
        discovered[addr] = now; firstSeen.putIfAbsent(addr, now)
        if (discovered.size > 32) discovered.entries.minByOrNull { it.value }?.let { discovered.remove(it.key); firstSeen.remove(it.key) }
        host.onPeers(discovered, active?.address)
        if (active != null || pendingJitter) return
        if ((cooldownUntil[addr] ?: 0) > now) return
        val peerAlias = r.scanRecord?.getManufacturerSpecificData(Wasl.MANUFACTURER_ID)
        val delay: Long = when {
            peerAlias != null && peerAlias.size == 4 ->
                if (lowerThan(alias, peerAlias)) 0 else if (now - (firstSeen[addr] ?: now) > 12_000) 0 else return
            else -> Random.nextLong(0, 2000)
        }
        pendingJitter = true
        main.postDelayed({ pendingJitter = false; if (running && active == null) connectTo(r.device) }, delay)
    }

    private fun lowerThan(a: ByteArray, b: ByteArray): Boolean {
        for (i in a.indices) { val x = a[i].toInt() and 0xff; val y = b[i].toInt() and 0xff; if (x != y) return x < y }
        return false
    }

    private fun connectTo(dev: BluetoothDevice) {
        val c = ClientConn(dev); active = c
        host.onStatus("connecting ${dev.address}")
        c.gatt = dev.connectGatt(ctx, false, c.cb, BluetoothDevice.TRANSPORT_LE)
        c.armTimeout()
        host.onPeers(discovered, dev.address)
    }

    // ---- connection base: serialized send queue + lifecycle ----
    private abstract inner class Conn(override val address: String, override val role: String) : PeerLink {
        override var mtu = 23
        var ready = false
        var closed = false
        private val queue = ArrayDeque<ByteArray>()
        private var busy = false
        private val timeout = Runnable { closeNow("timeout (${if (ready) "idle" else "handshake"})") }
        fun armTimeout() { main.removeCallbacks(timeout); main.postDelayed(timeout, cfg.connectTimeoutMs) }
        fun disarmTimeout() = main.removeCallbacks(timeout)

        abstract fun write(frag: ByteArray): Boolean
        abstract fun disconnect()
        abstract fun release()

        override fun send(frag: ByteArray) { if (closed) return; queue.addLast(frag); pump() }
        /** Some phones negotiate MTU 517; a fragment must stay within the 512-byte attribute limit. */
        fun clampMtu(m: Int) = m.coerceIn(23, MAX_MTU)
        fun pump() {
            if (busy || closed) return
            val f = queue.removeFirstOrNull() ?: return
            busy = true
            val ok = try { write(f) } catch (e: Exception) { false }
            if (!ok) { busy = false; closeNow("write failed") }
        }
        fun writeDone(ok: Boolean) { busy = false; if (!ok) closeNow("write error") else pump() }

        fun becameReady() { if (ready || closed) return; ready = true; disarmTimeout(); failures.remove(address); host.onLinkReady(this) }
        fun deliver(data: ByteArray) { if (ready && !closed) host.onFragment(this, data) }

        override fun close() { if (closed) return; disconnect(); main.postDelayed({ closeNow("close") }, 1500) }
        fun closeNow(reason: String) {
            if (closed) return
            closed = true; disarmTimeout(); queue.clear()
            runCatching { release() }
            if (active === this) active = null
            val now = System.currentTimeMillis()
            if (!ready) {
                val n = (failures[address] ?: 0) + 1; failures[address] = n
                cooldownUntil[address] = now + if (n < cfg.maxReconnectAttempts) 3_000 else { failures.remove(address); cfg.peerCooldownMs }
            } else cooldownUntil[address] = now + cfg.peerCooldownMs
            host.onLinkClosed(this, reason)
            host.onPeers(discovered, null)
        }
    }

    // ---- GATT client (we connected out) ----
    private inner class ClientConn(val dev: BluetoothDevice) : Conn(dev.address, "central") {
        var gatt: BluetoothGatt? = null
        private var rx: BluetoothGattCharacteristic? = null

        override fun write(frag: ByteArray): Boolean {
            val g = gatt ?: return false; val c = rx ?: return false
            return if (Build.VERSION.SDK_INT >= 33) g.writeCharacteristic(c, frag, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) == BluetoothStatusCodes.SUCCESS
            else { @Suppress("DEPRECATION") run { c.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT; c.value = frag; g.writeCharacteristic(c) } }
        }
        override fun disconnect() { gatt?.disconnect() }
        override fun release() { gatt?.close(); gatt = null }

        val cb = object : BluetoothGattCallback() {
            override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) = main.post {
                if (closed) return@post
                if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                    if (!g.requestMtu(247)) g.discoverServices()
                } else closeNow("disconnected status=$status")
            }.let {}
            override fun onMtuChanged(g: BluetoothGatt, m: Int, status: Int) = main.post {
                if (closed) return@post
                mtu = if (status == BluetoothGatt.GATT_SUCCESS) clampMtu(m) else 23
                if (!g.discoverServices()) closeNow("discover failed")
            }.let {}
            override fun onServicesDiscovered(g: BluetoothGatt, status: Int) = main.post {
                if (closed) return@post
                val svc = g.getService(Wasl.SERVICE_UUID)
                val r = svc?.getCharacteristic(Wasl.RX_UUID); val t = svc?.getCharacteristic(Wasl.TX_UUID)
                val d = t?.getDescriptor(Wasl.CCCD_UUID)
                if (status != BluetoothGatt.GATT_SUCCESS || r == null || t == null || d == null) return@post closeNow("not a WASL peer")
                rx = r
                g.setCharacteristicNotification(t, true)
                val ok = if (Build.VERSION.SDK_INT >= 33) g.writeDescriptor(d, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) == BluetoothStatusCodes.SUCCESS
                else { @Suppress("DEPRECATION") run { d.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE; g.writeDescriptor(d) } }
                if (!ok) closeNow("subscribe failed")
            }.let {}
            override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) = main.post {
                if (closed) return@post
                if (status == BluetoothGatt.GATT_SUCCESS) becameReady() else closeNow("subscribe error $status")
            }.let {}
            override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) = main.post {
                writeDone(status == BluetoothGatt.GATT_SUCCESS)
            }.let {}
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) { main.post { deliver(value) } }
            @Deprecated("pre-33")
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
                if (Build.VERSION.SDK_INT < 33) { @Suppress("DEPRECATION") val v = c.value; if (v != null) main.post { deliver(v) } }
            }
        }
    }

    // ---- GATT server (they connected in) ----
    private inner class ServerConn(val dev: BluetoothDevice) : Conn(dev.address, "peripheral") {
        override fun write(frag: ByteArray): Boolean {
            val s = server ?: return false
            val ch = s.getService(Wasl.SERVICE_UUID)?.getCharacteristic(Wasl.TX_UUID) ?: return false
            return if (Build.VERSION.SDK_INT >= 33) s.notifyCharacteristicChanged(dev, ch, false, frag) == BluetoothStatusCodes.SUCCESS
            else { @Suppress("DEPRECATION") run { ch.value = frag; s.notifyCharacteristicChanged(dev, ch, false) } }
        }
        override fun disconnect() { server?.cancelConnection(dev) }
        override fun release() { server?.cancelConnection(dev) }
    }

    private val serverCb = object : BluetoothGattServerCallback() {
        override fun onServiceAdded(status: Int, service: BluetoothGattService) { main.post { if (running && status == BluetoothGatt.GATT_SUCCESS) startRadio() else host.onStatus("add service failed $status") } }

        override fun onConnectionStateChange(device: BluetoothDevice, status: Int, newState: Int) { main.post {
            if (newState == BluetoothProfile.STATE_CONNECTED) {
                if (active != null || !running) { server?.cancelConnection(device); return@post } // one active peer at a time
                val c = ServerConn(device); active = c; c.armTimeout(); host.onStatus("incoming ${device.address}")
                host.onPeers(discovered, device.address)
            } else (active as? ServerConn)?.takeIf { it.address == device.address }?.closeNow("peer disconnected")
        } }

        override fun onMtuChanged(device: BluetoothDevice, mtu: Int) { main.post { (active as? ServerConn)?.takeIf { it.address == device.address }?.let { it.mtu = it.clampMtu(mtu) } } }

        override fun onDescriptorWriteRequest(device: BluetoothDevice, requestId: Int, d: BluetoothGattDescriptor, prepared: Boolean, respond: Boolean, offset: Int, value: ByteArray) {
            if (respond) server?.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, offset, value)
            main.post {
                val c = active as? ServerConn ?: return@post
                if (c.address == device.address && d.uuid == Wasl.CCCD_UUID && value.contentEquals(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)) c.becameReady()
            }
        }

        override fun onCharacteristicWriteRequest(device: BluetoothDevice, requestId: Int, ch: BluetoothGattCharacteristic, prepared: Boolean, respond: Boolean, offset: Int, value: ByteArray) {
            val ok = ch.uuid == Wasl.RX_UUID && !prepared && offset == 0
            if (respond) server?.sendResponse(device, requestId, if (ok) BluetoothGatt.GATT_SUCCESS else BluetoothGatt.GATT_REQUEST_NOT_SUPPORTED, offset, null)
            if (ok) main.post { (active as? ServerConn)?.takeIf { it.address == device.address }?.deliver(value) }
        }

        override fun onNotificationSent(device: BluetoothDevice, status: Int) { main.post { (active as? ServerConn)?.takeIf { it.address == device.address }?.writeDone(status == BluetoothGatt.GATT_SUCCESS) } }
    }
}
