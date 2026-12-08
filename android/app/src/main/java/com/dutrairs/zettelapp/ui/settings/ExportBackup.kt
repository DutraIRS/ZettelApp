package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.outlined.DeleteSweep
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.Inventory2
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.BackupInfo
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.ExportFormat
import com.dutrairs.zettelapp.core.ExportRequest
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Keys
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** What Settings ▸ Export… lists under its name: the desktop's formats, in its words. */
fun exportSummary(): String = listOf(
    tr("ZettelApp archive"), tr("Markdown files"), tr("Website"), "JSON", "GraphML", "Graphviz DOT", tr("Anki deck"),
).joinToString(", ")

/**
 * Export as on the desktop: a format, and which notes (all of them, a tag's, or the note
 * opened last and those up to a few links away). [onChosen] gets the request and a file name.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ExportDialog(
    vm: AppViewModel,
    onDismiss: () -> Unit,
    around: String? = vm.anchor, // the note "Current note and linked notes" starts from
    startScope: String = "all",
    onChosen: (ExportRequest, String) -> Unit,
) {
    var formats by remember { mutableStateOf<List<ExportFormat>>(emptyList()) }
    var format by remember { mutableStateOf("archive") }
    var scope by remember { mutableStateOf(startScope) }
    var tag by remember { mutableStateOf(vm.tags.firstOrNull()?.tag) }
    var depth by remember { mutableIntStateOf(2) }
    LaunchedEffect(Unit) {
        formats = try { Core.call("export_formats") } catch (e: CoreException) { vm.say(e.message ?: ""); emptyList() }
    }
    val near = around
    val nearTitle = near?.let { id -> vm.notes.firstOrNull { it.id == id }?.title }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Export")) },
        text = {
            Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
                Text(tr("Scope"), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(scope == "all", { scope = "all" }, { Text(tr("Entire collection")) })
                    if (vm.tags.isNotEmpty()) FilterChip(scope == "tag", { scope = "tag" }, { Text(tr("Notes with tag")) })
                    if (near != null) FilterChip(scope == "subgraph", { scope = "subgraph" }, { Text(tr("Current note and linked notes")) })
                }
                if (scope == "tag") TagPicker(vm, tag) { tag = it }
                if (scope == "subgraph") {
                    if (!nearTitle.isNullOrBlank()) Text(nearTitle, style = MaterialTheme.typography.bodyMedium)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(tr("Depth ").trim(), Modifier.weight(1f))
                        IconButton(onClick = { depth-- }, enabled = depth > 1) { Icon(Icons.Filled.Remove, tr("Decrease")) }
                        Text("$depth")
                        IconButton(onClick = { depth++ }, enabled = depth < 6) { Icon(Icons.Filled.Add, tr("Increase")) }
                    }
                }
                Text(
                    tr("Format"),
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.padding(top = 12.dp),
                )
                formats.forEach { f ->
                    Row(
                        Modifier.fillMaxWidth().clickable { format = f.key }.padding(vertical = 4.dp),
                        verticalAlignment = Alignment.Top,
                    ) {
                        RadioButton(selected = format == f.key, onClick = { format = f.key })
                        Column(Modifier.padding(top = 10.dp)) {
                            Text(f.label, style = MaterialTheme.typography.bodyLarge)
                            Text(f.description, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        },
        confirmButton = {
            val chosen = formats.firstOrNull { it.key == format }
            TextButton(
                enabled = chosen != null,
                onClick = {
                    val f = chosen ?: return@TextButton
                    val request = ExportRequest(
                        f.key,
                        f.extension,
                        around = near.takeIf { scope == "subgraph" },
                        depth = depth,
                        tag = tag.takeIf { scope == "tag" },
                    )
                    val base = vm.info?.vaultName?.ifBlank { null } ?: "ZettelApp"
                    onChosen(request, "$base ${LocalDate.now()}${f.extension}")
                    onDismiss()
                },
            ) { Text(tr("Export…")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

@Composable
private fun TagPicker(vm: AppViewModel, tag: String?, onTag: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    TextButton(onClick = { open = true }) { Text(tag?.let { "#$it" } ?: tr("Tag")) }
    DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
        vm.tags.forEach { t ->
            DropdownMenuItem(text = { Text("#${t.tag} (${t.count})") }, onClick = { open = false; onTag(t.tag) })
        }
    }
}

/** Settings ▸ Backups: the daily copy, how many to keep, a copy now, and clearing the history. */
@Composable
fun BackupSection(vm: AppViewModel) {
    var info by remember { mutableStateOf<BackupInfo?>(null) }
    var choosingKeep by remember { mutableStateOf(false) }
    var clearing by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { info = runCatching { Core.call<BackupInfo>("backup_info") }.getOrNull() }
    val now = info ?: return
    SectionLabel(tr("Backups"))
    Toggle(Icons.Outlined.Inventory2, tr("Back up the vault database once a day when it is opened"), "", now.enabled) {
        info = now.copy(enabled = it)
        vm.putSetting(Keys.BACKUP_ENABLED, it)
    }
    Choice(Icons.Outlined.History, tr("Keep the newest"), "${now.keep}") { choosingKeep = true }
    val last = runCatching {
        LocalDate.parse(now.last).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
    }.getOrNull()
    Action(Icons.Outlined.Save, tr("Back up now"), last?.let { tr("Last backup: {date}", "date" to it) } ?: tr("No backup yet")) {
        vm.launchCore {
            info = Core.call<BackupInfo>("backup_now")
            vm.say(tr("Backup saved"))
        }
    }
    SectionLabel(tr("History"))
    ListItem(
        headlineContent = { Text(tr("Clear History…")) },
        leadingContent = { Icon(Icons.Outlined.DeleteSweep, null) },
        modifier = Modifier.clickable { clearing = true },
    )
    if (choosingKeep) {
        val options = listOf(1, 3, 5, 10, 20, 50, 100).associate { "$it" to "$it" }
        OptionsDialog(tr("Keep the newest"), options, "${now.keep}", { choosingKeep = false }) {
            info = now.copy(keep = it.toInt())
            vm.putSetting(Keys.BACKUP_KEEP, it.toInt())
        }
    }
    if (clearing) {
        AlertDialog(
            onDismissRequest = { clearing = false },
            title = { Text(tr("Clear History…").trimEnd('…')) },
            text = { Text(tr("Forget the history of every note in this vault? This can't be undone.")) },
            confirmButton = {
                TextButton(onClick = {
                    clearing = false
                    vm.launchCore {
                        Core.call<Ok>("clear_history")
                        vm.say(tr("History cleared."))
                    }
                }) { Text(tr("Clear History…").trimEnd('…')) }
            },
            dismissButton = { TextButton(onClick = { clearing = false }) { Text(tr("Cancel")) } },
        )
    }
}
