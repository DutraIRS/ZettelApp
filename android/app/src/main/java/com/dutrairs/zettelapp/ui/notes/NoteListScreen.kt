package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.EventNote
import androidx.compose.material.icons.automirrored.outlined.Label
import androidx.compose.material.icons.automirrored.outlined.Sort
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.Alarm
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Circle
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.DeviceHub
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.SearchOff
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.Style
import androidx.compose.material.icons.outlined.StickyNote2
import androidx.compose.material.icons.outlined.ThumbDown
import androidx.compose.material.icons.outlined.ThumbUp
import androidx.compose.material.icons.outlined.Title
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SearchBarDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.LabelledFab
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.BottomBarRoom
import com.dutrairs.zettelapp.core.NoteRow
import com.dutrairs.zettelapp.core.TagCount
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.CradleHalfWidth
import com.dutrairs.zettelapp.ui.NewNoteButton
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.Selection
import com.dutrairs.zettelapp.ui.components.SelectionBar
import com.dutrairs.zettelapp.ui.components.TagLabel
import com.dutrairs.zettelapp.ui.components.friendlyDate
import com.dutrairs.zettelapp.ui.components.tagColor

/**
 * The notes list. On a phone ([docked]) the New note button sits in the bottom bar, and with a
 * side rail at its top; elsewhere ([newNoteButton]) the list keeps it in its corner. With the
 * option on, Ask your notes takes that corner.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NoteListScreen(
    vm: AppViewModel,
    twoPane: Boolean,
    docked: Boolean = false,
    newNoteButton: Boolean = !docked,
    modifier: Modifier = Modifier,
) {
    val listState = rememberLazyListState()
    val expandedFab by remember { derivedStateOf { listState.firstVisibleItemIndex == 0 } }
    // What covers the bottom of the list: the corner's buttons with their margins, or half of the docked one.
    val corner = listOf(newNoteButton, vm.askButton).count { it }
    val bottom = when {
        docked -> if (vm.askButton) 96.dp else 56.dp
        corner == 2 -> 164.dp
        corner == 1 -> 96.dp
        else -> 24.dp
    }
    val picking = remember { Selection() }
    LaunchedEffect(vm.notes) { picking.keepOnly(vm.notes.map { it.id }) }
    LaunchedEffect(picking.active) { vm.picking = picking.active }
    DisposableEffect(Unit) { onDispose { vm.picking = false } }
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        modifier = modifier,
        contentWindowInsets = WindowInsets(0),
        topBar = { if (picking.active) PickedBar(vm, picking) else SearchHeader(vm) },
        bottomBar = { BottomBarRoom() },
        floatingActionButton = {
            Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (newNoteButton && !picking.active) NewNoteButton(vm, twoPane)
                if (vm.askButton) AskButton(vm, expandedFab, docked)
            }
        },
    ) { padding ->
        // The list runs on behind a phone's bar (the bottom of padding) and scrolls clear of it.
        val barRoom = padding.calculateBottomPadding()
        Column(Modifier.padding(top = padding.calculateTopPadding()).fillMaxSize()) {
            TagFilterRow(vm)
            when {
                !vm.notesLoaded -> Loading(Modifier.padding(bottom = barRoom))
                vm.notes.isEmpty() && (vm.query.isNotBlank() || vm.tagFilter.isNotEmpty()) -> EmptyState(
                    Icons.Outlined.SearchOff,
                    tr("No notes found"),
                    if (vm.query.isNotBlank()) tr("Nothing matches “{query}”.", "query" to vm.query) else "",
                    Modifier.padding(bottom = barRoom),
                )
                vm.notes.isEmpty() -> EmptyState(
                    Icons.Outlined.StickyNote2,
                    tr("No notes yet"),
                    tr("Write one idea per note, then link it to the notes it belongs with."),
                    Modifier.padding(bottom = barRoom),
                )
                else -> LazyColumn(
                    state = listState,
                    contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 4.dp, bottom = bottom + barRoom),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    item(key = "count") {
                        Text(
                            trn("{n} note", "{n} notes", vm.notes.size),
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(start = 8.dp, top = 4.dp, bottom = 6.dp),
                        )
                    }
                    items(vm.notes, key = { it.id }) { row ->
                        NoteCard(
                            row,
                            selected = twoPane && vm.selectedNote == row.id && !picking.active,
                            query = vm.query,
                            picked = if (picking.active) row.id in picking else null,
                            onLongClick = { picking.toggle(row.id) },
                        ) {
                            if (picking.active) picking.toggle(row.id) else vm.openNote(row.id, twoPane)
                        }
                    }
                }
            }
        }
    }
}

/** The search header's height below the status bar: the field and its margins. */
private val SearchHeaderHeight = 68.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SearchHeader(vm: AppViewModel) {
    var menu by remember { mutableStateOf(false) }
    var sortMenu by remember { mutableStateOf(false) }
    Box(
        Modifier.fillMaxWidth().statusBarsPadding().height(SearchHeaderHeight).padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 4.dp),
    ) {
        // The field alone has no container: give it the search bar's pill.
        Surface(shape = SearchBarDefaults.inputFieldShape, color = MaterialTheme.colorScheme.surfaceContainerHigh) {
        SearchBarDefaults.InputField(
            query = vm.query,
            onQueryChange = vm::search,
            onSearch = {},
            expanded = false,
            onExpandedChange = {},
            placeholder = { Text(tr("Search notes")) },
            leadingIcon = { Icon(Icons.Filled.Search, null) },
            trailingIcon = {
                Row {
                    if (vm.query.isNotEmpty()) {
                        IconButton(onClick = { vm.search("") }) { Icon(Icons.Filled.Close, tr("Clear the search")) }
                    }
                    Box {
                        IconButton(onClick = { sortMenu = true }) { Icon(Icons.AutoMirrored.Outlined.Sort, tr("Sort")) }
                        SortMenu(vm, sortMenu) { sortMenu = false }
                    }
                    Box {
                        IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                        MoreMenu(vm, menu) { menu = false }
                    }
                }
            },
            modifier = Modifier.fillMaxWidth(),
        )
        }
    }
}

/** What can be done with the picked notes, as the desktop's menu for several: duplicate them or trash them. */
@Composable
private fun PickedBar(vm: AppViewModel, picking: Selection) {
    // As tall as the search header it replaces, so the tags and the list below stay put.
    SelectionBar(picking, vm.notes.map { it.id }, height = SearchHeaderHeight) {
        val n = picking.ids.size
        // The desktop's Relevant result / Not a relevant result, on search results.
        if (vm.adaptiveSearch && vm.query.isNotBlank()) {
            IconButton(onClick = { vm.searchFeedback(picking.ids.toList(), true); picking.clear() }) {
                Icon(Icons.Outlined.ThumbUp, tr("Relevant result"))
            }
            IconButton(onClick = { vm.searchFeedback(picking.ids.toList(), false); picking.clear() }) {
                Icon(Icons.Outlined.ThumbDown, tr("Not a relevant result"))
            }
        }
        IconButton(onClick = { vm.duplicateNotes(picking.ids.toList()); picking.clear() }) {
            Icon(Icons.Outlined.ContentCopy, trn("Duplicate {n} note", "Duplicate {n} notes", n))
        }
        IconButton(onClick = { vm.trashNotes(picking.ids.toList()); picking.clear() }) {
            Icon(Icons.Outlined.Delete, trn("Move {n} note to Trash", "Move {n} notes to Trash", n))
        }
    }
}

@Composable
private fun SortMenu(vm: AppViewModel, expanded: Boolean, onDismiss: () -> Unit) {
    // The last two order the list around the note opened last, so each says so under its name.
    val choices = listOf(
        SortChoice("modified", Icons.Outlined.History, tr("Last edited")),
        SortChoice("created", Icons.AutoMirrored.Outlined.EventNote, tr("Created")),
        SortChoice("title", Icons.Outlined.Title, tr("Title")),
        SortChoice("links", Icons.Outlined.Hub, tr("Most linked")),
        SortChoice("meaning", Icons.Outlined.AutoAwesome, tr("Closest in meaning"), tr("To the last note opened")),
        SortChoice("distance", Icons.Outlined.DeviceHub, tr("Fewest links away"), tr("From the last note opened")),
    )
    DropdownMenu(expanded = expanded, onDismissRequest = onDismiss) {
        choices.forEachIndexed { index, choice ->
            if (choice.detail.isNotEmpty() && choices[index - 1].detail.isEmpty()) HorizontalDivider()
            DropdownMenuItem(
                text = {
                    Column {
                        Text(choice.title)
                        if (choice.detail.isNotEmpty()) {
                            Text(choice.detail, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                },
                onClick = { onDismiss(); vm.changeSort(choice.key) },
                // Two lines fill the row: a margin keeps two such rows from reading as one.
                modifier = if (choice.detail.isEmpty()) Modifier else Modifier.padding(vertical = 4.dp),
                leadingIcon = { Icon(choice.icon, null) },
                trailingIcon = { if (vm.sort == choice.key) Icon(Icons.Filled.Check, null) },
            )
        }
        if (vm.query.isNotBlank()) {
            HorizontalDivider()
            Text(
                tr("A search lists the best matches first."),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp).widthIn(max = 280.dp),
            )
        }
    }
}

/** One way to order the list: its setting, an icon that tells it apart, its name and, where it needs one, a line more. */
private data class SortChoice(val key: String, val icon: ImageVector, val title: String, val detail: String = "")

@Composable
private fun MoreMenu(vm: AppViewModel, expanded: Boolean, onDismiss: () -> Unit) {
    DropdownMenu(expanded = expanded, onDismissRequest = onDismiss) {
        listOf(
            Triple(Icons.Outlined.AutoAwesome, tr("Ask your notes"), Route.Ask),
            Triple(Icons.Outlined.History, tr("Activity"), Route.Activity),
            Triple(Icons.Outlined.Delete, tr("Trash"), Route.Trash),
            Triple(Icons.AutoMirrored.Outlined.Label, tr("Tags and concepts"), Route.Tags),
            Triple(Icons.Outlined.Style, tr("Link types"), Route.LinkTypes),
            Triple(Icons.Outlined.Settings, tr("Settings"), Route.Settings),
            Triple(Icons.Outlined.Info, tr("About ZettelApp"), Route.About),
        ).forEach { (icon, label, route) ->
            DropdownMenuItem(
                text = { Text(label) },
                leadingIcon = { Icon(icon, null) },
                onClick = { onDismiss(); if (route is Route.Ask) vm.openAsk() else vm.push(route) },
            )
        }
    }
}

/**
 * Ask your notes in the list's corner: where New note was before it moved into the phone's bar.
 * Over the phone's bar it reaches from the screen's margin to where the bar's cradle starts.
 */
@Composable
private fun AskButton(vm: AppViewModel, expanded: Boolean, docked: Boolean) {
    if (!docked) {
        LabelledFab(tr("Ask your notes"), Icons.Outlined.AutoAwesome, { vm.openAsk() }, expanded)
        return
    }
    val width = LocalConfiguration.current.screenWidthDp.dp / 2 - CradleHalfWidth - 16.dp
    FloatingActionButton(onClick = { vm.openAsk() }, modifier = Modifier.width(width)) {
        Row(
            Modifier.padding(horizontal = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.AutoAwesome, null)
            Text(tr("Ask AI"), maxLines = 1, overflow = TextOverflow.Ellipsis) // short: the corner is narrow
        }
    }
}

@Composable
private fun TagFilterRow(vm: AppViewModel) {
    val chosen = vm.tagFilter.toSet()
    // A tag only in the ontology is on no note, yet it can be the filter: show it so it can be cleared.
    val known = vm.tags.map { it.tag }.toSet()
    val all = chosen.filter { it !in known }.map { TagCount(it, 0) } + vm.tags
    if (all.isEmpty()) return
    val ordered = all.sortedByDescending { it.tag in chosen }
    // A chosen tag moves to the front: the strip follows it there. Tapping one leaves the search box.
    val row = rememberLazyListState()
    val focus = LocalFocusManager.current
    LaunchedEffect(chosen) { if (chosen.isNotEmpty()) row.animateScrollToItem(0) }
    LazyRow(
        state = row,
        contentPadding = PaddingValues(horizontal = 16.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth().padding(bottom = 4.dp),
    ) {
        if (chosen.size >= 2) {
            item(key = "match") {
                FilterChip(
                    selected = vm.matchAllTags,
                    onClick = { focus.clearFocus(); vm.matchAllTags = !vm.matchAllTags; vm.refreshNotes() },
                    label = { Text(if (vm.matchAllTags) tr("All of these") else tr("Any of these")) },
                )
            }
        }
        items(ordered, key = { it.tag }) { tag ->
            val selected = tag.tag in chosen
            FilterChip(
                selected = selected,
                onClick = { focus.clearFocus(); vm.toggleTag(tag.tag) },
                label = { Text("#${tag.tag}") },
                leadingIcon = if (selected) {
                    { Icon(Icons.Filled.Check, null, Modifier.size(FilterChipDefaults.IconSize)) }
                } else {
                    { Dot(tagColor(tag.tag)) }
                },
                trailingIcon = {
                    Text(
                        "${tag.count}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                },
            )
        }
    }
}

@Composable
private fun Dot(color: androidx.compose.ui.graphics.Color) {
    Surface(color = color, shape = RoundedCornerShape(50), modifier = Modifier.size(8.dp)) {}
}

/**
 * A note in the list. [picked] is null unless notes are being picked for a bulk action; then
 * it says whether this one is, and a tap picks or drops it. A long press calls [onLongClick].
 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun NoteCard(
    row: NoteRow,
    selected: Boolean,
    query: String = "",
    picked: Boolean? = null,
    onLongClick: (() -> Unit)? = null,
    onClick: () -> Unit,
) {
    val shape = RoundedCornerShape(16.dp)
    val highlighted = selected || picked == true
    val pickedText = tr("Selected")
    Surface(
        shape = shape,
        color = if (highlighted) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surfaceContainerLow,
        modifier = Modifier.fillMaxWidth().clip(shape)
            .combinedClickable(onClick = onClick, onLongClick = onLongClick)
            .semantics { if (picked != null) { this.selected = picked; if (picked) stateDescription = pickedText } },
    ) {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 14.dp)) {
            // The check mark at the end, so picking leaves the titles where they were.
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    row.title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                if (picked != null) {
                    Icon(
                        if (picked) Icons.Filled.CheckCircle else Icons.Outlined.Circle,
                        null,
                        Modifier.padding(start = 12.dp).size(22.dp),
                        tint = if (picked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline,
                    )
                }
            }
            if (row.snippet.isNotBlank()) {
                Spacer(Modifier.height(2.dp))
                Text(
                    row.snippet,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            if (row.meaning) {
                // Why a search shows a note without the words searched for.
                Spacer(Modifier.height(4.dp))
                Text(tr("≈ similar meaning"), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
            }
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                row.tags.take(3).forEach { TagLabel(it) }
                if (row.tags.size > 3) {
                    Text("+${row.tags.size - 3}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.weight(1f))
                if (row.alarm) Icon(Icons.Outlined.Alarm, tr("Has an alarm"), Modifier.size(14.dp), tint = MaterialTheme.colorScheme.primary)
                if (row.links > 0) Meta(Icons.Outlined.Link, row.links.toString(), trn("{n} link", "{n} links", row.links))
                if (row.cards > 0) Meta(Icons.Outlined.Style, row.cards.toString(), trn("{n} flashcard", "{n} flashcards", row.cards))
                Text(
                    friendlyDate(row.modified),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
private fun Meta(icon: androidx.compose.ui.graphics.vector.ImageVector, text: String, description: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, description, Modifier.size(14.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.width(2.dp))
        Text(text, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
