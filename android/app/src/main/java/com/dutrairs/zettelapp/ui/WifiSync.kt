package com.dutrairs.zettelapp.ui

import android.os.Build
import android.provider.Settings
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.viewModelScope
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.WifiCode
import com.dutrairs.zettelapp.core.WifiDiscovery
import com.dutrairs.zettelapp.core.WifiOffer
import com.dutrairs.zettelapp.core.WifiPaired
import com.dutrairs.zettelapp.core.WifiPeer
import com.dutrairs.zettelapp.core.WifiReach
import com.dutrairs.zettelapp.core.WifiRound
import com.dutrairs.zettelapp.core.WifiStarted
import com.dutrairs.zettelapp.core.WifiStatus
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** A paired device keeps another vault: joining it is the user's choice (merge or replace). */
data class WifiJoinOffer(val device: String, val host: String, val port: Int, val name: String, val notes: Int, val ownNotes: Int)

/**
 * Sync over Wi-Fi while the app runs: the core serves this vault's logs to paired devices,
 * [WifiDiscovery] announces it and finds the others, and rounds run when a paired device
 * comes into reach, shortly after an edit, and when the user taps a device — at the address
 * it was last reached at if discovery does not list it (some networks block it).
 */
class WifiSync(private val vm: AppViewModel) {
    var enabled by mutableStateOf(false)
        private set
    var reach by mutableStateOf<Map<String, WifiReach>>(emptyMap())
        private set
    var peers by mutableStateOf<List<WifiPeer>>(emptyList())
        private set
    var code by mutableStateOf("")
        private set
    /** The device a round runs with right now, or null. */
    var syncing by mutableStateOf<String?>(null)
        private set
    var status by mutableStateOf("")
        private set
    var offer by mutableStateOf<WifiJoinOffer?>(null)
        private set

    /** The core serves this vault (it started, and is not off). */
    var running by mutableStateOf(false)
        private set

    private var discovery: WifiDiscovery? = null
    private var started: WifiStarted? = null
        set(value) {
            field = value
            running = value != null
        }
    private var paused = false
    private var pairingOn = false // the pairing screen is open
    private val lock = Mutex()
    private var greeted = setOf<String>() // paired devices synced with since they came into reach
    private var afterEdit: Job? = null

    val name: String
        get() = runCatching { Settings.Global.getString(vm.getApplication<android.app.Application>().contentResolver, Settings.Global.DEVICE_NAME) }
            .getOrNull()?.takeIf { it.isNotBlank() } ?: Build.MODEL

    /** The setting was read at start-up. */
    suspend fun restore(on: Boolean) {
        enabled = on
        if (on) start()
    }

    fun setEnabled(on: Boolean) = vm.launchCore {
        Core.call<Ok>("put_setting", "key" to Keys.WIFI, "value" to on)
        enabled = on
        if (on) start() else stop()
    }

    private suspend fun start() {
        Core.onWifiRound { vm.viewModelScope.launch { answerRound() } }
        val now: WifiStarted = Core.call("wifi_start", "name" to name)
        announce(now)
        refresh()
    }

    private fun announce(now: WifiStarted) {
        started = now
        val finder = discovery ?: WifiDiscovery(vm.getApplication<android.app.Application>()) { reachChanged(it) }.also { discovery = it }
        if (!paused) finder.start(now.ref, now.device, name, now.port)
    }

    private fun stop() {
        discovery?.stop()
        started = null
        reach = emptyMap()
        vm.viewModelScope.launch { runCatching { Core.call<Ok>("wifi_stop") } }
    }

    /** The app went to the background: a round for the last edits, then quiet on the network. */
    fun pause() {
        if (!enabled || paused) return
        paused = true
        if (afterEdit?.isActive == true) {
            afterEdit?.cancel()
            syncAll()
        }
        discovery?.stop()
        reach = emptyMap()
    }

    fun resume() {
        if (!paused) return
        paused = false
        started?.let { discovery?.start(it.ref, it.device, name, it.port) }
    }

    private fun reachChanged(now: Map<String, WifiReach>) {
        reach = now
        val paired = peers.map { it.device }.toSet()
        val here = now.values.filter { it.joined && it.device in paired }.map { it.device }.toSet()
        syncEach(here - greeted)
        greeted = here
    }

    /** A note was saved: a round with the devices in reach shortly after the typing stops. */
    fun noteSaved() {
        if (!enabled || started == null) return
        afterEdit?.cancel()
        afterEdit = vm.viewModelScope.launch {
            delay(15_000)
            syncAll()
        }
    }

    private fun syncAll() {
        val paired = peers.map { it.device }.toSet()
        syncEach(reach.values.filter { it.joined && it.device in paired }.map { it.device })
    }

    /**
     * A round with each of [devices], one after the other. Started side by side they found
     * the lock taken and gave up, so only the first device heard of the edits.
     */
    private fun syncEach(devices: Collection<String>) {
        if (devices.isEmpty()) return
        vm.viewModelScope.launch { devices.forEach { round(it, manual = false, wait = true) } }
    }

    /** Where to reach [device]: where it announces this vault, else where it was last reached. */
    private fun target(device: String): Pair<String, Int>? =
        reach[device]?.takeIf { it.joined }?.let { it.host to it.port }
            ?: peers.firstOrNull { it.device == device && it.address.isNotEmpty() && it.port > 0 }?.let { it.address to it.port }

    /** One round with [device]. [manual] (the user tapped it) says how it went, and why not. */
    fun sync(device: String, manual: Boolean = true): Job = vm.viewModelScope.launch { round(device, manual, wait = false) }

    /** One round with [device], after the round under way when [wait], else only if none is. */
    private suspend fun round(device: String, manual: Boolean, wait: Boolean) {
        val (host, port) = target(device) ?: run {
            if (manual) vm.say(tr("That device is not in reach."))
            return
        }
        if (wait) lock.lock() else if (!lock.tryLock()) return
        syncing = device
        try {
            vm.flushAll()
            Core.call<Ok>("wifi_exchange", "device" to device, "host" to host, "port" to port)
            vm.flushAll() // typed while the notes travelled: saved before theirs is weighed
            val done: WifiRound = Core.call("wifi_merge")
            if (done.imported > 0) vm.reloadOpenNotes()
            val who = done.name.ifBlank { peers.firstOrNull { it.device == device }?.name ?: device.take(8) }
            var text = tr(
                "Synced with {name}: {exported} notes sent, {imported} notes brought in.",
                "name" to who, "exported" to done.exported, "imported" to done.imported,
            )
            if (done.conflicts > 0) {
                text += " " + trn(
                    "{n} replaced an edit made here: see Activity ▸ Conflicts.",
                    "{n} replaced edits made here: see Activity ▸ Conflicts.",
                    done.conflicts,
                )
            }
            val time = LocalTime.now().format(DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT))
            status = tr("Last synced at {time}", "time" to time) + " · " + text
            if (manual || done.imported > 0 || done.conflicts > 0) vm.say(text)
        } catch (e: CoreException) {
            status = e.message ?: ""
            if (manual) vm.say(status)
        } finally {
            syncing = null
            lock.unlock()
            refresh()
        }
    }

    /** A paired device syncs with this phone: it gets the last edits, and what it brings is merged. */
    private suspend fun answerRound() {
        vm.flushAll()
        val done: WifiRound = runCatching { Core.call<WifiRound>("wifi_merge_logs") }.getOrNull() ?: return
        if (done.imported > 0) vm.reloadOpenNotes()
        if (done.conflicts > 0) {
            vm.say(
                trn(
                    "{n} replaced an edit made here: see Activity ▸ Conflicts.",
                    "{n} replaced edits made here: see Activity ▸ Conflicts.",
                    done.conflicts,
                ),
            )
        }
    }

    /** The paired devices, the code on screen, and the pairings made from the other side. */
    suspend fun refresh() {
        val now: WifiStatus = runCatching { Core.call<WifiStatus>("wifi_status") }.getOrNull() ?: return
        peers = now.peers
        code = now.code
        now.paired.forEach { paired(it) }
    }

    private suspend fun paired(done: WifiPaired) {
        vm.say(tr("Paired with {name}.", "name" to done.name.ifBlank { done.device.take(8) }))
        if (!done.otherVault) {
            sync(done.device, manual = false)
            return
        }
        if (!done.offer) return // the other phone is asked to join this one's vault
        val where = reach[done.device]?.let { it.host to it.port } ?: target(done.device) ?: return
        offerJoin(done.device, where.first, where.second, done.name)
    }

    /** The pairing screen is open (show a code, and be listed by devices of other vaults) or closed. */
    fun pairing(on: Boolean) = vm.launchCore {
        pairingOn = on
        if (started == null) return@launchCore
        armPairing()
    }

    private suspend fun armPairing() {
        val shown: WifiCode = Core.call("wifi_pairing", "on" to pairingOn)
        code = shown.code
        discovery?.setPairing(pairingOn)
    }

    fun newCode() = pairing(true)

    /** While the pairing screen is open: look again (new pairings, devices whose dialog opened). */
    suspend fun poll() {
        refresh()
        discovery?.rescan()
    }

    /** Pair with a device in reach, or at an address typed by hand, through the code it shows. */
    fun pair(host: String, port: Int, typed: String) = vm.launchCore {
        val done: WifiPaired = Core.call("wifi_pair", "host" to host, "port" to port, "code" to typed)
        refresh()
        vm.say(tr("Paired with {name}.", "name" to done.name.ifBlank { done.device.take(8) }))
        if (done.otherVault) offerJoin(done.device, host, port, done.name) else sync(done.device, manual = true)
    }

    private suspend fun offerJoin(device: String, host: String, port: Int, name: String) {
        try {
            val counts: WifiOffer = Core.call("wifi_offer", "device" to device, "host" to host, "port" to port)
            offer = WifiJoinOffer(device, host, port, name.ifBlank { device.take(8) }, counts.notes, counts.ownNotes)
        } catch (e: CoreException) {
            vm.say(e.message ?: "")
        }
    }

    /** The answer to [offer]: "merge", "replace" (after a backup) or "later". */
    fun answerOffer(choice: String) {
        val asked = offer ?: return
        offer = null
        if (choice == "later") return
        vm.viewModelScope.launch {
            lock.lock()
            syncing = asked.device
            try {
                vm.flushAll()
                val done: WifiRound = Core.call(
                    "wifi_join", "device" to asked.device, "host" to asked.host, "port" to asked.port,
                    "replace" to (choice == "replace"),
                )
                announce(WifiStarted(done.port, done.device, done.ref)) // the vault has a new id
                if (pairingOn) armPairing() // the server restarted without a code
                vm.reloadOpenNotes()
                val text = tr(
                    "Joined the vault of {name}: {imported} notes brought in.",
                    "name" to asked.name, "imported" to done.imported,
                )
                status = text
                vm.say(text)
            } catch (e: CoreException) {
                vm.say(e.message ?: "")
            } finally {
                syncing = null
                lock.unlock()
                refresh()
            }
        }
    }

    fun forget(device: String) = vm.launchCore {
        Core.call<Ok>("wifi_forget", "device" to device)
        refresh()
    }

    fun close() {
        discovery?.stop()
    }

    /** Another vault is opening: the core closed this one's server; the start begins again. */
    fun vaultClosed() {
        discovery?.stop()
        started = null
        reach = emptyMap()
        greeted = emptySet()
    }
}
