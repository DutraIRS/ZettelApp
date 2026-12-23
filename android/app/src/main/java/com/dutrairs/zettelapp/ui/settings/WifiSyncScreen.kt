package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CallMerge
import androidx.compose.material.icons.outlined.Devices
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.LinkOff
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.SwapHoriz
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material.icons.outlined.Wifi
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.WifiPeer
import com.dutrairs.zettelapp.core.WifiReach
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.WifiJoinOffer
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import kotlinx.coroutines.delay

/** Where a device was paired from: picked in the list (its address known) or typed by hand. */
private data class PairTarget(val name: String, val host: String?, val port: Int?)

/**
 * Sync over Wi-Fi: the switch, the paired devices (tap one to sync with it now) and pairing.
 * While the screen is open this phone shows a code and is listed by devices of other
 * vaults, so a computer can pair with it, and it pairs with one by typing that one's code.
 */
@Composable
fun WifiSyncScreen(vm: AppViewModel, onBack: () -> Unit) {
    val wifi = vm.wifi
    var pairing by remember { mutableStateOf<PairTarget?>(null) }
    if (wifi.running) {
        DisposableEffect(Unit) {
            wifi.pairing(true)
            onDispose { wifi.pairing(false) }
        }
        LaunchedEffect(Unit) {
            while (true) {
                wifi.poll()
                delay(2_000)
            }
        }
    }
    SubScreen(tr("Sync over Wi-Fi"), onBack) { padding ->
        Column(Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())) {
            Toggle(
                Icons.Outlined.Wifi,
                tr("Sync with paired devices over the local network"),
                tr("Paired devices sync by themselves when in reach; choose one to sync now."),
                wifi.enabled,
            ) { wifi.setEnabled(it) }
            if (!wifi.enabled) return@Column
            HorizontalDivider()
            SectionLabel(tr("Paired devices"))
            if (wifi.peers.isEmpty()) {
                Text(
                    tr("No paired devices yet."),
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            wifi.peers.forEach { peer -> PeerRow(vm, peer) }
            if (wifi.peers.any { it.guessable }) {
                Text(
                    tr("Pair again with the devices marked so: an older version paired them with a key that someone on the network could have worked out."),
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (wifi.status.isNotEmpty()) {
                Text(
                    wifi.status,
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            HorizontalDivider(Modifier.padding(top = 8.dp))
            SectionLabel(tr("Pair with a device"))
            Text(
                tr("On the computer, open Tools ▸ Sync over Wi-Fi. Type the code it shows here, or type this phone's code there: the two devices pair once."),
                Modifier.padding(horizontal = 16.dp),
                style = MaterialTheme.typography.bodyMedium,
            )
            CodeRow(wifi.code) { wifi.newCode() }
            val paired = wifi.peers.filterNot { it.guessable }.map { it.device }.toSet() // the others can pair again
            val nearby = wifi.reach.values.filter { (it.joined || it.pairing) && it.device !in paired }.sortedBy { it.name }
            SectionLabel(tr("Devices in reach"))
            if (nearby.isEmpty()) {
                Text(
                    tr("Looking for devices on this network…"),
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            nearby.forEach { device -> NearbyRow(device) { pairing = PairTarget(device.name.ifBlank { device.device.take(8) }, device.host, device.port) } }
            Action(Icons.Outlined.Edit, tr("Type the computer's address…"), tr("When it is not listed: the address is shown in its Sync over Wi-Fi dialog.")) {
                pairing = PairTarget("", null, null)
            }
            Spacer(Modifier.padding(bottom = 24.dp))
        }
    }
    pairing?.let { target ->
        PairDialog(target, onDismiss = { pairing = null }) { host, port, code ->
            pairing = null
            wifi.pair(host, port, code)
        }
    }
}

@Composable
private fun PeerRow(vm: AppViewModel, peer: WifiPeer) {
    val wifi = vm.wifi
    val here = wifi.reach[peer.device]?.joined == true
    var menu by remember { mutableStateOf(false) }
    ListItem(
        headlineContent = { Text(peer.name.ifBlank { peer.device.take(8) }) },
        supportingContent = {
            val state = if (here) tr("in reach") else tr("not in reach")
            Text(if (peer.guessable) state + " · " + tr("pair again") else state)
        },
        leadingContent = { Icon(Icons.Outlined.Devices, null) },
        trailingContent = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (wifi.syncing == peer.device) {
                    CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp)
                } else {
                    IconButton(onClick = { wifi.sync(peer.device) }) { Icon(Icons.Outlined.Sync, tr("Sync now")) }
                }
                IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(
                        text = { Text(tr("Forget")) },
                        leadingIcon = { Icon(Icons.Outlined.LinkOff, null) },
                        onClick = {
                            menu = false
                            wifi.forget(peer.device)
                        },
                    )
                }
            }
        },
        modifier = Modifier.clickable { wifi.sync(peer.device) },
    )
}

@Composable
private fun NearbyRow(device: WifiReach, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(device.name.ifBlank { device.device.take(8) }) },
        supportingContent = { Text(if (device.joined) tr("Keeps this vault") else tr("Ready to pair")) },
        leadingContent = { Icon(Icons.Outlined.Devices, null) },
        trailingContent = { TextButton(onClick = onClick) { Text(tr("Pair")) } },
        modifier = Modifier.clickable(onClick = onClick),
    )
}

@Composable
private fun CodeRow(code: String, onNew: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(tr("This device's code"), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(
                code.chunked(3).joinToString(" "),
                style = MaterialTheme.typography.headlineMedium,
                fontFamily = FontFamily.Monospace,
            )
        }
        IconButton(onClick = onNew) { Icon(Icons.Outlined.Refresh, tr("New code")) }
    }
}

/** The other device's code, and its address when it was typed by hand (host or host:port). */
@Composable
private fun PairDialog(target: PairTarget, onDismiss: () -> Unit, onPair: (String, Int, String) -> Unit) {
    var address by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    val byHand = target.host == null
    val parsed: Pair<String, Int>? = if (!byHand) target.host!! to target.port!! else parseAddress(address)
    val digits = code.filter(Char::isDigit)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (byHand) tr("Pair by address") else tr("Pair with {name}", "name" to target.name)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (byHand) {
                    OutlinedTextField(
                        value = address,
                        onValueChange = { address = it.trim() },
                        label = { Text(tr("Address")) },
                        placeholder = { Text("192.168.1.20:48713") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                        isError = address.isNotEmpty() && parsed == null,
                    )
                }
                OutlinedTextField(
                    value = code,
                    onValueChange = { new -> code = new.filter { it.isDigit() || it == ' ' }.take(11) },
                    label = { Text(tr("The other device's code")) },
                    placeholder = { Text("123 456 789") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                )
            }
        },
        confirmButton = {
            TextButton(onClick = { parsed?.let { onPair(it.first, it.second, digits) } }, enabled = parsed != null && digits.length == 9) {
                Text(tr("Pair"))
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** "host" or "host:port" (the desktop's usual port when none is given). */
private fun parseAddress(text: String): Pair<String, Int>? {
    if (text.isBlank()) return null
    val host = text.substringBeforeLast(':', text)
    val port = if (':' in text) text.substringAfterLast(':').toIntOrNull() ?: return null else 48713
    return if (host.isNotBlank() && port in 1..65535 && host.none { it.isWhitespace() }) host to port else null
}

/** A paired device keeps another vault: to sync with it, this phone becomes one of its devices. */
@Composable
fun WifiJoinDialog(offer: WifiJoinOffer, onAnswer: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = { onAnswer("later") },
        title = { Text(tr("Join the vault of {name}?", "name" to offer.name)) },
        text = {
            Column {
                Text(
                    trn(
                        "{name} keeps a vault with {n} note. To sync with it, this phone becomes one of its devices.",
                        "{name} keeps a vault with {n} notes. To sync with it, this phone becomes one of its devices.",
                        offer.notes,
                        "name" to offer.name,
                    ),
                )
                Text(
                    trn("This phone has {n} note of its own.", "This phone has {n} notes of its own.", offer.ownNotes),
                    modifier = Modifier.padding(top = 12.dp, bottom = 8.dp),
                )
                OfferChoice(
                    Icons.Outlined.CallMerge,
                    tr("Merge my notes into it"),
                    tr("Every device gets this phone's notes, and this phone gets theirs."),
                ) { onAnswer("merge") }
                OfferChoice(
                    Icons.Outlined.SwapHoriz,
                    tr("Replace my notes with its notes"),
                    tr("This phone's notes go; a backup copy of them stays on the phone."),
                ) { onAnswer("replace") }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = { onAnswer("later") }) { Text(tr("Not now")) } },
    )
}
