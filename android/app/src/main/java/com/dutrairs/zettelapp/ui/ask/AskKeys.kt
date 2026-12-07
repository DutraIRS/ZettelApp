package com.dutrairs.zettelapp.ui.ask

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.ApiKey
import com.dutrairs.zettelapp.core.AskProvider
import com.dutrairs.zettelapp.core.AskSetup
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import kotlinx.coroutines.launch

/** What is being done to a saved key: adding one, renaming or deleting [key]. */
private sealed interface KeyEdit {
    data object Add : KeyEdit
    data class Rename(val key: ApiKey) : KeyEdit
    data class Delete(val key: ApiKey) : KeyEdit
}

/**
 * The provider's saved API keys, by name, as the desktop's AI page keeps them: the one picked
 * is the one questions use. Changes are kept at once.
 */
@Composable
fun SavedKeys(provider: AskProvider, ask: AskSession, more: @Composable () -> Unit = {}) {
    var editing by remember(provider.id) { mutableStateOf<KeyEdit?>(null) }
    Text(tr("API key"), style = MaterialTheme.typography.titleSmall)
    if (provider.keys.isEmpty()) {
        Text(tr("No saved keys"), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    provider.keys.forEach { key ->
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .selectable(selected = key.active, role = Role.RadioButton, onClick = { ask.useKey(provider.id, key.id) }),
        ) {
            RadioButton(selected = key.active, onClick = null)
            Text(key.label, Modifier.padding(start = 12.dp).weight(1f))
            IconButton(onClick = { editing = KeyEdit.Rename(key) }) { Icon(Icons.Outlined.Edit, tr("Rename")) }
            IconButton(onClick = { editing = KeyEdit.Delete(key) }) { Icon(Icons.Outlined.Delete, tr("Delete")) }
        }
    }
    if (provider.keys.size > 1) {
        Text(
            tr("The selected key is the one used for questions. Keys are kept in the system keyring."),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
    Row {
        TextButton(onClick = { editing = KeyEdit.Add }) { Text(tr("Add key…")) }
        more()
    }
    when (val edit = editing) {
        KeyEdit.Add -> AddKeyDialog(provider, { editing = null }) { label, value -> ask.addKey(provider.id, label, value) }
        is KeyEdit.Rename -> NameDialog(tr("Rename key"), tr("Name:"), edit.key.label, { editing = null }) {
            ask.renameKey(provider.id, edit.key.id, it)
        }
        is KeyEdit.Delete -> AlertDialog(
            onDismissRequest = { editing = null },
            title = { Text(tr("Delete key")) },
            text = { Text(tr("Delete the key “{name}” from this device?", "name" to edit.key.label)) },
            confirmButton = {
                TextButton(onClick = { editing = null; ask.deleteKey(provider.id, edit.key.id) }) { Text(tr("Delete")) }
            },
            dismissButton = { TextButton(onClick = { editing = null }) { Text(tr("Cancel")) } },
        )
        null -> {}
    }
}

/** A new key: a name to recognise it by, and the key itself, pasted. */
@Composable
private fun AddKeyDialog(provider: AskProvider, onDismiss: () -> Unit, onAdd: (String, String) -> Unit) {
    var name by remember { mutableStateOf(tr("Key {number}", "number" to provider.keys.size + 1)) }
    var value by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Add key")) },
        text = {
            Column {
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it },
                    label = { Text(tr("A name to recognise this key by:")) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = value,
                    onValueChange = { value = it },
                    label = { Text(tr("Paste your {label} API key:", "label" to provider.label)) },
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrectEnabled = false),
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                )
            }
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onAdd(name.trim(), value.trim()) }, enabled = value.isNotBlank()) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

@Composable
private fun NameDialog(title: String, label: String, current: String, onDismiss: () -> Unit, onSave: (String) -> Unit) {
    var name by remember { mutableStateOf(current) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            OutlinedTextField(value = name, onValueChange = { name = it }, label = { Text(label) }, singleLine = true, modifier = Modifier.fillMaxWidth())
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onSave(name.trim()) }, enabled = name.isNotBlank()) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** Claude only: how much it thinks before answering, as the desktop's Effort. */
@Composable
fun EffortPicker(setup: AskSetup, effort: String, onPick: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    val label = setup.efforts.firstOrNull { it.id == effort }?.label ?: effort
    Text(tr("Effort"), style = MaterialTheme.typography.titleSmall)
    androidx.compose.foundation.layout.Box {
        OutlinedButton(onClick = { open = true }) { Text(label) }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            setup.efforts.forEach { e ->
                DropdownMenuItem(text = { Text(e.label) }, onClick = { open = false; onPick(e.id) })
            }
        }
    }
    Text(
        tr("Claude only: how much the model thinks before answering (higher costs more)"),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** How many of the most relevant notes go with a question, 1 to 40 as on the desktop. */
@Composable
fun NotesToSend(limit: Int, onChange: (Int) -> Unit) {
    Text(tr("Notes to send"), style = MaterialTheme.typography.titleSmall)
    Row(verticalAlignment = Alignment.CenterVertically) {
        IconButton(onClick = { onChange(limit - 1) }, enabled = limit > 1) { Icon(Icons.Filled.Remove, tr("Decrease")) }
        Text(trn("{n} note", "{n} notes", limit), style = MaterialTheme.typography.bodyLarge)
        IconButton(onClick = { onChange(limit + 1) }, enabled = limit < 40) { Icon(Icons.Filled.Add, tr("Increase")) }
    }
    Text(
        tr("How many of the most relevant notes to send with the question"),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** The desktop's Test connection: reach the provider with what the dialog holds, and say how it went. */
@Composable
fun TestConnection(ask: AskSession, provider: String, model: String, baseUrl: String) {
    val scope = rememberCoroutineScope()
    var testing by remember { mutableStateOf(false) }
    var said by remember(provider) { mutableStateOf("") }
    Row(verticalAlignment = Alignment.CenterVertically) {
        OutlinedButton(
            onClick = {
                testing = true
                said = tr("Testing…")
                scope.launch {
                    said = ask.test(provider, model, baseUrl)
                    testing = false
                }
            },
            enabled = !testing,
        ) { Text(tr("Test connection")) }
        if (testing) CircularProgressIndicator(Modifier.padding(start = 12.dp).heightIn(max = 20.dp), strokeWidth = 2.dp)
    }
    if (said.isNotEmpty()) Text(said, style = MaterialTheme.typography.bodySmall)
}
