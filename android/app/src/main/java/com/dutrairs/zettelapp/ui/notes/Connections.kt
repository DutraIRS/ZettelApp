package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.clickable
import com.dutrairs.zettelapp.core.Card
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.material.icons.outlined.SwapHoriz
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Add
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.AddLink
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.LinkOff
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.LinkType
import com.dutrairs.zettelapp.core.LinkedNote
import com.dutrairs.zettelapp.core.TitleMatch
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.NoteEditor
import com.dutrairs.zettelapp.ui.theme.parseColor
import kotlinx.coroutines.delay

/** Links, backlinks, link suggestions and flashcards of a note, in a bottom sheet. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConnectionsSheet(vm: AppViewModel, editor: NoteEditor, onOpen: (String) -> Unit, onDismiss: () -> Unit) {
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var adding by remember { mutableStateOf(false) }
    // Loaded with the sheet, so the Suggestions tab can say how many there are, as the others do.
    LaunchedEffect(editor.id) { if (editor.suggestions == null) editor.loadSuggestions() }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet) {
        val details = editor.details
        PrimaryTabRow(selectedTabIndex = tab) {
            Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text(tr("Links") + " · ${details.links.size + details.backlinks.size}") })
            Tab(selected = tab == 1, onClick = { tab = 1; if (editor.suggestions == null) editor.loadSuggestions() }, text = { Text(tr("Suggestions") + (editor.suggestions?.let { " · ${it.size}" } ?: "")) })
            Tab(selected = tab == 2, onClick = { tab = 2 }, text = { Text(tr("Flashcards") + " · ${details.cards.size}") })
        }
        Box(Modifier.fillMaxWidth().navigationBarsPadding().heightIn(min = 280.dp, max = 560.dp)) {
            when (tab) {
                0 -> LinksTab(vm, editor, onOpen, onAdd = { adding = true })
                1 -> SuggestionsTab(vm, editor, onOpen)
                else -> CardsTab(editor)
            }
        }
    }
    if (adding) {
        AddLinkDialog(vm, editor.id, onDismiss = { adding = false }) { other, type -> editor.addLink(other.id, type) }
    }
}

@Composable
private fun LinksTab(vm: AppViewModel, editor: NoteEditor, onOpen: (String) -> Unit, onAdd: () -> Unit) {
    val d = editor.details
    LazyColumn(contentPadding = PaddingValues(bottom = 24.dp)) {
        item {
            Row(Modifier.fillMaxWidth().padding(16.dp, 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    tr("Say how notes relate: a link with a type reads as a sentence."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                Spacer(Modifier.width(12.dp))
                FilledTonalButton(onClick = onAdd) {
                    Icon(Icons.Outlined.AddLink, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr("Add link"))
                }
            }
        }
        if (d.links.isEmpty() && d.backlinks.isEmpty()) {
            item {
                Text(
                    tr("No links yet. Write [[a title]] in the text, add one here, or look at the suggestions."),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 24.dp),
                )
            }
        }
        if (d.links.isNotEmpty()) {
            item { SectionLabel(tr("Links from this note")) }
            // The place is part of the key: with "allow duplicate links" two rows can be alike.
            itemsIndexed(d.links, key = { i, it -> "out$i ${it.id} ${it.type}" }) { _, link -> LinkRow(vm, editor, link, onOpen) }
        }
        if (d.backlinks.isNotEmpty()) {
            item { SectionLabel(tr("Backlinks")) }
            itemsIndexed(d.backlinks, key = { i, it -> "in$i ${it.id} ${it.type}" }) { _, link -> LinkRow(vm, editor, link, onOpen) }
        }
        if (d.implied.isNotEmpty()) {
            item { SectionLabel(tr("Implied links")) }
            itemsIndexed(d.implied, key = { i, it -> "via$i ${it.id} ${it.type}" }) { _, link -> LinkRow(vm, editor, link, onOpen) }
        }
        if (d.impliedCut) {
            item {
                Text(
                    tr("Only the nearest are listed: more links follow from these."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                )
            }
        }
    }
}

@Composable
fun SectionLabel(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.titleSmall,
        color = MaterialTheme.colorScheme.primary,
        modifier = Modifier.padding(start = 16.dp, top = 16.dp, bottom = 4.dp),
    )
}

@Composable
private fun LinkRow(vm: AppViewModel, editor: NoteEditor, link: LinkedNote, onOpen: (String) -> Unit) {
    var menu by remember { mutableStateOf(false) }
    var retyping by remember { mutableStateOf(false) }
    val src = if (link.outgoing) editor.id else link.id
    val dst = if (link.outgoing) link.id else editor.id
    ListItem(
        headlineContent = { Text(link.title, maxLines = 2, overflow = TextOverflow.Ellipsis) },
        supportingContent = {
            Text(
                when {
                    link.via.isNotEmpty() -> tr("{relation} · via {notes}", "relation" to link.label, "notes" to link.via)
                    link.unknown.isNotEmpty() -> link.label + " · " + tr("unknown type “{name}”", "name" to link.unknown)
                    link.fromText -> link.label + " · " + tr("written in the text")
                    else -> link.label
                },
                color = parseColor(link.color),
            )
        },
        leadingContent = {
            Icon(
                if (link.outgoing) Icons.AutoMirrored.Outlined.ArrowForward else Icons.AutoMirrored.Outlined.ArrowBack,
                null,
                tint = parseColor(link.color),
            )
        },
        trailingContent = {
            if (!link.fromText && link.via.isEmpty()) { // the others change with what they come from
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("Link options")) }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(
                            text = { Text(tr("Change type…")) },
                            leadingIcon = { Icon(Icons.Outlined.Edit, null) },
                            onClick = { menu = false; retyping = true },
                        )
                        if (vm.linkTypes.any { it.id == link.type && it.directed }) {
                            DropdownMenuItem(
                                text = { Text(tr("Reverse direction")) },
                                leadingIcon = { Icon(Icons.Outlined.SwapHoriz, null) },
                                onClick = { menu = false; editor.reverseLink(src, dst, link.type) },
                            )
                        }
                        DropdownMenuItem(
                            text = { Text(tr("Remove link")) },
                            leadingIcon = { Icon(Icons.Outlined.LinkOff, null) },
                            onClick = { menu = false; editor.removeLink(src, dst, link.type) },
                        )
                    }
                }
            }
        },
        colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent),
        modifier = Modifier.clickableRow { onOpen(link.id) },
    )
    if (retyping) {
        LinkTypeDialog(vm.linkTypes, link.type, onDismiss = { retyping = false }) { type ->
            editor.changeLinkType(src, dst, link.type, type)
        }
    }
}

private fun Modifier.clickableRow(onClick: () -> Unit): Modifier = this.clickable(onClick = onClick)

@Composable
private fun SuggestionsTab(vm: AppViewModel, editor: NoteEditor, onOpen: (String) -> Unit) {
    val found = editor.suggestions
    when {
        found == null -> Box(Modifier.fillMaxWidth().padding(48.dp), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        found.isEmpty() -> Text(
            tr("No suggestions for this note right now. They improve as you write and link more notes."),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(24.dp),
        )
        else -> LazyColumn(contentPadding = PaddingValues(bottom = 24.dp)) {
            item {
                Text(
                    tr("Notes that may belong with this one. Link or dismiss them: the suggestions learn from both."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp, 12.dp),
                )
            }
            items(found, key = { it.id }) { s ->
                ListItem(
                    headlineContent = { Text(s.title, maxLines = 2, overflow = TextOverflow.Ellipsis) },
                    supportingContent = {
                        Text(
                            tr("{percent}% likely", "percent" to (s.probability * 100).toInt()) +
                                if (s.reasons.isNotEmpty()) " · " + s.reasons.joinToString(", ") else "",
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                    },
                    leadingContent = { Icon(Icons.Outlined.AutoAwesome, null, tint = MaterialTheme.colorScheme.tertiary) },
                    trailingContent = {
                        Row {
                            IconButton(onClick = { editor.answerSuggestion(s.id, false) }) {
                                Icon(Icons.Filled.Close, tr("Dismiss"))
                            }
                            IconButton(onClick = { editor.answerSuggestion(s.id, true) }) {
                                Icon(Icons.Filled.Check, tr("Link"), tint = MaterialTheme.colorScheme.primary)
                            }
                        }
                    },
                    colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent),
                    modifier = Modifier.clickableRow { onOpen(s.id) },
                )
            }
        }
    }
}

@Composable
private fun CardsTab(editor: NoteEditor) {
    val cards = editor.details.cards
    var editing by remember { mutableStateOf<Card?>(null) } // a new card has no id
    var deleting by remember { mutableStateOf<Card?>(null) }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    tr("Flashcards come from the text (Q: and A: lines, {{c1::cloze}} deletions) or are added here."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                Spacer(Modifier.width(12.dp))
                FilledTonalButton(onClick = { editing = Card(front = "") }) {
                    Icon(Icons.Outlined.Add, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr("Add flashcard"))
                }
            }
        }
        if (cards.isEmpty()) {
            item {
                Text(
                    tr("This note has no flashcards."),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(vertical = 16.dp),
                )
            }
        }
        items(cards, key = { it.id ?: it.front.hashCode() }) { card ->
            CardItem(card, onEdit = { editing = card }, onDelete = { deleting = card })
        }
    }
    editing?.let { card ->
        CardDialog(card, onDismiss = { editing = null }) { front, back, kind ->
            editor.saveCard(front, back, kind, card.id)
        }
    }
    deleting?.let { card ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text(tr("Delete flashcard")) },
            text = { Text(tr("Delete this flashcard?")) },
            confirmButton = {
                TextButton(onClick = { card.id?.let(editor::deleteCard); deleting = null }) { Text(tr("Delete")) }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text(tr("Cancel")) } },
        )
    }
}

/** A flashcard: one made from the text says so; one added by hand opens for editing. */
@Composable
private fun CardItem(card: Card, onEdit: () -> Unit, onDelete: () -> Unit) {
    var menu by remember { mutableStateOf(false) }
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surfaceContainerHigh,
        onClick = { if (!card.fromText) onEdit() },
        enabled = !card.fromText,
    ) {
        Row(Modifier.fillMaxWidth().padding(start = 16.dp, top = 12.dp, bottom = 12.dp, end = 4.dp)) {
            Column(Modifier.weight(1f).padding(top = 4.dp, end = 8.dp)) {
                Text(card.front, style = MaterialTheme.typography.bodyLarge)
                if (card.back.isNotBlank()) {
                    HorizontalDivider(Modifier.padding(vertical = 8.dp), color = MaterialTheme.colorScheme.outlineVariant)
                    Text(card.back, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (card.fromText) {
                    Text(
                        tr("written in the text"),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                }
            }
            if (!card.fromText) {
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(
                            text = { Text(tr("Edit flashcard")) },
                            leadingIcon = { Icon(Icons.Outlined.Edit, null) },
                            onClick = { menu = false; onEdit() },
                        )
                        DropdownMenuItem(
                            text = { Text(tr("Delete flashcard")) },
                            leadingIcon = { Icon(Icons.Outlined.Delete, null) },
                            onClick = { menu = false; onDelete() },
                        )
                    }
                }
            }
        }
    }
}

/** Write a flashcard: question and answer, or a cloze whose {{c1::…}} are hidden in turn. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CardDialog(card: Card, onDismiss: () -> Unit, onSave: (String, String, String) -> Unit) {
    var kind by remember { mutableStateOf(card.kind) }
    var front by remember { mutableStateOf(card.textFront) }
    var back by remember { mutableStateOf(card.textBack) }
    val cloze = kind == "cloze"
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (card.id == null) tr("New flashcard") else tr("Edit flashcard")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                // A chip that doesn't fit goes to the next line whole, never wrapping its words.
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = !cloze, onClick = { kind = "basic" }, label = { Text(tr("Question and answer"), maxLines = 1) })
                    FilterChip(selected = cloze, onClick = { kind = "cloze" }, label = { Text(tr("Cloze deletion"), maxLines = 1) })
                }
                OutlinedTextField(
                    value = front,
                    onValueChange = { front = it },
                    label = { Text(tr("Front")) },
                    placeholder = if (cloze) ({ Text("{{c1::…}}") }) else null,
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = back,
                    onValueChange = { back = it },
                    label = { Text(if (cloze) tr("Extra (optional)") else tr("Back")) },
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(
                    tr("Markdown, [[links]] and images work on both sides. Cloze cards hide each {{c1::…}} in turn."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        },
        confirmButton = {
            TextButton(onClick = { onSave(front, back, kind); onDismiss() }, enabled = front.isNotBlank()) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** Pick a note by title: a search box over the vault's titles. */
@Composable
fun NotePickerDialog(title: String, exclude: String, onDismiss: () -> Unit, onPick: (TitleMatch) -> Unit) {
    var query by remember { mutableStateOf("") }
    var found by remember { mutableStateOf<List<TitleMatch>>(emptyList()) }
    LaunchedEffect(query) {
        delay(120)
        found = runCatching { Core.call<List<TitleMatch>>("titles", "prefix" to query, "limit" to 40, "exclude" to exclude) }
            .getOrDefault(emptyList())
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            Column {
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    leadingIcon = { Icon(Icons.Filled.Search, null) },
                    placeholder = { Text(tr("Search notes")) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                LazyColumn(Modifier.heightIn(max = 360.dp).padding(top = 8.dp)) {
                    items(found, key = { it.id }) { match ->
                        ListItem(
                            headlineContent = { Text(match.title, maxLines = 2, overflow = TextOverflow.Ellipsis) },
                            colors = ListItemDefaults.colors(containerColor = androidx.compose.ui.graphics.Color.Transparent),
                            modifier = Modifier.clickableRow { onPick(match); onDismiss() },
                        )
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** Choose a link type, each shown in its colour. */
@Composable
fun LinkTypeDialog(types: List<LinkType>, current: String, onDismiss: () -> Unit, onPick: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Link type")) },
        text = {
            LazyColumn(Modifier.heightIn(max = 400.dp)) {
                items(types, key = { it.id }) { type ->
                    Row(
                        Modifier.fillMaxWidth().clickableRow { onPick(type.id); onDismiss() }.padding(vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = type.id == current, onClick = { onPick(type.id); onDismiss() })
                        Surface(color = parseColor(type.color), shape = CircleShape, modifier = Modifier.size(10.dp)) {}
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(type.label, style = MaterialTheme.typography.bodyLarge)
                            if (type.directed && type.inverseLabel.isNotBlank() && type.inverseLabel != type.label) {
                                Text(
                                    tr("Seen from the other note: {name}", "name" to type.inverseLabel),
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** Pick a note, then a link type. */
@Composable
fun AddLinkDialog(vm: AppViewModel, from: String, onDismiss: () -> Unit, onAdd: (TitleMatch, String) -> Unit) {
    var target by remember { mutableStateOf<TitleMatch?>(null) }
    val chosen = target
    if (chosen == null) {
        NotePickerDialog(tr("Link to a note"), from, onDismiss = { if (target == null) onDismiss() }) { target = it }
    } else {
        LinkTypeDialog(vm.linkTypes, "related", onDismiss = onDismiss) { type -> onAdd(chosen, type) }
    }
}
