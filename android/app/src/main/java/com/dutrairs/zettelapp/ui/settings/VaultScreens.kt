package com.dutrairs.zettelapp.ui.settings

import androidx.compose.material.icons.outlined.RestartAlt
import androidx.compose.material.icons.outlined.Flag
import com.dutrairs.zettelapp.core.trMenu
import androidx.compose.material.icons.outlined.BugReport
import androidx.compose.material.icons.outlined.SystemUpdate
import androidx.compose.material.icons.automirrored.outlined.HelpOutline
import android.os.Build
import android.content.Context
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.Circle
import androidx.compose.material3.ListItemDefaults
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import com.dutrairs.zettelapp.ui.components.LabelledFab
import com.dutrairs.zettelapp.ui.components.Selection
import com.dutrairs.zettelapp.ui.components.SelectionBar
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Label
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.outlined.Code
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.DeleteForever
import androidx.compose.material.icons.outlined.DeleteSweep
import androidx.compose.material.icons.outlined.Favorite
import androidx.compose.material.icons.outlined.Policy
import androidx.compose.material.icons.outlined.RestoreFromTrash
import androidx.compose.material.icons.outlined.Style
import androidx.compose.material3.AlertDialog
import com.dutrairs.zettelapp.ui.graph.GraphCanvas
import com.dutrairs.zettelapp.core.GraphData
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.LinkType
import com.dutrairs.zettelapp.core.NoteRow
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.TagRelation
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Tab
import com.dutrairs.zettelapp.ui.components.ConfirmDialog
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.friendlyDate
import com.dutrairs.zettelapp.ui.components.tagColor
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import com.dutrairs.zettelapp.ui.theme.parseColor
import kotlinx.serialization.json.JsonElement

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun SubScreen(
    title: String,
    onBack: () -> Unit,
    actions: @Composable () -> Unit = {},
    fab: @Composable () -> Unit = {},
    replacedBar: (@Composable () -> Unit)? = null, // shown instead of the title bar, while notes are picked
    content: @Composable (PaddingValues) -> Unit,
) {
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            if (replacedBar != null) replacedBar() else TopAppBar(
                title = { Text(title) },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) } },
                actions = { actions() },
            )
        },
        floatingActionButton = fab,
        content = content,
    )
}

// --- the trash -------------------------------------------------------------

@OptIn(ExperimentalFoundationApi::class)
@Composable
fun TrashScreen(vm: AppViewModel, onBack: () -> Unit) {
    var rows by remember { mutableStateOf<List<NoteRow>?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var confirmEmpty by remember { mutableStateOf(false) }
    var confirmPurge by remember { mutableStateOf<List<NoteRow>?>(null) }
    val picking = remember { Selection() }
    LaunchedEffect(reload) {
        rows = try { Core.call("list_notes", "trash" to true) } catch (e: CoreException) { vm.say(e.message ?: ""); emptyList() }
        picking.keepOnly(rows.orEmpty().map { it.id })
    }
    fun act(method: String, ids: List<String>) = vm.launchCore {
        for (id in ids) Core.call<Ok>(method, "note_id" to id)
        picking.clear()
        reload++
        vm.refreshAll()
    }
    SubScreen(
        tr("Trash"),
        onBack,
        actions = {
            if (!rows.isNullOrEmpty()) {
                TextButton(onClick = { confirmEmpty = true }) { Text(tr("Empty trash")) }
            }
        },
        replacedBar = if (!picking.active) null else {
            {
                SelectionBar(picking, rows.orEmpty().map { it.id }) {
                    val n = picking.ids.size
                    IconButton(onClick = { act("restore_note", picking.ids.toList()) }) {
                        Icon(Icons.Outlined.RestoreFromTrash, trn("Restore {n} note", "Restore {n} notes", n))
                    }
                    IconButton(onClick = { confirmPurge = rows.orEmpty().filter { it.id in picking } }) {
                        Icon(Icons.Outlined.DeleteForever, trn("Delete {n} note permanently…", "Delete {n} notes permanently…", n))
                    }
                }
            }
        },
    ) { padding ->
        val list = rows
        when {
            list == null -> Loading(Modifier.padding(padding))
            list.isEmpty() -> EmptyState(Icons.Outlined.Delete, tr("The trash is empty"), tr("Notes you delete wait here until you empty it."), Modifier.padding(padding))
            else -> LazyColumn(Modifier.padding(padding), contentPadding = PaddingValues(bottom = 24.dp)) {
                items(list, key = { it.id }) { row ->
                    val picked = row.id in picking
                    val pickedText = tr("Selected")
                    ListItem(
                        headlineContent = { Text(row.title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        supportingContent = { Text(deletedWhen(row.modified)) },
                        leadingContent = if (!picking.active) null else {
                            {
                                Icon(
                                    if (picked) Icons.Filled.CheckCircle else Icons.Outlined.Circle,
                                    null,
                                    tint = if (picked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline,
                                )
                            }
                        },
                        trailingContent = {
                            if (!picking.active) {
                                Row {
                                    IconButton(onClick = { act("restore_note", listOf(row.id)) }) { Icon(Icons.Outlined.RestoreFromTrash, tr("Restore")) }
                                    IconButton(onClick = { confirmPurge = listOf(row) }) {
                                        Icon(Icons.Outlined.DeleteForever, tr("Delete forever"), tint = MaterialTheme.colorScheme.error)
                                    }
                                }
                            }
                        },
                        colors = if (picked) ListItemDefaults.colors(containerColor = MaterialTheme.colorScheme.secondaryContainer) else ListItemDefaults.colors(),
                        modifier = Modifier
                            .combinedClickable(
                                onClick = { if (picking.active) picking.toggle(row.id) },
                                onLongClick = { picking.toggle(row.id) },
                            )
                            .semantics { if (picking.active) { selected = picked; if (picked) stateDescription = pickedText } },
                    )
                }
            }
        }
    }
    if (confirmEmpty) {
        ConfirmDialog(
            tr("Empty the trash?"),
            trn("{n} note will be deleted for good. This can’t be undone.", "{n} notes will be deleted for good. This can’t be undone.", rows?.size ?: 0),
            tr("Empty trash"),
            destructive = true,
            onConfirm = { vm.launchCore { Core.call<JsonElement>("empty_trash"); reload++; vm.refreshAll() } },
            onDismiss = { confirmEmpty = false },
        )
    }
    confirmPurge?.let { doomed ->
        ConfirmDialog(
            tr("Delete forever?"),
            if (doomed.size == 1) tr("“{title}” will be deleted for good. This can’t be undone.", "title" to doomed[0].title)
            else trn("{n} note will be deleted for good. This can’t be undone.", "{n} notes will be deleted for good. This can’t be undone.", doomed.size),
            tr("Delete forever"),
            destructive = true,
            onConfirm = { act("purge_note", doomed.map { it.id }) },
            onDismiss = { confirmPurge = null },
        )
    }
}

// --- link types ------------------------------------------------------------

@Composable
fun LinkTypesScreen(vm: AppViewModel, onBack: () -> Unit) {
    var editing by remember { mutableStateOf<LinkType?>(null) }
    var deleting by remember { mutableStateOf<LinkType?>(null) }
    SubScreen(
        tr("Link types"),
        onBack,
        fab = {
            LabelledFab(tr("New type"), Icons.Filled.Add, { editing = LinkType(id = "", label = "", inverseLabel = "", color = "#2a78d6") })
        },
    ) { padding ->
        LazyColumn(Modifier.padding(padding), contentPadding = PaddingValues(bottom = 96.dp)) {
            item {
                Text(
                    tr("A link's type says how two notes relate. A directed type reads one way from each note: “supports” and “supported by”."),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp),
                )
            }
            items(vm.linkTypes, key = { it.id }) { type ->
                ListItem(
                    headlineContent = { Text(type.label) },
                    supportingContent = {
                        val both = if (type.directed && type.inverseLabel.isNotBlank()) tr("From the other note: {name}", "name" to type.inverseLabel) else tr("Both ways")
                        Text(both + " · " + trn("{n} link", "{n} links", type.count))
                    },
                    leadingContent = {
                        val tip = if (type.directed) type.arrow else type.startArrow
                        LinkPreview(parseColor(type.color), type.lineStyle, tip, type.startArrow)
                    },
                    trailingContent = {
                        if (!type.builtin) {
                            IconButton(onClick = { deleting = type }) { Icon(Icons.Outlined.Delete, tr("Delete")) }
                        }
                    },
                    modifier = Modifier.clickable { editing = type },
                )
            }
        }
    }
    editing?.let { type ->
        LinkTypeEditor(type, onDismiss = { editing = null }) { edited ->
            vm.launchCore {
                Core.call<LinkType>(
                    "save_link_type",
                    "type_id" to type.id, "label" to edited.label, "inverse_label" to edited.inverseLabel,
                    "color" to edited.color, "directed" to edited.directed, "line_style" to edited.lineStyle,
                    "arrow" to edited.arrow, "start_arrow" to edited.startArrow, "transitive" to edited.transitive,
                )
                vm.refreshAll()
            }
        }
    }
    deleting?.let { type ->
        ConfirmDialog(
            tr("Delete “{name}”?", "name" to type.label),
            if (type.count > 0) trn("Its {n} link becomes a plain related link.", "Its {n} links become plain related links.", type.count) else tr("No link uses it."),
            tr("Delete"),
            destructive = true,
            onConfirm = { vm.launchCore { Core.call<Ok>("delete_link_type", "type_id" to type.id); vm.refreshAll() } },
            onDismiss = { deleting = null },
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LinkTypeEditor(type: LinkType, onDismiss: () -> Unit, onSave: (LinkType) -> Unit) {
    var label by remember { mutableStateOf(type.label) }
    var inverse by remember { mutableStateOf(type.inverseLabel) }
    var directed by remember { mutableStateOf(type.directed) }
    var transitive by remember { mutableStateOf(type.transitive) }
    var color by remember { mutableStateOf(type.color) }
    var line by remember { mutableStateOf(type.lineStyle) }
    var arrow by remember { mutableStateOf(type.arrow) }
    var start by remember { mutableStateOf(type.startArrow) }
    val palette = LocalZettelColors.current.groups + listOf(Color(0xFF898781), Color(0xFF00838F))
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (type.id.isEmpty()) tr("New link type") else tr("Edit link type")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedTextField(label, { label = it }, label = { Text(tr("Name")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(tr("Directed"), Modifier.weight(1f))
                    Switch(directed, { directed = it })
                }
                if (directed) {
                    OutlinedTextField(inverse, { inverse = it }, label = { Text(tr("Seen from the other note")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    val step = if (directed) " → " else " – " // followed one way, or both ways
                    Text(
                        tr("Transitive: {chain} means {link}", "chain" to "A${step}B${step}C", "link" to "A${step}C"),
                        Modifier.weight(1f).padding(end = 12.dp),
                    )
                    Switch(transitive, { transitive = it })
                }
                Text(tr("Colour"), style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    palette.forEach { swatch ->
                        val hex = String.format("#%06x", swatch.toArgb() and 0xFFFFFF)
                        Box(
                            Modifier.size(36.dp).clip(CircleShape).background(swatch).clickable { color = hex },
                            contentAlignment = Alignment.Center,
                        ) {
                            if (hex.equals(color, ignoreCase = true)) Icon(Icons.Filled.Check, null, tint = Color.White)
                        }
                    }
                }
                // How it is drawn, as in the desktop's Options: the line, and the tips at its ends.
                val ink = parseColor(color)
                val endTip = if (directed) arrow else start
                StylePicker(tr("Line"), DASH_PATTERNS.keys.toList(), line, ::lineStyleName, { LinkPreview(ink, it, endTip, start) }) { line = it }
                if (directed) {
                    StylePicker(tr("Arrow tip"), listOf("none") + TIP_KEYS, arrow, ::tipName, { LinkPreview(ink, line, it, start) }) { arrow = it }
                }
                StylePicker(
                    if (directed) tr("Tip at the start") else tr("Tips at both ends"),
                    listOf("none") + TIP_KEYS,
                    start,
                    ::tipName,
                    { LinkPreview(ink, line, if (directed) arrow else it, it) },
                ) { start = it }
            }
        },
        confirmButton = {
            TextButton(
                onClick = {
                    onSave(
                        type.copy(
                            label = label.trim(), inverseLabel = inverse.trim(), color = color, directed = directed,
                            transitive = transitive, lineStyle = line, arrow = arrow, startArrow = start,
                        ),
                    )
                    onDismiss()
                },
                enabled = label.isNotBlank(),
            ) {
                Text(tr("Save"))
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

// --- tags and the tag ontology --------------------------------------------------

@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun TagsScreen(vm: AppViewModel, onBack: () -> Unit) {
    var relations by remember { mutableStateOf<List<TagRelation>>(emptyList()) }
    var reload by remember { mutableIntStateOf(0) }
    var adding by remember { mutableStateOf(false) }
    var view by remember { mutableIntStateOf(0) }
    LaunchedEffect(reload, vm.generation) {
        relations = runCatching { Core.call<List<TagRelation>>("tag_relationships") }.getOrDefault(emptyList())
    }
    val names = mapOf("parent" to tr("Parent → child"), "synonym" to tr("Synonym / alias"), "related" to tr("Related concept"))
    SubScreen(
        tr("Tags and concepts"),
        onBack,
        fab = {
            LabelledFab(tr("Relate tags"), Icons.Filled.Add, { adding = true })
        },
    ) { padding ->
      Column(Modifier.padding(padding)) {
        // The graph first, as on the desktop: the whole ontology at a glance; the list is for editing.
        PrimaryTabRow(selectedTabIndex = view) {
            androidx.compose.material3.Tab(view == 0, { view = 0 }, text = { Text(tr("Graph")) })
            androidx.compose.material3.Tab(view == 1, { view = 1 }, text = { Text(tr("List")) })
        }
        if (view == 0) OntologyGraph(vm, reload, Modifier.weight(1f)) else
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(bottom = 96.dp)) {
            if (vm.tags.isEmpty()) {
                item { EmptyState(Icons.AutoMirrored.Outlined.Label, tr("No tags yet"), tr("Write #tag in a note, or add tags while editing.")) }
            } else {
                item { SectionLabel(tr("Tags")) }
                item {
                    FlowRow(
                        Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        vm.tags.forEach { t ->
                            FilterChip(
                                selected = t.tag in vm.tagFilter,
                                onClick = { vm.clearTags(); vm.toggleTag(t.tag); vm.selectTab(Tab.NOTES) },
                                label = { Text("#${t.tag} · ${t.count}") },
                                leadingIcon = { Box(Modifier.size(8.dp).background(tagColor(t.tag), CircleShape)) },
                            )
                        }
                    }
                }
            }
            item { SectionLabel(tr("Concepts")) }
            item {
                Text(
                    tr("Relate tags so a filter finds more: a parent finds its children's notes, a synonym finds the same notes under another name."),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                )
            }
            items(relations, key = { it.source + it.type + it.target }) { r ->
                ListItem(
                    headlineContent = { Text("#${r.source}  →  #${r.target}") },
                    supportingContent = { Text(names[r.type] ?: r.type) },
                    trailingContent = {
                        IconButton(onClick = {
                            vm.launchCore {
                                Core.call<Ok>("remove_tag_relationship", "source" to r.source, "target" to r.target, "relation_type" to r.type)
                                reload++
                                vm.refreshAll()
                            }
                        }) { Icon(Icons.Outlined.Delete, tr("Remove")) }
                    },
                )
            }
        }
      }
    }
    if (adding) {
        var source by remember { mutableStateOf("") }
        var target by remember { mutableStateOf("") }
        var type by remember { mutableStateOf("parent") }
        AlertDialog(
            onDismissRequest = { adding = false },
            title = { Text(tr("Relate tags")) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(source, { source = it.trimStart('#') }, label = { Text(tr("Tag")) }, prefix = { Text("#") }, singleLine = true)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        names.forEach { (key, label) -> FilterChip(selected = type == key, onClick = { type = key }, label = { Text(label) }) }
                    }
                    OutlinedTextField(target, { target = it.trimStart('#') }, label = { Text(tr("Other tag")) }, prefix = { Text("#") }, singleLine = true)
                }
            },
            confirmButton = {
                TextButton(
                    enabled = source.isNotBlank() && target.isNotBlank(),
                    onClick = {
                        adding = false
                        vm.launchCore {
                            Core.call<TagRelation>("add_tag_relationship", "source" to source.trim(), "target" to target.trim(), "relation_type" to type)
                            reload++
                            vm.refreshAll()
                        }
                    },
                ) { Text(tr("Add")) }
            },
            dismissButton = { TextButton(onClick = { adding = false }) { Text(tr("Cancel")) } },
        )
    }
}

/** The tag ontology as a graph: tags on notes in colour, those only in the ontology grey. */
@Composable
private fun OntologyGraph(vm: AppViewModel, reload: Int, modifier: Modifier) {
    var graph by remember { mutableStateOf<GraphData?>(null) }
    var fit by remember { mutableIntStateOf(0) }
    LaunchedEffect(reload, vm.generation) {
        graph = runCatching { Core.call<GraphData>("tag_ontology_graph") }.getOrDefault(GraphData())
        fit++
    }
    val used = LocalZettelColors.current.groups.first()
    val grey = MaterialTheme.colorScheme.outline
    Column(modifier) {
        Box(Modifier.weight(1f).fillMaxWidth()) {
            val g = graph
            when {
                g == null -> Loading()
                g.nodes.isEmpty() -> EmptyState(
                    Icons.Outlined.Hub,
                    tr("Nothing to show yet"),
                    tr("Relate tags so a filter finds more: a parent finds its children's notes, a synonym finds the same notes under another name."),
                )
                else -> GraphCanvas(
                    g, selected = null, fitRequest = fit,
                    onSelect = { tag -> if (tag != null) { vm.clearTags(); vm.toggleTag(tag); vm.selectTab(Tab.NOTES) } },
                    colorOf = { if (it.group != null) used else grey },
                )
            }
        }
        Text(
            tr("Grey tags are only in the ontology, on no note. Tap a tag to show its notes."),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 88.dp),
        )
    }
}

// --- about -----------------------------------------------------------------------

@Composable
fun AboutScreen(vm: AppViewModel, onBack: () -> Unit) {
    val context = LocalContext.current
    fun open(url: String) = runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
    SubScreen(tr("About ZettelApp"), onBack) { padding ->
        Column(Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())) {
            Column(Modifier.padding(24.dp)) {
                Text("ZettelApp", style = MaterialTheme.typography.headlineMedium)
                Text(tr("Version {version}", "version" to (vm.info?.version ?: "")), color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(12.dp))
                Text(
                    tr("A Zettelkasten that helps you connect ideas. Free software in the public domain; your notes stay on your device."),
                    style = MaterialTheme.typography.bodyLarge,
                )
            }
            HorizontalDivider()
            // The desktop's Help menu: the adventure first, then the links.
            ListItem(
                headlineContent = { Text(vm.quest.info?.title ?: tr("The Lost Prince of the Archive")) },
                supportingContent = {
                    Text(if (vm.quest.playing) tr("Resume the adventure where you left it") else tr("A short adventure through ZettelApp's features"))
                },
                leadingContent = { Icon(Icons.Outlined.Flag, null) },
                modifier = Modifier.clickable { onBack(); vm.quest.playFromMenu() },
            )
            if (vm.quest.canRestart) {
                ListItem(
                    headlineContent = { Text(tr("Restart the Adventure")) },
                    leadingContent = { Icon(Icons.Outlined.RestartAlt, null) },
                    modifier = Modifier.clickable { onBack(); vm.quest.restart() },
                )
            }
            ListItem(
                headlineContent = { Text(trMenu("&Documentation")) },
                supportingContent = { Text("dutrairs.github.io/ZettelApp/docs") },
                leadingContent = { Icon(Icons.AutoMirrored.Outlined.HelpOutline, null) },
                modifier = Modifier.clickable { open("https://dutrairs.github.io/ZettelApp/docs/") },
            )
            ListItem(
                headlineContent = { Text(trMenu("Check for &Updates")) },
                leadingContent = { Icon(Icons.Outlined.SystemUpdate, null) },
                modifier = Modifier.clickable { open(updatesUrl(context)) },
            )
            ListItem(
                headlineContent = { Text(trMenu("Report an &Issue")) },
                supportingContent = { Text("github.com/DutraIRS/ZettelApp/issues") },
                leadingContent = { Icon(Icons.Outlined.BugReport, null) },
                modifier = Modifier.clickable { open("https://github.com/DutraIRS/ZettelApp/issues") },
            )
            ListItem(
                headlineContent = { Text(tr("Source code")) },
                supportingContent = { Text("github.com/DutraIRS/ZettelApp") },
                leadingContent = { Icon(Icons.Outlined.Code, null) },
                modifier = Modifier.clickable { open("https://github.com/DutraIRS/ZettelApp") },
            )
            ListItem(
                headlineContent = { Text(tr("Privacy")) },
                supportingContent = { Text(tr("Nothing leaves your device unless you ask for it.")) },
                leadingContent = { Icon(Icons.Outlined.Policy, null) },
                modifier = Modifier.clickable { open("https://github.com/DutraIRS/ZettelApp/blob/main/PRIVACY.md") },
            )
            ListItem(
                headlineContent = { Text(tr("Support ZettelApp")) },
                supportingContent = { Text("ko-fi.com/dutrairs") },
                leadingContent = { Icon(Icons.Outlined.Favorite, null) },
                modifier = Modifier.clickable { open("https://ko-fi.com/dutrairs") },
            )
            ListItem(
                headlineContent = { Text(tr("Licence")) },
                supportingContent = { Text(tr("The Unlicense: free and unencumbered software released into the public domain.")) },
                leadingContent = { Icon(Icons.Outlined.Style, null) },
            )
        }
    }
}

/** Where updates come from: the Play Store's page when it installed the app, else the latest release. */
private fun updatesUrl(context: Context): String {
    val installer = runCatching {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            context.packageManager.getInstallSourceInfo(context.packageName).installingPackageName
        } else {
            @Suppress("DEPRECATION")
            context.packageManager.getInstallerPackageName(context.packageName)
        }
    }.getOrNull()
    return if (installer == "com.android.vending") "https://play.google.com/store/apps/details?id=${context.packageName}"
    else "https://github.com/DutraIRS/ZettelApp/releases/latest"
}

/** When a note went to the trash, as a phrase: “Deleted just now”, “Deleted 3 days ago”. */
private fun deletedWhen(iso: String): String {
    val ago = friendlyDate(iso)
    return if (ago == tr("Just now")) tr("Deleted just now") else tr("Deleted {when}", "when" to ago)
}
