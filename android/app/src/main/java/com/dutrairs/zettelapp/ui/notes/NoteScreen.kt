package com.dutrairs.zettelapp.ui.notes

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import java.io.File
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.outlined.AccountTree
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.MenuBook
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.NoteAlt
import androidx.compose.material.icons.outlined.Quiz
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Alarm
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.NoteEditor
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.ui.Tab
import com.dutrairs.zettelapp.ui.components.ConfirmDialog
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.friendlyDate
import com.dutrairs.zettelapp.ui.components.fullDate
import com.dutrairs.zettelapp.core.Alarms
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NoteScreen(vm: AppViewModel, editor: NoteEditor, twoPane: Boolean, onBack: (() -> Unit)?, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var connections by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    var info by remember { mutableStateOf(false) }
    var titleImage by remember { mutableStateOf<List<NotePicture>?>(null) } // the pictures to choose from
    var confirmTrash by remember { mutableStateOf(false) }
    var createTitle by remember { mutableStateOf<String?>(null) }
    val doc = editor.doc
    // Asked for when the first alarm is set (Android 13 on): without it no alarm can show.
    // The alarm is set once it is answered, so one already due shows at once.
    var alarmToSet by remember { mutableStateOf<String?>(null) }
    val askToNotify = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        alarmToSet?.let { editor.setAlarm(it) }
        alarmToSet = null
        if (!granted) vm.say(tr("Notifications are off for ZettelApp, so its alarms can't be shown. They can be turned on in the system's settings."))
    }

    fun open(id: String) {
        editor.flush()
        connections = false
        vm.openNote(id, twoPane)
    }

    fun onLink(href: String) {
        when {
            href.startsWith("zettel:") || href.startsWith("zettel-new:") -> scope.launch {
                val target = runCatching { editor.resolve(href) }.getOrNull() ?: return@launch
                if (target.id.isNotEmpty()) open(target.id)
                else if (target.newTitle.isNotEmpty()) createTitle = target.newTitle
            }
            href.startsWith("zettel-task:") -> href.removePrefix("zettel-task:").toIntOrNull()?.let(editor::toggleTask)
            href.startsWith("zettel-tag:") -> {
                val tag = Uri.decode(href.removePrefix("zettel-tag:"))
                vm.selectTab(Tab.NOTES)
                if (tag !in vm.tagFilter) vm.toggleTag(tag)
            }
            href.startsWith("http://") || href.startsWith("https://") || href.startsWith("mailto:") ->
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(href))) }
                    .onFailure { vm.say(tr("No app on this device can open that link.")) }
        }
    }

    val linkCount = editor.details.links.size + editor.details.backlinks.size
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        modifier = modifier,
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = {}, // the reading view and the editor show the title themselves
                navigationIcon = {
                    if (onBack != null) IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) }
                },
                actions = {
                    if (editor.editing) {
                        IconButton(onClick = { editor.find.open = !editor.find.open }) { Icon(Icons.Outlined.Search, tr("Find in note")) }
                        IconButton(onClick = { editor.showReading() }) { Icon(Icons.Outlined.MenuBook, tr("Read")) }
                    }
                    IconButton(onClick = { connections = true }) {
                        BadgedBox(badge = { if (linkCount > 0) Badge { Text("$linkCount") } }) {
                            Icon(Icons.Outlined.Hub, tr("Links and suggestions"))
                        }
                    }
                    Box {
                        IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                            DropdownMenuItem(
                                text = { Text(tr("Show in the graph")) },
                                leadingIcon = { Icon(Icons.Outlined.Hub, null) },
                                onClick = { menu = false; editor.flush(); vm.graphCenter = editor.id; vm.selectTab(Tab.GRAPH) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Mind map")) },
                                leadingIcon = { Icon(Icons.Outlined.AccountTree, null) },
                                enabled = doc != null && !doc.deleted,
                                onClick = { menu = false; editor.flush(); vm.push(Route.MindMap(editor.id)) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Alarm")) },
                                leadingIcon = { Icon(Icons.Outlined.Alarm, null) },
                                enabled = doc != null && !doc.deleted,
                                onClick = { menu = false; editor.settingAlarm = true },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Title image")) },
                                leadingIcon = { Icon(Icons.Outlined.Image, null) },
                                enabled = doc != null && !doc.deleted && "](asset:" in editor.body.text,
                                onClick = {
                                    menu = false
                                    scope.launch { titleImage = runCatching { editor.pictures() }.getOrNull() }
                                },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("History")) },
                                leadingIcon = { Icon(Icons.Outlined.History, null) },
                                enabled = doc != null,
                                onClick = { menu = false; editor.flush(); vm.push(Route.History(editor.id)) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Quiz me on this note")) },
                                leadingIcon = { Icon(Icons.Outlined.Quiz, null) },
                                enabled = editor.details.cards.isNotEmpty(),
                                onClick = { menu = false; editor.flush(); vm.push(Route.Quiz("flashcards", listOf(editor.id), dueOnly = false)) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Quiz on this note's neighbourhood")) },
                                leadingIcon = { Icon(Icons.Outlined.Hub, null) },
                                enabled = doc != null && !doc.deleted,
                                onClick = { menu = false; editor.flush(); vm.push(Route.Quiz("auto", around = editor.id)) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Ask about this note…")) },
                                leadingIcon = { Icon(Icons.Outlined.AutoAwesome, null) },
                                enabled = doc != null && !doc.deleted,
                                onClick = {
                                    menu = false
                                    editor.flush()
                                    vm.askAbout(editor.id, editor.title.text.toString())
                                },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Duplicate")) },
                                leadingIcon = { Icon(Icons.Outlined.ContentCopy, null) },
                                onClick = { menu = false; vm.duplicateNote(editor.id, twoPane) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Share note")) },
                                leadingIcon = { Icon(Icons.Outlined.Share, null) },
                                onClick = { menu = false; share(context, editor) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Copy link to this note")) },
                                leadingIcon = { Icon(Icons.Outlined.Link, null) },
                                onClick = {
                                    menu = false
                                    copy(context, "zettelapp://note/${editor.id}")
                                    vm.say(tr("Link copied"))
                                },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Details")) },
                                leadingIcon = { Icon(Icons.Outlined.Info, null) },
                                onClick = { menu = false; info = true },
                            )
                            HorizontalDivider()
                            DropdownMenuItem(
                                text = { Text(tr("Move to trash"), color = MaterialTheme.colorScheme.error) },
                                leadingIcon = { Icon(Icons.Outlined.Delete, null, tint = MaterialTheme.colorScheme.error) },
                                onClick = { menu = false; confirmTrash = true },
                            )
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface),
            )
        },
        floatingActionButton = {
            if (!editor.editing && doc != null && !doc.deleted) {
                ExtendedFloatingActionButton(
                    onClick = { editor.editing = true },
                    icon = { Icon(Icons.Outlined.Edit, null) },
                    text = { Text(tr("Edit")) },
                    modifier = Modifier.padding(bottom = 0.dp),
                )
            }
        },
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when {
                editor.missing -> EmptyState(Icons.Outlined.NoteAlt, tr("That note no longer exists."))
                doc == null -> Loading()
                editor.editing -> NoteEditorPane(vm, editor, Modifier.imePadding())
                else -> {
                    val rendered = editor.rendered
                    if (rendered == null) Loading()
                    else ReadingView(
                        header = ReadingHeader(
                            title = doc.title.ifBlank { tr("Untitled") },
                            tags = doc.tags,
                            meta = tr("Edited {when}", "when" to friendlyDate(doc.modified)) +
                                (if (doc.alarm.isNotBlank()) "  ·  " + alarmLabel(doc.alarm) else ""),
                            url = doc.url,
                            picture = rendered.image,
                        ),
                        html = rendered.html + rendered.mindmap,
                        assetsDir = vm.info?.assets ?: "",
                        textSize = vm.readingTextSize,
                        bottomPadding = 88.dp,
                        justify = rendered.justify,
                        lineSpacing = rendered.lineSpacing,
                        paragraphSpacing = rendered.paragraphSpacing,
                        onLink = ::onLink,
                        modifier = Modifier.fillMaxSize(),
                    )
                }
            }
        }
    }

    if (connections) {
        ConnectionsSheet(vm, editor, onOpen = ::open, onDismiss = { connections = false })
    }
    if (confirmTrash) {
        ConfirmDialog(
            title = tr("Move to trash?"),
            text = tr("“{title}” will be moved to the trash. You can restore it from there.", "title" to (doc?.title?.ifBlank { tr("Untitled") } ?: "")),
            confirm = tr("Move to trash"),
            destructive = true,
            onConfirm = { vm.trashNote(editor.id) },
            onDismiss = { confirmTrash = false },
        )
    }
    createTitle?.let { title ->
        ConfirmDialog(
            title = tr("Create “{title}”?", "title" to title),
            text = tr("No note has this title yet. Create it and open it?"),
            confirm = tr("Create"),
            onConfirm = { editor.flush(); vm.createNote(twoPane, title = title) },
            onDismiss = { createTitle = null },
        )
    }
    if (editor.settingAlarm) {
        AlarmDialog(doc?.alarm ?: "", onDismiss = { editor.settingAlarm = false }) { whenIso ->
            if (whenIso.isNotEmpty() && !Alarms.canNotify(context)) {
                alarmToSet = whenIso
                askToNotify.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                editor.setAlarm(whenIso)
            }
        }
    }
    titleImage?.let { pictures ->
        TitleImageDialog(pictures, doc?.image ?: "", vm.info?.assets ?: "", onDismiss = { titleImage = null }) { editor.setTitleImage(it) }
    }
    if (info && doc != null) {
        AlertDialog(
            onDismissRequest = { info = false },
            title = { Text(tr("Details")) },
            text = {
                Column {
                    InfoLine(tr("Created"), fullDate(doc.created))
                    InfoLine(tr("Edited"), fullDate(doc.modified))
                    InfoLine(tr("Words"), doc.body.split(Regex("\\s+")).count { it.isNotBlank() }.toString())
                    InfoLine(tr("Links"), trn("{n} link", "{n} links", linkCount))
                    InfoLine(tr("Flashcards"), trn("{n} flashcard", "{n} flashcards", editor.details.cards.size))
                    InfoLine(tr("ID"), doc.id)
                }
            },
            confirmButton = { TextButton(onClick = { info = false }) { Text(tr("Close")) } },
        )
    }
}

@Composable
private fun InfoLine(label: String, value: String) {
    Column(Modifier.padding(vertical = 4.dp)) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = MaterialTheme.typography.bodyLarge)
    }
}

private fun share(context: Context, editor: NoteEditor) {
    editor.flush()
    val title = editor.title.text.toString()
    val text = "# $title\n\n${editor.body.text}"
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, title)
        if (text.length <= MAX_SHARED_TEXT) {
            putExtra(Intent.EXTRA_TEXT, text)
        } else {
            // More than Android hands between apps as text: lent as a file instead.
            putExtra(Intent.EXTRA_STREAM, noteFile(context, title, text))
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
    }
    context.startActivity(Intent.createChooser(send, tr("Share note")))
}

private const val MAX_SHARED_TEXT = 100_000

/** [text] as a Markdown file in the cache, named after the note, for the app it is shared with. */
private fun noteFile(context: Context, title: String, text: String): Uri {
    val folder = File(context.cacheDir, "shared-notes").apply { deleteRecursively(); mkdirs() }
    val name = title.replace(Regex("""[\\/:*?"<>|\x00-\x1f]"""), "_").take(60).trim().ifBlank { "note" }
    val file = File(folder, "$name.md").apply { writeText(text) }
    return FileProvider.getUriForFile(context, "${context.packageName}.files", file)
}

private fun copy(context: Context, text: String) {
    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    clipboard.setPrimaryClip(ClipData.newPlainText("ZettelApp", text))
}
