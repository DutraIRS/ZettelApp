package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.KeyboardArrowDown
import androidx.compose.material.icons.outlined.KeyboardArrowUp
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import androidx.core.view.WindowCompat
import com.dutrairs.zettelapp.core.AnkiNoteType
import com.dutrairs.zettelapp.core.AnkiPreview
import com.dutrairs.zettelapp.core.AnkiSummary
import com.dutrairs.zettelapp.core.AnkiTypeChoice
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import com.dutrairs.zettelapp.ui.review.html
import kotlinx.coroutines.delay

/** AnkiTypeChoice.title: the question of the note's first card. */
private const val FIRST_QUESTION = -1

/** The choices on the Anki import screen; [asMap] is the core's AnkiOptions. */
@Stable
class AnkiChoices(private val summary: AnkiSummary) {
    val types = mutableStateMapOf<Long, AnkiTypeChoice>().apply { summary.types.forEach { put(it.id, it.defaults) } }
    val decks = mutableStateListOf<Long>().apply { addAll(summary.decks.map { it.id }) }
    var cards by mutableStateOf(true)
    var keepSchedule by mutableStateOf(true)
    var suspended by mutableStateOf(false)
    var keepTags by mutableStateOf(true)
    var deckTags by mutableStateOf(false)

    fun update(type: Long, change: (AnkiTypeChoice) -> AnkiTypeChoice) {
        types[type]?.let { types[type] = change(it) }
    }

    fun asMap(): Map<String, Any?> = mapOf(
        "types" to types.entries.associate { (id, c) ->
            id.toString() to mapOf("title" to c.title, "body" to c.body, "labels" to c.labels, "cards" to c.cards)
        },
        "decks" to if (decks.size == summary.decks.size) null else decks.toList(),
        "cards" to cards,
        "keep_schedule" to keepSchedule,
        "skip_suspended" to !suspended,
        "keep_tags" to keepTags,
        "deck_tags" to deckTags,
    )
}

/** A card template by what it asks: Card 1 · Front → Back. */
private fun cardName(kind: AnkiNoteType, index: Int): String {
    val name = kind.templates.getOrElse(index) { "" }
    if (kind.cloze) return tr("{name}: a card for each deletion", "name" to name)
    val asks = kind.asks.getOrNull(index).orEmpty()
    val question = asks.getOrNull(0).orEmpty()
    val answer = asks.getOrNull(1).orEmpty()
    if (question.isEmpty()) return name
    return "$name · ${question.joinToString(" + ")} → ${answer.joinToString(" + ").ifEmpty { "…" }}"
}

private fun overview(summary: AnkiSummary): String {
    var text = tr(
        "“{name}” holds {notes} and {cards}.",
        "name" to summary.name,
        "notes" to trn("{n} note", "{n} notes", summary.notes),
        "cards" to trn("{n} card", "{n} cards", summary.cards),
    )
    if (summary.scheduled > 0) {
        text += " " + trn(
            "{n} of them has been studied in Anki.",
            "{n} of them have been studied in Anki.",
            summary.scheduled,
        )
    }
    return text
}

/**
 * What an Anki package becomes, chosen before it is imported, as on the desktop: which decks
 * come in; for each note type, the title, the fields making the text (in an order of the
 * user's) and the card types that become flashcards; Anki's schedule or new cards, suspended
 * cards, tags. A note is shown as it will come in.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AnkiImportDialog(vm: AppViewModel, job: AppViewModel.AnkiImport) {
    val summary = job.summary
    val choices = remember(job) { AnkiChoices(summary) }
    var typeIndex by remember(job) { mutableIntStateOf(0) }
    var index by remember(job) { mutableIntStateOf(0) }
    var preview by remember(job) { mutableStateOf<AnkiPreview?>(null) }
    val kind = summary.types.getOrNull(typeIndex) ?: return
    val options = choices.asMap()
    LaunchedEffect(options, kind.id, index) {
        delay(150) // while ticking several boxes, one preview
        preview = try { vm.ankiPreview(options, kind.id, index) } catch (e: CoreException) { null }
    }
    Dialog(
        onDismissRequest = { vm.finishAnkiImport(null) },
        // The whole screen, under the system bars too, which the Scaffold keeps its content clear of.
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false),
    ) {
        // The dialog has a window of its own, whose bars' icons don't follow the app's theme.
        val view = LocalView.current
        val lightBars = MaterialTheme.colorScheme.surface.luminance() > 0.5f
        SideEffect {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                WindowCompat.getInsetsController(window, view).apply {
                    isAppearanceLightStatusBars = lightBars
                    isAppearanceLightNavigationBars = lightBars
                }
            }
        }
        Scaffold(
            topBar = {
                TopAppBar(
                    title = { Text(tr("Import from Anki")) },
                    navigationIcon = {
                        IconButton(onClick = { vm.finishAnkiImport(null) }) { Icon(Icons.Filled.Close, tr("Cancel")) }
                    },
                    actions = {
                        TextButton(onClick = { vm.finishAnkiImport(options) }, enabled = choices.decks.isNotEmpty()) {
                            Text(tr("Import"))
                        }
                    },
                )
            },
        ) { padding ->
            Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(bottom = 24.dp),
            ) {
                Text(
                    overview(summary),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp),
                )
                SectionLabel(tr("Decks"))
                summary.decks.forEach { deck ->
                    CheckRow(deck.name.replace("::", " ▸ "), trn("{n} note", "{n} notes", deck.notes), deck.id in choices.decks) { on ->
                        if (on) choices.decks.add(deck.id) else choices.decks.remove(deck.id)
                    }
                }
                NoteChoices(summary, typeIndex, choices) { typeIndex = it; index = 0 }
                CardChoices(summary, kind, choices)
                SectionLabel(tr("Tags"))
                CheckRow(tr("Keep Anki's tags"), null, choices.keepTags) { choices.keepTags = it }
                CheckRow(tr("Tag each note with its deck"), null, choices.deckTags) { choices.deckTags = it }
                PreviewCard(preview) { index += it }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun NoteChoices(summary: AnkiSummary, typeIndex: Int, choices: AnkiChoices, onType: (Int) -> Unit) {
    val kind = summary.types[typeIndex]
    val chosen = choices.types[kind.id] ?: kind.defaults
    SectionLabel(tr("Each note"))
    if (summary.types.size > 1) {
        FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            summary.types.forEachIndexed { i, type ->
                FilterChip(i == typeIndex, { onType(i) }, { Text("${type.name} · ${trn("{n} note", "{n} notes", type.notes)}") })
            }
        }
    }
    Caption(tr("Title"))
    FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        kind.fields.forEachIndexed { i, field ->
            FilterChip(chosen.title == i, { choices.update(kind.id) { it.copy(title = i) } }, { Text(field) })
        }
        FilterChip(
            chosen.title == FIRST_QUESTION,
            { choices.update(kind.id) { it.copy(title = FIRST_QUESTION) } },
            { Text(tr("The first card's question")) },
        )
    }
    Caption(tr("Text"))
    val ticked = chosen.body.filter { it in kind.fields.indices }
    (ticked + kind.fields.indices.filter { it !in ticked }).forEach { i ->
        FieldRow(kind.fields[i], ticked, i) { body -> choices.update(kind.id) { it.copy(body = body) } }
    }
    Caption(tr("The fields ticked make the note's text, in this order."))
    CheckRow(tr("Each field under its name, as a heading"), null, chosen.labels) { on ->
        choices.update(kind.id) { it.copy(labels = on) }
    }
}

/** A field of the note's text: ticked or not, and moved up or down among those ticked. */
@Composable
private fun FieldRow(name: String, ticked: List<Int>, field: Int, onBody: (List<Int>) -> Unit) {
    val at = ticked.indexOf(field)
    fun moved(by: Int) = ticked.toMutableList().apply { add(at + by, removeAt(at)) }
    Row(
        Modifier.fillMaxWidth()
            .toggleable(at >= 0, role = Role.Checkbox) { on -> onBody(if (on) ticked + field else ticked - field) }
            .padding(start = 16.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(at >= 0, onCheckedChange = null)
        Text(name, Modifier.weight(1f).padding(start = 16.dp, top = 12.dp, bottom = 12.dp))
        if (at >= 0) {
            IconButton(onClick = { onBody(moved(-1)) }, enabled = at > 0) { Icon(Icons.Outlined.KeyboardArrowUp, tr("Move up")) }
            IconButton(onClick = { onBody(moved(1)) }, enabled = at < ticked.size - 1) {
                Icon(Icons.Outlined.KeyboardArrowDown, tr("Move down"))
            }
        }
    }
}

@Composable
private fun CardChoices(summary: AnkiSummary, kind: AnkiNoteType, choices: AnkiChoices) {
    val chosen = choices.types[kind.id] ?: kind.defaults
    SectionLabel(tr("Flashcards"))
    Row(
        Modifier.fillMaxWidth().toggleable(choices.cards, role = Role.Switch) { choices.cards = it }.padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(tr("Create flashcards"), Modifier.weight(1f))
        Switch(choices.cards, onCheckedChange = null)
    }
    kind.templates.indices.forEach { i ->
        val count = kind.cards.getOrElse(i) { 0 }
        CheckRow(cardName(kind, i), trn("{n} card", "{n} cards", count), i in chosen.cards, choices.cards) { on ->
            choices.update(kind.id) { c -> c.copy(cards = if (on) c.cards + i else c.cards - i) }
        }
    }
    if (summary.scheduled > 0) { // nothing to keep otherwise
        RadioRow(tr("Keep Anki's schedule"), choices.keepSchedule, choices.cards) { choices.keepSchedule = true }
        RadioRow(tr("Start them as new cards"), !choices.keepSchedule, choices.cards) { choices.keepSchedule = false }
    }
    if (summary.suspended > 0) {
        val text = trn("Include the {n} suspended card", "Include the {n} suspended cards", summary.suspended)
        CheckRow(text, null, choices.suspended, choices.cards) { choices.suspended = it }
    }
}

@Composable
private fun PreviewCard(preview: AnkiPreview?, onStep: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = 16.dp, top = 8.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(
            tr("Preview"),
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.weight(1f).padding(vertical = 12.dp),
        )
        if (preview != null && preview.count > 0) {
            Text(
                tr("Note {n} of {count}", "n" to preview.index + 1, "count" to preview.count),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            IconButton(onClick = { onStep(-1) }, enabled = preview.count > 1) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, tr("Previous"))
            }
            IconButton(onClick = { onStep(1) }, enabled = preview.count > 1) {
                Icon(Icons.AutoMirrored.Outlined.ArrowForward, tr("Next"))
            }
        }
    }
    val shown = preview ?: return
    OutlinedCard(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(shown.title.ifBlank { tr("Untitled") }, style = MaterialTheme.typography.titleLarge)
            if (shown.tags.isNotEmpty()) {
                Text(shown.tags.joinToString(" ") { "#$it" }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.primary)
            }
            if (shown.body.isNotBlank()) {
                Text(html(shown.body))
            } else {
                Text(tr("No text"), fontStyle = FontStyle.Italic, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (shown.cards.isNotEmpty()) {
                Text(
                    trn("{n} flashcard", "{n} flashcards", shown.cards.size),
                    style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
            shown.cards.forEach { card ->
                HorizontalDivider()
                Text(tr("Question"), style = MaterialTheme.typography.labelLarge)
                Text(html(card.front))
                Text(tr("Answer"), style = MaterialTheme.typography.labelLarge)
                Text(html(card.back))
            }
        }
    }
}

@Composable
private fun Caption(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.labelLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 4.dp),
    )
}

@Composable
private fun CheckRow(text: String, detail: String?, checked: Boolean, enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .toggleable(checked, enabled = enabled, role = Role.Checkbox, onValueChange = onChange)
            .padding(horizontal = 16.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(checked, onCheckedChange = null, enabled = enabled)
        Column(Modifier.weight(1f).padding(start = 16.dp, top = 8.dp, bottom = 8.dp)) {
            Text(text, color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant)
            if (detail != null) {
                Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun RadioRow(text: String, selected: Boolean, enabled: Boolean, onSelect: () -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .selectable(selected, enabled = enabled, role = Role.RadioButton, onClick = onSelect)
            .padding(horizontal = 16.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected, onClick = null, enabled = enabled)
        Text(
            text,
            Modifier.padding(start = 16.dp, top = 8.dp, bottom = 8.dp),
            color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
