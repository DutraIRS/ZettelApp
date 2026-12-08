package com.dutrairs.zettelapp.core

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import java.net.Inet4Address
import java.net.InetAddress

/**
 * A device announcing ZettelApp's sync service: where to reach it, its name, whether it keeps
 * this vault ([joined]) and whether its pairing screen is open ([pairing]).
 */
data class WifiReach(
    val device: String,
    val host: String,
    val port: Int,
    val name: String,
    val joined: Boolean,
    val pairing: Boolean,
)

/**
 * Finds the devices that sync over Wi-Fi and announces this one, with Android's own service
 * discovery: the core's zeroconf can't open multicast sockets inside an app. The service is
 * the desktop's (zettelapp/core/wifi_sync.py): the instance is "<vault ref>-<device[:8]>",
 * and its TXT record holds device, name, v and, while the pairing screen is open, pair=1.
 * Every callback lands on the main thread; [onReach] gets every device seen, by device id.
 */
class WifiDiscovery(context: Context, private val onReach: (Map<String, WifiReach>) -> Unit) {
    private val nsd = context.getSystemService(NsdManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private var ref = ""
    private var device = ""
    private var name = ""
    private var port = 0
    private var pairing = false
    private var registration: NsdManager.RegistrationListener? = null
    private var discovery: NsdManager.DiscoveryListener? = null
    private val found = mutableMapOf<String, NsdServiceInfo>() // service name -> as discovered
    private val seen = mutableMapOf<String, WifiReach>() // service name -> resolved
    private val queue = ArrayDeque<NsdServiceInfo>()
    private var resolving = false

    fun start(ref: String, device: String, name: String, port: Int) {
        stop()
        this.ref = ref
        this.device = device
        this.name = name
        this.port = port
        register()
        browse()
    }

    /** Say whether the pairing screen is open: devices of other vaults then list this one. */
    fun setPairing(on: Boolean) {
        if (on == pairing) return
        pairing = on
        if (registration != null) {
            unregister()
            register()
        }
    }

    /**
     * Resolve every discovered service again. Android says nothing when a service only
     * changes its TXT record, as the desktop's does when its pairing dialog opens.
     */
    fun rescan() {
        found.values.forEach { if (it !in queue) queue.add(it) }
        next()
    }

    fun stop() {
        unregister()
        discovery?.let { runCatching { nsd.stopServiceDiscovery(it) } }
        discovery = null
        found.clear()
        seen.clear()
        queue.clear()
        publish()
    }

    private fun register() {
        val info = NsdServiceInfo().apply {
            serviceName = "$ref-${device.take(8)}"
            serviceType = TYPE
            setPort(this@WifiDiscovery.port)
            setAttribute("device", device)
            setAttribute("name", name)
            setAttribute("v", "1")
            if (pairing) setAttribute("pair", "1")
        }
        val listener = object : NsdManager.RegistrationListener {
            override fun onServiceRegistered(info: NsdServiceInfo) = Unit
            override fun onServiceUnregistered(info: NsdServiceInfo) = Unit
            override fun onRegistrationFailed(info: NsdServiceInfo, code: Int) {
                Log.w(TAG, "Announcing the vault failed ($code)")
            }
            override fun onUnregistrationFailed(info: NsdServiceInfo, code: Int) = Unit
        }
        registration = listener
        runCatching { nsd.registerService(info, NsdManager.PROTOCOL_DNS_SD, listener) }
            .onFailure { Log.w(TAG, "Announcing the vault failed", it) }
    }

    private fun unregister() {
        registration?.let { runCatching { nsd.unregisterService(it) } }
        registration = null
    }

    private fun browse() {
        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(type: String) = Unit
            override fun onDiscoveryStopped(type: String) = Unit
            override fun onStartDiscoveryFailed(type: String, code: Int) {
                Log.w(TAG, "Looking for devices failed ($code)")
            }
            override fun onStopDiscoveryFailed(type: String, code: Int) = Unit
            override fun onServiceFound(info: NsdServiceInfo) {
                main.post {
                    found[info.serviceName] = info
                    queue.add(info)
                    next()
                }
            }
            override fun onServiceLost(info: NsdServiceInfo) {
                main.post {
                    found.remove(info.serviceName)
                    if (seen.remove(info.serviceName) != null) publish()
                }
            }
        }
        discovery = listener
        runCatching { nsd.discoverServices(TYPE, NsdManager.PROTOCOL_DNS_SD, listener) }
            .onFailure { Log.w(TAG, "Looking for devices failed", it) }
    }

    /** Resolve one service at a time: older Androids refuse a second while one runs. */
    @Suppress("DEPRECATION") // resolveService: its replacement needs API 34
    private fun next() {
        if (resolving) return
        val info = queue.removeFirstOrNull() ?: return
        resolving = true
        val listener = object : NsdManager.ResolveListener {
            override fun onResolveFailed(info: NsdServiceInfo, code: Int) {
                main.post {
                    resolving = false
                    next()
                }
            }
            override fun onServiceResolved(info: NsdServiceInfo) {
                main.post {
                    resolving = false
                    take(info)
                    next()
                }
            }
        }
        runCatching { nsd.resolveService(info, listener) }.onFailure {
            resolving = false
            main.post { next() }
        }
    }

    private fun take(info: NsdServiceInfo) {
        fun text(key: String) = info.attributes[key]?.toString(Charsets.UTF_8).orEmpty()
        val other = text("device")
        if (other.isEmpty() || other == device || info.serviceName !in found) return
        val host = address(info) ?: return
        seen[info.serviceName] = WifiReach(
            device = other,
            host = host,
            port = info.port,
            name = text("name").take(60),
            joined = info.serviceName.startsWith("$ref-"),
            pairing = text("pair") == "1",
        )
        publish()
    }

    /** An IPv4 address when there is one: a link-local IPv6 one needs its interface named. */
    @Suppress("DEPRECATION") // NsdServiceInfo.host: hostAddresses needs API 34
    private fun address(info: NsdServiceInfo): String? {
        val all: List<InetAddress> = if (Build.VERSION.SDK_INT >= 34) info.hostAddresses else listOfNotNull(info.host)
        return (all.firstOrNull { it is Inet4Address } ?: all.firstOrNull())?.hostAddress
    }

    private fun publish() {
        onReach(seen.values.associateBy { it.device })
    }

    private companion object {
        const val TYPE = "_zettelapp-sync._tcp"
        const val TAG = "ZettelApp"
    }
}
