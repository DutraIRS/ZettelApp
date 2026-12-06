package com.dutrairs.zettelapp.ui.ask

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.ArrowDropDown
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.NoteAdd
import androidx.compose.material.icons.outlined.Stop
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.InputChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.AskProvider
import com.dutrairs.zettelapp.core.AskSetup
import com.dutrairs.zettelapp.core.AskSource
import com.dutrairs.zettelapp.core.ResolvedLink
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.notes.ReadingView
import kotlinx.coroutines.launch

/**
 * Ask your notes (the desktop's Ask page): a question answered by an AI provider from the
 * notes that bear on it, which are listed as the sources and open with a tap. Only the
 * question and those notes are sent, with the person's own API key, kept in the Keystore.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AskScreen(vm: AppViewModel, twoPane: Boolean, onBack: () -> Unit) {
    val ask = vm.ask
    LaunchedEffect(Unit) { ask.load() }
    val setup = ask.setup
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val answered = ask.answer.isNotBlank() && !ask.running

    fun onLink(href: String) {
        when {
            href.startsWith("zettel:") -> scope.launch {
                val target = runCatching { Core.call<ResolvedLink>("resolve_link", "href" to href) }.getOrNull()
                if (!target?.id.isNullOrEmpty()) vm.openNote(target!!.id, twoPane)
            }
            href.startsWith("http://") || href.startsWith("https://") ->
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(href))) }
                    .onFailure { vm.say(tr("No app on this device can open that link.")) }
        }
    }

    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = { Text(tr("Ask your notes")) },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) } },
                actions = {
                    if (answered) {
                        IconButton(onClick = { copy(context, ask.answer); vm.say(tr("Answer copied.")) }) {
                            Icon(Icons.Outlined.ContentCopy, tr("Copy"))
                        }
                        IconButton(onClick = { ask.save { vm.openNote(it, twoPane) } }) {
                            Icon(Icons.Outlined.NoteAdd, tr("Save as note"))
                        }
                    }
                    IconButton(onClick = { ask.pending = AskSession.Pending.Settings }, enabled = setup != null) {
                        Icon(Icons.Outlined.Tune, tr("Connect an AI provider"))
                    }
                },
            )
        },
    ) { padding ->
        if (setup == null) {
            Loading(Modifier.padding(padding))
            return@Scaffold
        }
        Column(Modifier.padding(padding).fillMaxSize()) {
            QuestionCard(ask, setup)
            Answer(vm, ask, twoPane, ::onLink, Modifier.weight(1f))
        }
    }

    if (setup != null) {
        when (val pending = ask.pending) {
            AskSession.Pending.Privacy -> PrivacyDialog(setup, ask)
            is AskSession.Pending.Review -> ReviewDialog(setup.current?.label ?: "", pending.notes, ask)
            AskSession.Pending.Settings -> ProviderDialog(setup, ask)
            null -> {}
        }
    }
}

@Composable
private fun QuestionCard(ask: AskSession, setup: AskSetup) {
    val provider = setup.current
    Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                listOfNotNull(
                    provider?.label,
                    setup.model.ifBlank { null },
                    if (provider == null || !provider.requiresKey || provider.hasKey) null else tr("no API key"),
                ).joinToString(" · "),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = { ask.pending = AskSession.Pending.Settings }) { Text(tr("Change…")) }
        }
        ask.about?.let { note ->
            InputChip(
                selected = true,
                onClick = { ask.about = null },
                label = { Text(note.title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                leadingIcon = { Icon(Icons.Outlined.Description, null, Modifier.size(18.dp)) },
                trailingIcon = { Icon(Icons.Outlined.Close, tr("Ask about the whole vault"), Modifier.size(18.dp)) },
            )
        }
        OutlinedTextField(
            value = ask.question,
            onValueChange = { ask.question = it },
            label = { Text(tr("Question")) },
            placeholder = { Text(tr("Ask a question about your notes")) },
            minLines = 2,
            maxLines = 5,
            enabled = !ask.running,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.weight(1f).toggleable(
                    value = setup.review,
                    role = Role.Switch,
                    onValueChange = ask::setReview,
                ),
            ) {
                Switch(checked = setup.review, onCheckedChange = null)
                Text(tr("Review before sending"), Modifier.padding(start = 12.dp), style = MaterialTheme.typography.bodyMedium)
            }
            if (ask.running) {
                FilledTonalButton(onClick = ask::stop) {
                    Icon(Icons.Outlined.Stop, null, Modifier.size(18.dp))
                    Text(tr("Stop"), Modifier.padding(start = 8.dp))
                }
            } else {
                Button(onClick = { ask.ask() }, enabled = ask.question.isNotBlank()) {
                    Icon(Icons.AutoMirrored.Outlined.Send, null, Modifier.size(18.dp))
                    Text(tr("Ask"), Modifier.padding(start = 8.dp))
                }
            }
        }
        if (ask.running) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (ask.status.isNotEmpty()) {
            Text(ask.status, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/** The sources, then the answer as it comes, or why there is none. */
@Composable
private fun Answer(vm: AppViewModel, ask: AskSession, twoPane: Boolean, onLink: (String) -> Unit, modifier: Modifier) {
    Column(modifier) {
        if (ask.error.isNotEmpty()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp).fillMaxWidth(),
            ) {
                Row(Modifier.padding(16.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Icon(Icons.Outlined.ErrorOutline, null, tint = MaterialTheme.colorScheme.onErrorContainer)
                    Text(ask.error, color = MaterialTheme.colorScheme.onErrorContainer, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
        if (ask.sources.isNotEmpty()) {
            Text(
                tr("Sources"),
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
            LazyRow(
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(ask.sources, key = { it.id }) { note ->
                    AssistChip(
                        onClick = { vm.openNote(note.id, twoPane) },
                        label = { Text(note.title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        leadingIcon = { Icon(Icons.Outlined.Description, null, Modifier.size(18.dp)) },
                    )
                }
            }
        }
        when {
            ask.html.isNotEmpty() -> ReadingView(
                header = null,
                html = ask.html,
                assetsDir = vm.info?.assets ?: "",
                textSize = vm.readingTextSize,
                bottomPadding = 24.dp,
                onLink = onLink,
                modifier = Modifier.weight(1f).fillMaxWidth().navigationBarsPadding(),
            )
            ask.running -> Text(
                tr("Thinking…"),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(16.dp),
            )
            ask.error.isEmpty() -> Hint(Modifier.weight(1f))
        }
    }
}

@Composable
private fun Hint(modifier: Modifier) {
    Box(modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Icon(Icons.Outlined.AutoAwesome, null, Modifier.size(40.dp), tint = MaterialTheme.colorScheme.primary)
            Text(
                tr("Only your question and the notes listed as sources are sent. The model gets no tools and cannot change your notes."),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
private fun PrivacyDialog(setup: AskSetup, ask: AskSession) {
    var forGood by remember { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = { ask.pending = null },
        title = { Text(tr("Before you ask")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                val provider = setup.current
                Text(
                    if (provider?.requiresKey == false) {
                        tr(
                            "Your question and the most relevant notes (up to {limit}) will be sent to {provider} at {address}. Nothing else leaves this device.",
                            "limit" to setup.limit,
                            "provider" to provider.label,
                            "address" to setup.baseUrl.ifBlank { provider.baseUrl },
                        )
                    } else {
                        tr(
                            "Your question and the most relevant notes (up to {limit}) will be sent to {provider} using your API key. Nothing else leaves this device.",
                            "limit" to setup.limit,
                            "provider" to (provider?.label ?: ""),
                        )
                    },
                )
                CheckRow(tr("Don't show this again"), forGood) { forGood = it }
            }
        },
        confirmButton = { TextButton(onClick = { ask.acknowledge(forGood) }) { Text(tr("OK")) } },
        dismissButton = { TextButton(onClick = { ask.pending = null }) { Text(tr("Cancel")) } },
    )
}

@Composable
private fun ReviewDialog(provider: String, notes: List<AskSource>, ask: AskSession) {
    val left = remember(notes) { mutableStateListOf<String>().apply { addAll(notes.map { it.id }) } }
    AlertDialog(
        onDismissRequest = { ask.pending = null },
        title = { Text(tr("Review before sending")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    tr(
                        "These notes will be sent to {provider} with your question. Untick any to leave out.",
                        "provider" to provider,
                    ),
                )
                LazyColumn(Modifier.heightIn(max = 360.dp)) {
                    items(notes, key = { it.id }) { note ->
                        CheckRow(note.title, note.id in left) { on -> if (on) left.add(note.id) else left.remove(note.id) }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { ask.send(notes.filter { it.id in left }) }) { Text(tr("Send")) }
        },
        dismissButton = { TextButton(onClick = { ask.pending = null }) { Text(tr("Cancel")) } },
    )
}

@Composable
private fun CheckRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
            .toggleable(value = checked, role = Role.Checkbox, onValueChange = onChange),
    ) {
        Checkbox(checked = checked, onCheckedChange = null)
        Text(label, Modifier.padding(start = 12.dp), maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

/** Which provider and model to ask, and the provider's API key, or a local model's address. */
@Composable
private fun ProviderDialog(setup: AskSetup, ask: AskSession) {
    val context = LocalContext.current
    var chosen by remember { mutableStateOf(setup.provider) }
    val provider: AskProvider? = setup.providers.firstOrNull { it.id == chosen }
    var model by remember(chosen) {
        mutableStateOf(if (chosen == setup.provider) setup.model else provider?.defaultModel ?: "")
    }
    var key by remember(chosen) { mutableStateOf("") }
    var address by remember(chosen) { mutableStateOf(if (chosen == setup.provider) setup.baseUrl else "") }
    val local = provider?.requiresKey == false
    var models by remember { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = { ask.pending = null },
        title = { Text(tr("Connect an AI provider")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(tr("Provider"), style = MaterialTheme.typography.titleSmall)
                setup.providers.forEach { p ->
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                            .selectable(selected = p.id == chosen, role = Role.RadioButton, onClick = { chosen = p.id }),
                    ) {
                        RadioButton(selected = p.id == chosen, onClick = null)
                        Text(p.label, Modifier.padding(start = 12.dp).weight(1f))
                        if (p.requiresKey && !p.hasKey) {
                            Text(tr("no API key"), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                Spacer(Modifier.size(4.dp))
                Box {
                    OutlinedTextField(
                        value = model,
                        onValueChange = { model = it },
                        label = { Text(tr("Model")) },
                        placeholder = { Text(provider?.defaultModel ?: "") },
                        singleLine = true,
                        trailingIcon = if (provider?.models.isNullOrEmpty()) null else {
                            { IconButton(onClick = { models = true }) { Icon(Icons.Outlined.ArrowDropDown, tr("Model")) } }
                        },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    DropdownMenu(expanded = models, onDismissRequest = { models = false }) {
                        provider?.models.orEmpty().forEach { m ->
                            DropdownMenuItem(text = { Text(m) }, onClick = { model = m; models = false })
                        }
                    }
                }
                if (local) {
                    OutlinedTextField(
                        value = address,
                        onValueChange = { address = it },
                        label = { Text(tr("Address")) },
                        placeholder = { Text(provider?.baseUrl ?: "") },
                        supportingText = {
                            Text(
                                tr(
                                    "The computer running Ollama on your network, e.g. http://192.168.1.20:11434/v1. Ollama must listen on the network there (OLLAMA_HOST=0.0.0.0).",
                                ),
                            )
                        },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false),
                        modifier = Modifier.fillMaxWidth(),
                    )
                } else OutlinedTextField(
                    value = key,
                    onValueChange = { key = it },
                    label = { Text(tr("API key")) },
                    placeholder = { if (provider?.hasKey == true) Text("••••••••") },
                    supportingText = if (provider?.hasKey == true) {
                        { Text(tr("A key is saved. Type a new one to replace it.")) }
                    } else {
                        null
                    },
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrectEnabled = false),
                    modifier = Modifier.fillMaxWidth(),
                )
                if (!local && !setup.keysPersist) {
                    Text(
                        tr("No system keyring was found, so keys are kept only until ZettelApp closes."),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                    )
                }
                Row {
                    provider?.keyUrl?.takeIf { it.isNotEmpty() && !local }?.let { url ->
                        TextButton(onClick = {
                            runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
                        }) { Text(tr("Get a key")) }
                    }
                    if (provider?.hasKey == true) {
                        TextButton(onClick = { ask.configure(chosen, model, address.trim(), ""); ask.pending = null }) { Text(tr("Forget")) }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = {
                ask.configure(chosen, model, address.trim(), key.trim().ifEmpty { null })
                ask.pending = null
            }) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = { ask.pending = null }) { Text(tr("Cancel")) } },
    )
}

private fun copy(context: Context, text: String) {
    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    clipboard.setPrimaryClip(ClipData.newPlainText("ZettelApp", text))
}
