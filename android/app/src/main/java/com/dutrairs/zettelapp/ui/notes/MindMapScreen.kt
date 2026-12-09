package com.dutrairs.zettelapp.ui.notes

import android.graphics.Bitmap
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material.icons.automirrored.outlined.List
import androidx.compose.material.icons.outlined.Draw
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.TextButton
import androidx.compose.ui.graphics.asAndroidBitmap
import com.dutrairs.zettelapp.core.FreeMindText
import com.dutrairs.zettelapp.core.MindMapFromLinks
import com.dutrairs.zettelapp.ui.components.ConfirmDialog
import java.io.ByteArrayOutputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import androidx.compose.foundation.background
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.FormatIndentDecrease
import androidx.compose.material.icons.automirrored.filled.FormatIndentIncrease
import androidx.compose.material.icons.automirrored.filled.PlaylistAdd
import androidx.compose.material.icons.automirrored.filled.Redo
import androidx.compose.material.icons.automirrored.filled.Undo
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.outlined.AccountTree
import androidx.compose.material.icons.outlined.AddLink
import androidx.compose.material.icons.outlined.ArrowDownward
import androidx.compose.material.icons.outlined.ArrowUpward
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.LinkOff
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.automirrored.outlined.NoteAdd
import androidx.compose.material3.BottomAppBar
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.FloatingActionButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isCtrlPressed
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewModelScope
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.MindMapInfo
import com.dutrairs.zettelapp.core.MindMapNotes
import com.dutrairs.zettelapp.core.MindMapSaved
import com.dutrairs.zettelapp.core.MindNode
import com.dutrairs.zettelapp.core.NoteDoc
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.notSaved
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** A note's mind map being edited: the tree, the idea picked, and the edits to undo. */
class MindMapState(val noteId: String, private val vm: AppViewModel) {
    var root by mutableStateOf<MindNode?>(null)
        private set
    var loaded by mutableStateOf(false)
        private set
    var title by mutableStateOf("")
        private set
    var selected by mutableStateOf<String?>(null)
    var editing by mutableStateOf<String?>(null)
    var canUndo by mutableStateOf(false)
        private set
    var canRedo by mutableStateOf(false)
        private set
    private val undos = ArrayList<MindNode?>()
    private val redos = ArrayList<MindNode?>()
    private var maxNodes = 2000
    private var maxDepth = 40
    private var saving: Job? = null
    private var dirty = false
    private var open = true

    suspend fun load() {
        if (loaded) return // kept from before (its save failed): its changes stay
        try {
            val info: MindMapInfo = Core.call("mindmap", "note_id" to noteId)
            val doc: NoteDoc = Core.call("read_note", "note_id" to noteId)
            maxNodes = info.maxNodes
            maxDepth = info.maxDepth
            root = info.root
            title = doc.title
        } catch (e: CoreException) {
            vm.say(e.message ?: "")
        }
        loaded = true
    }

    private fun change(next: MindNode?) {
        undos += root
        redos.clear()
        root = next
        afterChange()
    }

    private fun afterChange() {
        canUndo = undos.isNotEmpty()
        canRedo = redos.isNotEmpty()
        if (MindTree.find(root, selected) == null) selected = null
        dirty = true
        saving?.cancel()
        saving = vm.viewModelScope.launch {
            delay(SAVE_MS)
            save()
        }
    }

    fun undo() {
        val previous = undos.removeLastOrNull() ?: return
        redos += root
        root = previous
        afterChange()
    }

    fun redo() {
        val next = redos.removeLastOrNull() ?: return
        undos += root
        root = next
        afterChange()
    }

    /** Save now if anything changed. */
    fun flush() {
        if (!dirty) return
        saving?.cancel()
        save()
    }

    /** The screen is closing: save what changed. */
    fun close() {
        open = false
        flush()
    }

    /** The screen is open again on this map, kept because its save failed: save it again. */
    fun reopen() {
        open = true
        flush()
    }

    private fun save() {
        dirty = false
        val tree = root?.let { Core.json.encodeToJsonElement(MindNode.serializer(), it) }
        vm.launchCore {
            try {
                Core.first<MindMapSaved>("save_mindmap", "note_id" to noteId, "root" to tree)
            } catch (e: CoreException) {
                dirty = true
                if (open) throw e // tried again at the next change, or when the screen closes
                vm.keepMindMap(this)
                throw CoreException(notSaved(e, title))
            }
            vm.mindMapKept(this)
            vm.mindMapSaved(noteId)
        }
    }

    private fun roomFor(more: Int, depth: Int): Boolean {
        if (MindTree.count(root) + more > maxNodes) {
            vm.say(tr("A mind map cannot contain more than {n} nodes.", "n" to maxNodes))
            return false
        }
        if (depth > maxDepth) {
            vm.say(tr("A mind map cannot be deeper than {n} levels.", "n" to maxDepth))
            return false
        }
        return true
    }

    /** A child of the idea picked (of the central idea when none is); the first idea is the central one. */
    fun addIdea() {
        val tree = root
        if (tree == null) {
            val central = MindTree.node(title.ifBlank { tr("Central idea") }, note = noteId) // the idea of this very note
            change(central)
            selected = central.id
            return
        }
        val parent = MindTree.find(tree, selected) ?: MindTree.find(tree, tree.id)!!
        if (!roomFor(1, parent.depth + 1)) return
        val child = MindTree.node(tr("New idea"))
        change(MindTree.addChild(tree, parent.node.id, child))
        selected = child.id
        editing = child.id
    }

    fun addSibling() {
        val tree = root
        val line = MindTree.find(tree, selected)
        if (tree == null || line == null || line.parent == null) return addIdea()
        if (!roomFor(1, line.depth)) return
        val sibling = MindTree.node(tr("New idea"))
        change(MindTree.addSibling(tree, line.node.id, sibling))
        selected = sibling.id
        editing = sibling.id
    }

    fun rename(id: String, text: String) {
        editing = null
        val tree = root ?: return
        val clean = text.trim()
        if (clean.isEmpty() || clean == MindTree.find(tree, id)?.node?.text) return
        change(MindTree.rename(tree, id, clean.take(500)))
    }

    fun delete() {
        val tree = root ?: return
        val id = selected ?: return
        val parent = MindTree.find(tree, id)?.parent
        change(MindTree.remove(tree, id))
        selected = parent
    }

    fun link(id: String, note: String?) {
        root?.let { change(MindTree.link(it, id, note)) }
    }

    fun move(step: Int) {
        val tree = root ?: return
        selected?.let { change(MindTree.move(tree, it, step)) }
    }

    fun indent() {
        val tree = root ?: return
        val line = MindTree.find(tree, selected) ?: return
        if (!roomFor(0, line.depth + 1 + MindTree.height(line.node))) return
        change(MindTree.indent(tree, line.node.id))
    }

    fun outdent() {
        val tree = root ?: return
        selected?.let { change(MindTree.outdent(tree, it)) }
    }

    /** Move the pick to the idea above or below in the outline, its parent or its first child. */
    fun step(direction: Key) {
        val lines = MindTree.lines(root)
        if (lines.isEmpty()) return
        val at = lines.indexOfFirst { it.node.id == selected }
        val line = lines.getOrNull(at)
        selected = when (direction) {
            Key.DirectionUp -> lines[(at - 1).coerceAtLeast(0)].node.id
            Key.DirectionDown -> lines[(at + 1).coerceAtMost(lines.size - 1)].node.id
            Key.DirectionLeft -> line?.parent ?: lines[0].node.id
            else -> line?.node?.children?.firstOrNull()?.id ?: line?.node?.id ?: lines[0].node.id
        }
    }

    /** Ideas become notes linked parent to child, as the desktop's *To notes* makes them. */
    fun toNotes() = vm.launchCore {
        flush()
        val made: MindMapNotes = Core.call("mindmap_to_notes", "note_id" to noteId)
        root = made.root
        undos.clear() // the notes stay made: going back to before them would only lose their links
        redos.clear()
        canUndo = false
        canRedo = false
        vm.mindMapSaved(noteId)
        vm.refreshAll()
        if (made.created.isEmpty()) vm.say(tr("Every idea in this mind map already has a note."))
        else vm.say(trn("{n} note created from the mind map.", "{n} notes created from the mind map.", made.created.size))
    }

    /** A map from the note's links waiting for *Replace* to be confirmed, as the desktop asks. */
    var fromLinks by mutableStateOf<MindMapFromLinks?>(null)

    /** The desktop's *From links*: the note's links, and theirs, as a map; undoable. */
    fun buildFromLinks() = vm.launchCore {
        val built: MindMapFromLinks = Core.call("mindmap_from_links", "note_id" to noteId)
        if (root == null) useLinks(built) else fromLinks = built
    }

    fun useLinks(built: MindMapFromLinks) {
        fromLinks = null
        change(built.root)
        selected = built.root.id
        if (built.leftOut > 0) {
            vm.say(
                trn(
                    "Left out {n} link: a mind map holds at most {limit} ideas.",
                    "Left out {n} links: a mind map holds at most {limit} ideas.",
                    built.leftOut,
                    "limit" to built.limit,
                ),
            )
        }
    }

    companion object {
        const val SAVE_MS = 600L
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MindMapScreen(vm: AppViewModel, noteId: String, twoPane: Boolean, onBack: () -> Unit) {
    val state = remember(noteId) { vm.takeMindMap(noteId)?.also { it.reopen() } ?: MindMapState(noteId, vm) }
    LaunchedEffect(state) { state.load() }
    DisposableEffect(state) { onDispose { state.close() } }
    var menu by remember { mutableStateOf(false) }
    var actions by remember { mutableStateOf(false) }
    var linking by remember { mutableStateOf<String?>(null) }
    val keys = remember { FocusRequester() }
    val list = rememberLazyListState()
    val root = state.root
    val lines = remember(root) { MindTree.lines(root) }
    val picked = lines.firstOrNull { it.node.id == state.selected }
    val look = rememberMindLook()
    val exportName = mapFileName(state.title)
    // The system's save pickers; the file is made only once the user has picked where.
    val png = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("image/png")) { uri ->
        val tree = state.root
        if (uri != null && tree != null) {
            val image = look.image(look.layout(tree)).asAndroidBitmap()
            vm.saveFile(uri, tr("Mind map exported")) {
                withContext(Dispatchers.Default) {
                    ByteArrayOutputStream().also { image.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
                }
            }
        }
    }
    val svg = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("image/svg+xml")) { uri ->
        val tree = state.root
        if (uri != null && tree != null) {
            val text = look.svg(look.layout(tree), state.title.ifBlank { tr("Mind map") })
            vm.saveFile(uri, tr("Mind map exported")) { text.toByteArray() }
        }
    }
    val freemind = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/x-freemind")) { uri ->
        val tree = state.root
        if (uri != null && tree != null) {
            vm.saveFile(uri, tr("Mind map exported")) {
                val json = Core.json.encodeToJsonElement(MindNode.serializer(), tree)
                Core.call<FreeMindText>("mindmap_freemind", "root" to json).text.toByteArray()
            }
        }
    }

    fun openNote(id: String) {
        state.flush()
        if (twoPane) vm.back()
        vm.openNote(id, twoPane)
    }

    LaunchedEffect(state.loaded) { if (state.loaded) runCatching { keys.requestFocus() } }
    LaunchedEffect(state.selected) {
        val at = lines.indexOfFirst { it.node.id == state.selected }
        if (at >= 0 && !vm.mindMapDrawn) list.animateScrollToItem(at)
    }

    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(tr("Mind map"))
                        if (state.title.isNotBlank()) {
                            Text(
                                state.title,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    }
                },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) } },
                actions = {
                    if (vm.mindMapDrawn) {
                        IconButton(onClick = { vm.mindMapDrawn = false }) {
                            Icon(Icons.AutoMirrored.Outlined.List, tr("Show as outline"))
                        }
                    } else {
                        IconButton(onClick = { vm.mindMapDrawn = true }) { Icon(Icons.Outlined.Hub, tr("Show as map")) }
                    }
                    IconButton(onClick = state::undo, enabled = state.canUndo) { Icon(Icons.AutoMirrored.Filled.Undo, tr("Undo")) }
                    IconButton(onClick = state::redo, enabled = state.canRedo) { Icon(Icons.AutoMirrored.Filled.Redo, tr("Redo")) }
                    Box {
                        IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                            DropdownMenuItem(
                                text = { Text(tr("Turn ideas into notes")) },
                                leadingIcon = { Icon(Icons.AutoMirrored.Outlined.NoteAdd, null) },
                                enabled = root != null,
                                onClick = { menu = false; state.toNotes() },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("From links")) },
                                leadingIcon = { Icon(Icons.Outlined.Link, null) },
                                onClick = { menu = false; state.buildFromLinks() },
                            )
                            HorizontalDivider()
                            Text(
                                tr("Export mind map"),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                            )
                            DropdownMenuItem(
                                text = { Text(tr("PNG image…")) },
                                leadingIcon = { Icon(Icons.Outlined.Image, null) },
                                enabled = root != null,
                                onClick = { menu = false; png.launch("$exportName.png") },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("SVG image…")) },
                                leadingIcon = { Icon(Icons.Outlined.Draw, null) },
                                enabled = root != null,
                                onClick = { menu = false; svg.launch("$exportName.svg") },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("FreeMind / XMind (.mm)…")) },
                                leadingIcon = { Icon(Icons.Outlined.AccountTree, null) },
                                enabled = root != null,
                                onClick = { menu = false; freemind.launch("$exportName.mm") },
                            )
                        }
                    }
                },
            )
        },
        bottomBar = {
            BottomAppBar(
                actions = {
                    // Nothing to act on before the map has an idea: only Add shows.
                    if (root == null) return@BottomAppBar
                    val on = picked != null
                    IconButton(onClick = state::addSibling, enabled = on && picked?.parent != null) {
                        Icon(Icons.AutoMirrored.Filled.PlaylistAdd, tr("Add sibling idea"))
                    }
                    IconButton(onClick = { state.editing = state.selected }, enabled = on) { Icon(Icons.Outlined.Edit, tr("Rename")) }
                    IconButton(onClick = { linking = state.selected }, enabled = on) { Icon(Icons.Outlined.AddLink, tr("Link to note…")) }
                    IconButton(onClick = state::delete, enabled = on) { Icon(Icons.Outlined.Delete, tr("Delete")) }
                    Box {
                        IconButton(onClick = { actions = true }, enabled = on) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                        DropdownMenu(expanded = actions, onDismissRequest = { actions = false }) {
                            val line = picked
                            DropdownMenuItem(
                                text = { Text(tr("Increase indent")) },
                                leadingIcon = { Icon(Icons.AutoMirrored.Filled.FormatIndentIncrease, null) },
                                onClick = { actions = false; state.indent() },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Decrease indent")) },
                                leadingIcon = { Icon(Icons.AutoMirrored.Filled.FormatIndentDecrease, null) },
                                onClick = { actions = false; state.outdent() },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Move up")) },
                                leadingIcon = { Icon(Icons.Outlined.ArrowUpward, null) },
                                onClick = { actions = false; state.move(-1) },
                            )
                            DropdownMenuItem(
                                text = { Text(tr("Move down")) },
                                leadingIcon = { Icon(Icons.Outlined.ArrowDownward, null) },
                                onClick = { actions = false; state.move(1) },
                            )
                            val note = line?.node?.note
                            if (note != null && note != noteId) {
                                HorizontalDivider()
                                DropdownMenuItem(
                                    text = { Text(tr("Open linked note")) },
                                    leadingIcon = { Icon(Icons.Outlined.Description, null) },
                                    onClick = { actions = false; openNote(note) },
                                )
                                DropdownMenuItem(
                                    text = { Text(tr("Remove note link")) },
                                    leadingIcon = { Icon(Icons.Outlined.LinkOff, null) },
                                    onClick = { actions = false; state.link(line.node.id, null) },
                                )
                            }
                        }
                    }
                },
                floatingActionButton = {
                    FloatingActionButton(
                        onClick = state::addIdea,
                        elevation = FloatingActionButtonDefaults.bottomAppBarFabElevation(),
                    ) { Icon(Icons.Filled.Add, tr("Add idea")) }
                },
            )
        },
    ) { padding ->
        Box(
            Modifier
                .padding(padding)
                .fillMaxSize()
                .imePadding()
                .focusRequester(keys)
                .focusable()
                .onPreviewKeyEvent { event ->
                    if (state.editing != null || linking != null) return@onPreviewKeyEvent false
                    // The desktop map's keys: Tab a child, Enter a sibling, F2 renames, Del removes.
                    val action: (() -> Unit)? = when {
                        event.key == Key.Tab && !event.isShiftPressed -> state::addIdea
                        event.key == Key.Tab -> state::outdent
                        event.key == Key.Enter || event.key == Key.NumPadEnter -> state::addSibling
                        event.key == Key.F2 -> { { state.editing = state.selected } }
                        event.key == Key.Delete || event.key == Key.Backspace -> state::delete
                        event.key in ARROWS -> { { state.step(event.key) } }
                        event.isCtrlPressed && event.key == Key.Z && event.isShiftPressed -> state::redo
                        event.isCtrlPressed && event.key == Key.Z -> state::undo
                        event.isCtrlPressed && event.key == Key.Y -> state::redo
                        else -> null
                    }
                    // Act on the key going down; its going up is taken too, so it does nothing else.
                    if (action != null && event.type == KeyEventType.KeyDown) action()
                    action != null
                },
        ) {
            when {
                !state.loaded -> Loading()
                root == null -> EmptyState(
                    Icons.Outlined.AccountTree,
                    tr("No mind map yet"),
                    tr("Start with the note's central idea, then branch out from it."),
                )
                vm.mindMapDrawn -> MindMapCanvas(
                    root = root,
                    selected = state.selected,
                    onTap = { id ->
                        if (id != null && id == state.selected) state.editing = id else state.selected = id
                    },
                    modifier = Modifier.fillMaxSize(),
                )
                else -> LazyColumn(
                    state = list,
                    contentPadding = PaddingValues(top = 8.dp, bottom = 24.dp),
                    // On a wide screen the outline keeps a readable width, in the middle.
                    modifier = Modifier.fillMaxHeight().widthIn(max = 760.dp).fillMaxWidth().align(Alignment.TopCenter),
                ) {
                    items(lines, key = { it.node.id }) { line ->
                        IdeaRow(
                            line = line,
                            selected = line.node.id == state.selected,
                            editing = line.node.id == state.editing,
                            onClick = {
                                if (state.selected == line.node.id) state.editing = line.node.id
                                else state.selected = line.node.id
                            },
                            onRename = { text ->
                                state.rename(line.node.id, text)
                                runCatching { keys.requestFocus() }
                            },
                            onCancel = {
                                state.editing = null
                                runCatching { keys.requestFocus() }
                            },
                            onOpenNote = { if (it != noteId) openNote(it) },
                            ownNote = noteId,
                        )
                    }
                }
            }
        }
    }

    state.fromLinks?.let { built ->
        ConfirmDialog(
            title = tr("Replace mind map"),
            text = tr("Replace the current mind map with one built from this note's links?"),
            confirm = tr("Replace"),
            onConfirm = { state.useLinks(built) },
            onDismiss = { state.fromLinks = null },
        )
    }

    // The drawn map has no row to type in: its ideas are renamed in a dialog.
    val renaming = state.editing?.takeIf { vm.mindMapDrawn }?.let { MindTree.find(root, it) }
    if (renaming != null) {
        RenameIdeaDialog(
            text = renaming.node.text,
            onDismiss = { state.editing = null },
            onDone = { state.rename(renaming.node.id, it) },
        )
    }

    linking?.let { id ->
        NotePickerDialog(tr("Link to note…"), noteId, onDismiss = { linking = null }) { match ->
            state.link(id, match.id)
        }
    }
}

/** A file name for the map's exports, made as the desktop's safe_filename makes it. */
private fun mapFileName(title: String): String =
    title.ifBlank { tr("Mind map") }
        .replace(Regex("\\p{Cntrl}"), "")
        .replace(Regex("[<>:\"/\\\\|?*]"), "-")
        .replace(Regex("\\s+"), " ")
        .trim(' ', '.')
        .take(80)
        .trimEnd(' ', '.')
        .ifBlank { "untitled" }

@Composable
private fun RenameIdeaDialog(text: String, onDismiss: () -> Unit, onDone: (String) -> Unit) {
    var field by remember { mutableStateOf(TextFieldValue(text, TextRange(0, text.length))) }
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Rename")) },
        text = {
            OutlinedTextField(
                value = field,
                onValueChange = { field = it },
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { onDone(field.text) }),
                modifier = Modifier.fillMaxWidth().focusRequester(focus),
            )
        },
        confirmButton = { TextButton(onClick = { onDone(field.text) }) { Text(tr("Rename")) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

private val ARROWS = setOf(Key.DirectionUp, Key.DirectionDown, Key.DirectionLeft, Key.DirectionRight)

@Composable
private fun IdeaRow(
    line: MindTree.Line,
    selected: Boolean,
    editing: Boolean,
    onClick: () -> Unit,
    onRename: (String) -> Unit,
    onCancel: () -> Unit,
    onOpenNote: (String) -> Unit,
    ownNote: String,
) {
    val colors = MaterialTheme.colorScheme
    val central = line.depth == 0
    val style = when (line.depth) {
        0 -> MaterialTheme.typography.titleLarge
        1 -> MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.Medium)
        else -> MaterialTheme.typography.bodyLarge
    }
    Surface(
        color = if (selected) colors.secondaryContainer else Color.Transparent,
        contentColor = if (selected) colors.onSecondaryContainer else colors.onSurface,
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 1.dp),
    ) {
        Row(
            Modifier
                .clickable(onClick = onClick)
                .heightIn(min = 48.dp)
                .padding(start = 16.dp + 24.dp * minOf(line.depth, 8), end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                Modifier
                    .size(if (central) 12.dp else 8.dp)
                    .background(if (line.depth <= 1) colors.primary else colors.outline, CircleShape),
            )
            Spacer(Modifier.width(14.dp))
            if (editing) {
                RenameField(line.node.text, style, onRename, onCancel, Modifier.weight(1f).padding(vertical = 12.dp))
            } else {
                Text(
                    line.node.text.ifBlank { "…" },
                    style = style,
                    modifier = Modifier.weight(1f).padding(vertical = 12.dp),
                )
            }
            val note = line.node.note
            if (note != null && note != ownNote) {
                IconButton(onClick = { onOpenNote(note) }) {
                    Icon(Icons.Outlined.Description, tr("Open linked note"), tint = colors.primary)
                }
            } else {
                Spacer(Modifier.widthIn(min = 8.dp))
            }
        }
    }
}

@Composable
private fun RenameField(
    text: String,
    style: androidx.compose.ui.text.TextStyle,
    onDone: (String) -> Unit,
    onCancel: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val field = remember { TextFieldState(text, TextRange(0, text.length)) }
    val focus = remember { FocusRequester() }
    var focused by remember { mutableStateOf(false) }
    var done by remember { mutableStateOf(false) }
    fun finish() {
        if (!done) {
            done = true
            onDone(field.text.toString())
        }
    }
    LaunchedEffect(Unit) { focus.requestFocus() }
    BasicTextField(
        state = field,
        textStyle = style.copy(color = MaterialTheme.colorScheme.onSurface),
        cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
        lineLimits = TextFieldLineLimits.SingleLine,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
        onKeyboardAction = { finish() },
        modifier = modifier
            .focusRequester(focus)
            .onFocusChanged {
                if (focused && !it.isFocused) finish()
                focused = it.isFocused
            }
            .onPreviewKeyEvent { event ->
                when {
                    event.key == Key.Escape && event.type == KeyEventType.KeyDown -> { done = true; onCancel(); true }
                    event.key == Key.Enter || event.key == Key.NumPadEnter -> { if (event.type == KeyEventType.KeyDown) finish(); true }
                    else -> false
                }
            },
    )
}
