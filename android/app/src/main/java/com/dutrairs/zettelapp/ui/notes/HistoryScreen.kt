package com.dutrairs.zettelapp.ui.notes

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Undo
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Restore
import androidx.compose.material.icons.outlined.SyncProblem
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.VerticalDivider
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.ActivityLog
import com.dutrairs.zettelapp.core.ActivityRow
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Count
import com.dutrairs.zettelapp.core.NoteVersion
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.SyncConflict
import com.dutrairs.zettelapp.core.VersionDetail
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.ConfirmDialog
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** A journal time in the device's time zone and locale, as the desktop's history shows it. */
fun journalTime(iso: String): String = runCatching {
    OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.systemDefault())
        .format(DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT))
}.getOrDefault(iso)

/**
 * Text compared word by word, marked as git's word diff writes it — [-removed-] and {+added+} —
 * so the change is in the words themselves, not only in colour or a line through them (TalkBack
 * reads the marks). Spaces at a run's ends stay outside its marks.
 */
fun diffText(runs: List<List<String>>, removed: Color, added: Color): AnnotatedString = buildAnnotatedString {
    for (run in runs) {
        val op = run.getOrNull(0) ?: continue
        val text = run.getOrNull(1) ?: continue
        if (op == "=") {
            append(text)
            continue
        }
        val core = text.trim().ifEmpty { text }
        val lead = if (core != text) text.substring(0, text.length - text.trimStart().length) else ""
        val trail = if (core != text) text.substring(text.trimEnd().length) else ""
        append(lead)
        if (op == "-") {
            withStyle(SpanStyle(color = removed, textDecoration = TextDecoration.LineThrough)) { append("[-$core-]") }
        } else {
            withStyle(SpanStyle(color = added, textDecoration = TextDecoration.Underline)) { append("{+$core+}") }
        }
        append(trail)
    }
}

/** The colour for added words: a green that reads on the theme's surface. */
@Composable
private fun addedColor(): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color(0xFF7DD69B) else Color(0xFF1B7F3B)

private fun Color.luminance(): Float = 0.2126f * red + 0.7152f * green + 0.0722f * blue

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PageScaffold(
    title: String,
    subtitle: String = "",
    onBack: () -> Unit,
    actions: @Composable () -> Unit = {},
    fab: @Composable () -> Unit = {},
    content: @Composable (PaddingValues) -> Unit,
) {
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(title)
                        if (subtitle.isNotEmpty()) {
                            Text(subtitle, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                        }
                    }
                },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) } },
                actions = { actions() },
            )
        },
        floatingActionButton = fab,
        content = content,
    )
}

// --- a note's history -------------------------------------------------------

/**
 * A note's versions, newest first, each compared with the one before it, and *Restore this
 * version* (the desktop's Edit ▸ Note History…). On a wide screen the list and the change sit
 * side by side; on a phone a version opens over the list.
 */
@Composable
fun NoteHistoryScreen(vm: AppViewModel, noteId: String, onBack: () -> Unit) {
    val editor = remember(noteId) { vm.editor(noteId) }
    var versions by remember { mutableStateOf<List<NoteVersion>?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var chosen by rememberSaveable { mutableStateOf<Long?>(null) }
    var confirm by remember { mutableStateOf<NoteVersion?>(null) }
    LaunchedEffect(reload) {
        versions = try { Core.call("note_history", "note_id" to noteId) } catch (e: CoreException) { vm.say(e.message ?: ""); emptyList() }
    }
    val list = versions
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val wide = maxWidth >= 720.dp
        val open = list?.firstOrNull { it.id == chosen } ?: if (wide) list?.firstOrNull() else null
        BackHandler(enabled = !wide && open != null) { chosen = null }
        PageScaffold(
            title = tr("History"),
            subtitle = editor.doc?.title?.ifBlank { tr("Untitled") } ?: "",
            onBack = { if (!wide && open != null) chosen = null else onBack() },
            fab = {
                if (open != null && open.restorable) {
                    ExtendedFloatingActionButton(
                        onClick = { confirm = open },
                        icon = { Icon(Icons.Outlined.Restore, null) },
                        text = { Text(tr("Restore this version")) },
                    )
                }
            },
        ) { padding ->
            when {
                list == null -> Loading(Modifier.padding(padding))
                list.isEmpty() -> EmptyState(Icons.Outlined.History, tr("This note has no history yet."), modifier = Modifier.padding(padding))
                wide -> Row(Modifier.padding(padding).fillMaxSize()) {
                    VersionList(list, open?.id, { chosen = it.id }, Modifier.width(340.dp).fillMaxHeight())
                    VerticalDivider()
                    if (open != null) VersionView(noteId, open, Modifier.weight(1f))
                }
                open != null -> VersionView(noteId, open, Modifier.padding(padding))
                else -> VersionList(list, null, { chosen = it.id }, Modifier.padding(padding).fillMaxSize())
            }
        }
    }
    confirm?.let { version ->
        ConfirmDialog(
            tr("Restore this version"),
            tr("Put this version of the note back? The current text stays in the history, so you can come back to it."),
            tr("Restore"),
            onConfirm = {
                vm.launchCore {
                    Core.call<com.dutrairs.zettelapp.core.NoteDoc>("restore_version", "note_id" to noteId, "change_id" to version.id)
                    vm.reloadOpenNotes()
                    chosen = null
                    reload++
                }
            },
            onDismiss = { confirm = null },
        )
    }
}

@Composable
private fun VersionList(list: List<NoteVersion>, selected: Long?, onPick: (NoteVersion) -> Unit, modifier: Modifier) {
    LazyColumn(modifier, contentPadding = PaddingValues(bottom = 96.dp)) {
        items(list, key = { it.id }) { version ->
            val chosen = version.id == selected
            ListItem(
                headlineContent = {
                    Text(journalTime(version.at) + if (version.current) " · " + tr("Current version") else "")
                },
                supportingContent = { Text("${version.who} · ${version.what}") },
                colors = if (chosen) ListItemDefaults.colors(containerColor = MaterialTheme.colorScheme.secondaryContainer)
                else ListItemDefaults.colors(),
                modifier = Modifier.clickable(role = Role.Button) { onPick(version) },
            )
        }
    }
}

@Composable
private fun VersionView(noteId: String, version: NoteVersion, modifier: Modifier) {
    var detail by remember(version.id) { mutableStateOf<VersionDetail?>(null) }
    LaunchedEffect(version.id) {
        detail = runCatching { Core.call<VersionDetail>("note_version", "note_id" to noteId, "change_id" to version.id) }
            .getOrDefault(VersionDetail())
    }
    val shown = detail ?: return Loading(modifier)
    val removed = MaterialTheme.colorScheme.error
    val added = addedColor()
    Box(modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        SelectionContainer {
            Column(
                Modifier.widthIn(max = 760.dp).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 120.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    "${journalTime(version.at)} · ${version.who} · ${version.what}",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                if (shown.title.isNotEmpty()) Text(shown.title, style = MaterialTheme.typography.titleLarge)
                shown.summary.forEach { Text(it, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium) }
                Text(diffText(shown.runs, removed, added), style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}

// --- the Activity page --------------------------------------------------------

private val FILTERS = listOf<Pair<String, String?>>(
    "Everyone" to null,
    "You" to "user",
    "AI agents" to "mcp",
    "Other devices" to "sync",
    "Imports" to "import",
)

/**
 * The vault's history, newest first, with *Undo this batch*, and the sync conflicts to settle
 * (the desktop's Activity page; approving an AI agent's changes stays there, as the MCP server
 * runs on the desktop).
 */
@OptIn(ExperimentalMaterial3Api::class) // PrimaryTabRow
@Composable
fun ActivityScreen(vm: AppViewModel, twoPane: Boolean, onBack: () -> Unit) {
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var actor by rememberSaveable { mutableStateOf<String?>(null) }
    var log by remember { mutableStateOf<ActivityLog?>(null) }
    var conflicts by remember { mutableStateOf<List<SyncConflict>?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var undoing by remember { mutableStateOf<Pair<ActivityRow, Int>?>(null) }
    val context = LocalContext.current
    LaunchedEffect(actor, reload, vm.generation) {
        log = try { Core.call("activity", "actor" to actor) } catch (e: CoreException) { vm.say(e.message ?: ""); ActivityLog() }
        conflicts = runCatching { Core.call<List<SyncConflict>>("conflicts") }.getOrDefault(emptyList())
    }
    PageScaffold(
        title = tr("Activity"),
        onBack = onBack,
        actions = {
            if (tab == 0 && !log?.rows.isNullOrEmpty()) {
                IconButton(onClick = {
                    val text = log!!.rows.joinToString("\n") { "[${journalTime(it.at)}] ${it.who}: ${describe(it)}" }
                    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    clipboard.setPrimaryClip(ClipData.newPlainText(tr("History"), text))
                    vm.say(tr("History copied."))
                }) { Icon(Icons.Outlined.ContentCopy, tr("Copy as text")) }
            }
        },
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            PrimaryTabRow(selectedTabIndex = tab) {
                Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text(tr("History")) })
                Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text(tr("Conflicts ({n})", "n" to (conflicts?.size ?: 0))) })
            }
            if (tab == 0) {
                HistoryList(
                    log,
                    actor,
                    onActor = { actor = it },
                    onOpen = { id -> if (twoPane) vm.back(); vm.openNote(id, twoPane) },
                    onUndo = { row ->
                        vm.launchCore { undoing = row to Core.call<Count>("batch_size", "batch" to row.batch).count }
                    },
                )
            } else {
                ConflictList(conflicts) { conflict, keepMine ->
                    vm.launchCore {
                        Core.call<Ok>("resolve_conflict", "change_id" to conflict.id, "keep_mine" to keepMine)
                        vm.reloadOpenNotes()
                        reload++
                    }
                }
            }
        }
    }
    undoing?.let { (row, count) ->
        ConfirmDialog(
            tr("Undo this batch"),
            trn(
                "Undo {n} change made together with this one? Notes it created go to the trash, edited notes get their earlier text back (later edits stay in their history), and links come and go back.",
                "Undo {n} changes made together with this one? Notes they created go to the trash, edited notes get their earlier text back (later edits stay in their history), and links come and go back.",
                count,
            ),
            tr("Undo"),
            onConfirm = {
                vm.launchCore {
                    Core.call<Count>("undo_batch", "batch" to row.batch)
                    vm.reloadOpenNotes()
                    reload++
                }
            },
            onDismiss = { undoing = null },
        )
    }
}

private fun describe(row: ActivityRow): String = buildString {
    append(row.what)
    if (row.undone) append(" · ").append(tr("undone"))
    if (row.conflict) append(" · ").append(tr("conflict"))
}

@Composable
private fun HistoryList(
    log: ActivityLog?,
    actor: String?,
    onActor: (String?) -> Unit,
    onOpen: (String) -> Unit,
    onUndo: (ActivityRow) -> Unit,
) {
    // The chips line up with the list, which stays a readable width on a wide screen.
    Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
        LazyRow(
            Modifier.widthIn(max = 840.dp).fillMaxWidth(),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(FILTERS) { (label, key) ->
                FilterChip(selected = actor == key, onClick = { onActor(key) }, label = { Text(tr(label)) })
            }
        }
        when {
            log == null -> Loading()
            log.rows.isEmpty() -> EmptyState(Icons.Outlined.History, tr("No changes yet"))
            else -> LazyColumn(Modifier.widthIn(max = 840.dp).fillMaxWidth(), contentPadding = PaddingValues(bottom = 24.dp)) {
                items(log.rows, key = { it.id }) { row -> HistoryRow(row, { onOpen(row.note) }, onUndo) }
            }
        }
    }
}

@Composable
private fun HistoryRow(row: ActivityRow, open: () -> Unit, onUndo: (ActivityRow) -> Unit) {
    var menu by remember { mutableStateOf(false) }
    ListItem(
        headlineContent = { Text(describe(row)) },
        supportingContent = { Text("${journalTime(row.at)} · ${row.who}") },
        trailingContent = {
            if (row.note.isNotEmpty() || row.canUndo) {
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        if (row.note.isNotEmpty()) {
                            DropdownMenuItem(
                                text = { Text(tr("Open note")) },
                                leadingIcon = { Icon(Icons.Outlined.OpenInNew, null) },
                                onClick = { menu = false; open() },
                            )
                        }
                        if (row.canUndo) {
                            DropdownMenuItem(
                                text = { Text(tr("Undo this batch")) },
                                leadingIcon = { Icon(Icons.AutoMirrored.Outlined.Undo, null) },
                                onClick = { menu = false; onUndo(row) },
                            )
                        }
                    }
                }
            }
        },
        modifier = if (row.note.isNotEmpty()) Modifier.clickable(role = Role.Button, onClick = open) else Modifier,
    )
}

@Composable
private fun ConflictList(conflicts: List<SyncConflict>?, onResolve: (SyncConflict, Boolean) -> Unit) {
    when {
        conflicts == null -> Loading()
        conflicts.isEmpty() -> EmptyState(Icons.Outlined.SyncProblem, tr("No conflicts."))
        else -> {
            val removed = MaterialTheme.colorScheme.error
            val added = addedColor()
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                LazyColumn(
                    Modifier.widthIn(max = 840.dp).fillMaxWidth(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    item {
                        Text(
                            tr("Another device changed these notes while they were being edited here. Its edit was the later one, so it won on every device. Keep it, or put yours back. The comparison goes from your edit to theirs."),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    items(conflicts, key = { it.id }) { conflict ->
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text(conflict.title, style = MaterialTheme.typography.titleMedium)
                                Text(journalTime(conflict.at), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                SelectionContainer { Text(diffText(conflict.runs, removed, added), style = MaterialTheme.typography.bodyMedium) }
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedButton(onClick = { onResolve(conflict, true) }) { Text(tr("Keep mine")) }
                                    FilledTonalButton(onClick = { onResolve(conflict, false) }) { Text(tr("Keep theirs")) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
