package com.dutrairs.zettelapp.ui

import android.app.Application
import android.net.Uri
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.core.Imported
import com.dutrairs.zettelapp.core.Exported
import com.dutrairs.zettelapp.core.AnkiSent
import android.provider.OpenableColumns
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.ImageAdded
import com.dutrairs.zettelapp.core.LinkType
import com.dutrairs.zettelapp.core.NoteDetails
import com.dutrairs.zettelapp.core.NoteDoc
import com.dutrairs.zettelapp.core.NoteRow
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.Rendered
import com.dutrairs.zettelapp.core.ResolvedLink
import com.dutrairs.zettelapp.core.StartInfo
import com.dutrairs.zettelapp.core.Suggestion
import com.dutrairs.zettelapp.core.TagCount
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.asBoolOr
import com.dutrairs.zettelapp.core.asStringOr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.ask.AskSession
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonElement
import java.io.File

enum class Tab { NOTES, GRAPH, REVIEW, INSIGHTS }

/** Screens shown over the tabs, most recent last. */
sealed interface Route {
    data class Note(val id: String) : Route
    data object Settings : Route
    data object Trash : Route
    data object LinkTypes : Route
    data object Tags : Route
    data object About : Route
    data class Quiz(val mode: String, val noteIds: List<String>? = null, val dueOnly: Boolean = true) : Route
    data class MindMap(val id: String) : Route
    data class History(val id: String) : Route
    data object Activity : Route
    data object Ask : Route

    companion object {
        /** A route as text, for the saved state; null for one not worth bringing back (a quiz). */
        fun encode(route: Route): String? = when (route) {
            is Note -> "note:${route.id}"
            Settings -> "settings"
            Trash -> "trash"
            LinkTypes -> "linkTypes"
            Tags -> "tags"
            About -> "about"
            is Quiz -> null
            is MindMap -> "mindmap:${route.id}"
            is History -> "history:${route.id}"
            Activity -> "activity"
            Ask -> "ask"
        }

        fun decode(text: String): Route? = when {
            text.startsWith("note:") -> Note(text.removePrefix("note:"))
            text.startsWith("mindmap:") -> MindMap(text.removePrefix("mindmap:"))
            text.startsWith("history:") -> History(text.removePrefix("history:"))
            text == "activity" -> Activity
            text == "ask" -> Ask
            text == "settings" -> Settings
            text == "trash" -> Trash
            text == "linkTypes" -> LinkTypes
            text == "tags" -> Tags
            text == "about" -> About
            else -> null
        }
    }
}

/** Settings keys shared with the desktop (zettelapp/settings.py) and the Android-only ones. */
object Keys {
    const val THEME = "ui/theme"
    const val LANGUAGE = "ui/language"
    const val SORT = "notes/sort"
    const val LINE_BREAKS = "preview/lineBreaks"
    const val ALIGN = "preview/align"
    const val SUGGEST = "suggest/enabled"
    const val MIRROR = "links/mirror"
    const val WALLPAPER = "android/wallpaperColors"
    const val TEXT_SIZE = "android/readingTextSize"
    const val OPEN_IN = "android/openNotesIn" // reading | editing
}

class AppViewModel(app: Application, private val saved: SavedStateHandle) : AndroidViewModel(app) {
    var info by mutableStateOf<StartInfo?>(null)
        private set
    var startError by mutableStateOf<String?>(null)
        private set

    // Preferences the interface reads; stored by the core with the desktop's keys.
    var themeMode by mutableStateOf("system")
    var wallpaperColors by mutableStateOf(true)
    var readingTextSize by mutableStateOf(17)
    var openInEditing by mutableStateOf(false)
    var sort by mutableStateOf("modified")

    var tab by mutableStateOf(Tab.NOTES)
    val stack = mutableStateListOf<Route>()

    /** One-off messages for the snackbar. */
    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 8)
    val messages = _messages.asSharedFlow()

    // The note list.
    var query by mutableStateOf("")
        private set
    val tagFilter = mutableStateListOf<String>()
    var matchAllTags by mutableStateOf(false)
    var notes by mutableStateOf<List<NoteRow>>(emptyList())
        private set
    var notesLoaded by mutableStateOf(false)
        private set
    var tags by mutableStateOf<List<TagCount>>(emptyList())
        private set
    var linkTypes by mutableStateOf<List<LinkType>>(emptyList())
        private set

    /** The note opened last: the sorts by meaning and by links order the list around it. */
    var anchor by mutableStateOf<String?>(null)
        private set

    /** The note in the detail pane of a two-pane layout. */
    var selectedNote by mutableStateOf<String?>(null)

    /** The note the graph is centred on (a local graph), or null for the whole vault. */
    var graphCenter by mutableStateOf<String?>(null)

    /** Open notes, by id; each keeps its unsaved text across rotations. */
    private val editors = mutableMapOf<String, NoteEditor>()

    /** Bumped when anything in the vault changed, so screens reload what they show. */
    var generation by mutableStateOf(0)
        private set

    /** Bumped when the interface language changed, so every screen is composed again. */
    var languageVersion by mutableStateOf(0)
        private set

    private var listJob: Job? = null

    /** Ask your notes: its question and answer outlive the screen. */
    val ask = AskSession(this)

    init {
        restoreNavigation()
        viewModelScope.launch { start() }
    }

    /**
     * Android may end the process while the app is in the background; the open screens come
     * back from the saved state (their notes were saved when the app left the screen).
     */
    private fun restoreNavigation() {
        saved.get<String>(SAVED_TAB)?.let { name -> Tab.entries.firstOrNull { it.name == name }?.let { tab = it } }
        saved.get<ArrayList<String>>(SAVED_STACK)?.mapNotNull(Route::decode)?.let(stack::addAll)
        selectedNote = saved.get<String>(SAVED_NOTE)
        viewModelScope.launch {
            snapshotFlow { Triple(tab, stack.mapNotNull(Route::encode), selectedNote) }.collect { (t, routes, note) ->
                saved[SAVED_TAB] = t.name
                saved[SAVED_STACK] = ArrayList(routes)
                saved[SAVED_NOTE] = note
            }
        }
    }

    private suspend fun start() {
        try {
            val prefs: Map<String, JsonElement> = Core.call(
                "get_settings",
                "keys" to listOf(Keys.THEME, Keys.LANGUAGE, Keys.SORT, Keys.WALLPAPER, Keys.TEXT_SIZE, Keys.OPEN_IN),
            )
            themeMode = prefs[Keys.THEME].asStringOr("system")
            wallpaperColors = prefs[Keys.WALLPAPER].asBoolOr(true)
            readingTextSize = prefs[Keys.TEXT_SIZE].asStringOr("17").toIntOrNull() ?: 17
            openInEditing = prefs[Keys.OPEN_IN].asStringOr("reading") == "editing"
            sort = prefs[Keys.SORT].asStringOr("modified").let { if (it in SORTS) it else "modified" }
            val language = prefs[Keys.LANGUAGE].asStringOr("system")
            val started: StartInfo = Core.call("start", "language" to language, "system_language" to Tr.systemCode())
            Tr.load(getApplication(), started.language)
            info = started
            refreshAll()
        } catch (e: CoreException) {
            startError = e.message
        } catch (e: Exception) {
            startError = e.message ?: e.toString()
        }
    }

    fun say(message: String) {
        _messages.tryEmit(message)
    }

    /** Run [block] against the core, reporting a failure in the snackbar. */
    fun launchCore(block: suspend () -> Unit): Job = viewModelScope.launch {
        try {
            block()
        } catch (e: CoreException) {
            say(e.message ?: "")
        }
    }

    // --- preferences --------------------------------------------------------

    fun putSetting(key: String, value: Any) = launchCore {
        Core.call<Ok>("put_setting", "key" to key, "value" to value)
    }

    /** Switch the interface language (a code from Tr.languages, or "system") right away. */
    fun changeLanguage(code: String) = launchCore {
        Core.call<Ok>("put_setting", "key" to Keys.LANGUAGE, "value" to code)
        val started: StartInfo = Core.call("start", "language" to code, "system_language" to Tr.systemCode())
        Tr.load(getApplication(), started.language)
        info = started
        languageVersion++
        refreshAll()
    }

    fun changeSort(value: String) {
        sort = value
        putSetting(Keys.SORT, value)
        refreshNotes()
    }

    // --- navigation ---------------------------------------------------------

    val top: Route? get() = stack.lastOrNull()

    fun push(route: Route) {
        if (stack.lastOrNull() != route) stack.add(route)
    }

    fun back(): Boolean {
        val gone = stack.removeLastOrNull() ?: return false
        if (gone is Route.Note && stack.none { it is Route.Note && it.id == gone.id }) closeEditor(gone.id)
        return true
    }

    fun selectTab(value: Tab) {
        while (stack.isNotEmpty()) back()
        tab = value
    }

    /** The current tab's button was tapped again: go back to where the tab starts. */
    fun reselectTab() {
        if (tab == Tab.GRAPH) graphCenter = null
    }

    /** Open a note: in the detail pane when there is one, else as a screen of its own. */
    fun openNote(id: String, twoPane: Boolean) {
        if (anchor != id) {
            anchor = id
            if (sort == "meaning" || sort == "distance") refreshNotes()
        }
        if (twoPane) {
            val previous = selectedNote
            stack.removeAll { it is Route.Note }
            tab = Tab.NOTES
            selectedNote = id
            if (previous != null && previous != id) closeEditor(previous)
            editor(id)
        } else {
            push(Route.Note(id))
            editor(id)
        }
    }

    /**
     * The window changed between one pane and two (a rotation, a folding phone): the note open
     * full screen moves into the detail pane, or the other way round.
     */
    fun adaptTo(twoPane: Boolean) {
        if (twoPane) {
            val open = stack.filterIsInstance<Route.Note>().lastOrNull() ?: return
            stack.filterIsInstance<Route.Note>().map { it.id }.distinct().filter { it != open.id }.forEach(::closeEditor)
            selectedNote?.takeIf { it != open.id }?.let(::closeEditor)
            stack.removeAll { it is Route.Note }
            selectedNote = open.id
            tab = Tab.NOTES
        } else {
            val id = selectedNote ?: return
            selectedNote = null
            if (tab == Tab.NOTES && stack.isEmpty()) push(Route.Note(id)) else closeEditor(id)
        }
    }

    /** Open Ask with the question about [id], which is sent first. */
    fun askAbout(id: String, title: String) {
        ask.about = com.dutrairs.zettelapp.core.AskSource(id, title.ifBlank { tr("Untitled") })
        push(Route.Ask)
    }

    fun handleDeepLink(uri: Uri, twoPane: Boolean) {
        if (uri.scheme == "zettelapp" && uri.host == "note") {
            val id = uri.pathSegments.firstOrNull() ?: return
            openNote(id, twoPane)
        }
    }

    // --- import and export ---------------------------------------------------

    /** Export the vault as [fmt] ("markdown" or "anki") to the document the user created. */
    fun exportVault(fmt: String, target: Uri) = launchCore {
        val context = getApplication<Application>()
        val staged = File(context.cacheDir, "export/vault.${if (fmt == "anki") "apkg" else "zip"}")
        staged.parentFile?.mkdirs()
        try {
            val done: Exported = Core.call("export_vault", "fmt" to fmt, "path" to staged.absolutePath)
            withContext(Dispatchers.IO) {
                context.contentResolver.openOutputStream(target, "wt")?.use { out ->
                    staged.inputStream().use { it.copyTo(out) }
                } ?: throw CoreException(tr("The file could not be saved."))
            }
            val items = mutableListOf(
                trn("{n} note", "{n} notes", done.notes),
                trn("{n} link", "{n} links", done.links),
            )
            if (done.cards > 0) items += trn("{n} flashcard", "{n} flashcards", done.cards)
            say(tr("Exported {items}", "items" to items.joinToString(", ")))
        } finally {
            staged.delete()
        }
    }

    /**
     * Import the document at [source]: a ZettelApp archive or JSON export, Markdown files or a
     * zip of them, an Evernote export. It is copied into the cache under its own name first
     * (Python can't read content:// addresses; the history names the import after the file).
     * With [open], a single new note opens, as when a Markdown file comes from another app.
     */
    fun importFile(source: Uri, twoPane: Boolean, open: Boolean = false) = launchCore {
        val context = getApplication<Application>()
        val folder = File(context.cacheDir, "import").apply { deleteRecursively(); mkdirs() }
        val staged = File(folder, displayName(source))
        try {
            withContext(Dispatchers.IO) {
                context.contentResolver.openInputStream(source)?.use { input ->
                    staged.outputStream().use { input.copyTo(it) }
                } ?: throw CoreException(tr("The file could not be read."))
            }
            val done: Imported = Core.call("import_file", "path" to staged.absolutePath)
            refreshAll()
            say(importSummary(done))
            val opened = done.opened
            if (open && opened != null) openNote(opened, twoPane)
        } finally {
            folder.deleteRecursively()
        }
    }

    /** Every flashcard to AnkiDroid on this phone (its permission granted): new ones added, the rest updated. */
    fun sendToAnkiDroid() = launchCore {
        say(tr("Sending flashcards to AnkiDroid…"))
        val done: AnkiSent = Core.call("send_to_ankidroid")
        var text = tr("Anki sync finished: {added} added, {updated} updated", "added" to done.added, "updated" to done.updated)
        if (done.failed > 0) {
            text += tr(", {failed} failed", "failed" to done.failed) + ".\n" + done.errors.take(3).joinToString("\n")
        } else {
            text += "."
        }
        say(text)
    }

    /** The name the document gives itself, made safe as a file name in the cache. */
    private fun displayName(source: Uri): String {
        val context = getApplication<Application>()
        val name = runCatching {
            context.contentResolver.query(source, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                if (it.moveToFirst()) it.getString(0) else null
            }
        }.getOrNull() ?: source.lastPathSegment?.substringAfterLast('/') ?: "import"
        return name.replace(Regex("""[\\/:*?"<>|\x00-\x1f]"""), "_").take(120).ifBlank { "import" }
    }

    private fun importSummary(done: Imported): String {
        val items = listOf(
            trn("{n} note", "{n} notes", done.notes),
            trn("{n} link", "{n} links", done.links),
            trn("{n} flashcard", "{n} flashcards", done.cards),
            trn("{n} image", "{n} images", done.images),
        )
        var text = tr("Imported {items}.", "items" to items.joinToString(", "))
        if (done.skipped > 0) {
            text += " " + trn("{n} unchanged note was skipped.", "{n} unchanged notes were skipped.", done.skipped)
        }
        if (done.warnings.isNotEmpty()) {
            text += "\n" + tr("Some items were skipped:") + " " + done.warnings.take(3).joinToString("; ")
        }
        return text
    }

    // --- the note list -------------------------------------------------------

    fun search(text: String) {
        query = text
        refreshNotes(debounce = true)
    }

    fun toggleTag(tag: String) {
        if (!tagFilter.remove(tag)) tagFilter.add(tag)
        refreshNotes()
    }

    fun clearTags() {
        tagFilter.clear()
        refreshNotes()
    }

    fun refreshNotes(debounce: Boolean = false) {
        listJob?.cancel()
        listJob = viewModelScope.launch {
            if (debounce) delay(180)
            try {
                notes = Core.call(
                    "list_notes",
                    "query" to query,
                    "tags" to tagFilter.toList(),
                    "match_all" to matchAllTags,
                    "sort" to sort,
                    "anchor" to anchor,
                )
                notesLoaded = true
            } catch (e: CoreException) {
                say(e.message ?: "")
            }
        }
    }

    fun refreshAll() {
        generation++
        refreshNotes()
        launchCore {
            tags = Core.call("tags")
            linkTypes = Core.call("link_types")
        }
    }

    fun createNote(twoPane: Boolean, title: String = "", body: String = "") = launchCore {
        val doc: NoteDoc = Core.call("create_note", "title" to title, "body" to body)
        refreshAll()
        editor(doc.id, doc).editing = true
        openNote(doc.id, twoPane)
    }

    // --- open notes ----------------------------------------------------------

    fun editor(id: String, doc: NoteDoc? = null): NoteEditor =
        editors.getOrPut(id) { NoteEditor(id, this).also { it.load(doc) } }

    private fun closeEditor(id: String) {
        editors.remove(id)?.close()
    }

    /** Save every open note now (the app is going to the background). */
    fun flushAll() {
        editors.values.forEach { it.flush() }
    }

    fun trashNote(id: String) = launchCore {
        editors[id]?.flush()
        Core.call<Ok>("trash_note", "note_id" to id)
        stack.removeAll { it is Route.Note && it.id == id }
        editors.remove(id)?.close()
        if (selectedNote == id) selectedNote = null
        refreshAll()
        say(tr("Moved to the trash"))
    }

    fun duplicateNote(id: String, twoPane: Boolean) = launchCore {
        editors[id]?.flush()
        val doc: NoteDoc = Core.call("duplicate_note", "note_id" to id)
        refreshAll()
        openNote(doc.id, twoPane)
    }

    /** A note's mind map was saved: its reading view shows the new one. */
    fun mindMapSaved(id: String) {
        editors[id]?.refreshDerived()
        noteSaved()
    }

    /** Notes changed underneath the open ones (a version restored, a batch undone): show them anew. */
    fun reloadOpenNotes() {
        editors.values.forEach { it.reload() }
        refreshAll()
    }

    internal fun noteSaved() {
        generation++
        refreshNotes()
        viewModelScope.launch {
            runCatching { tags = Core.call("tags") }
        }
    }

    override fun onCleared() {
        flushAll()
        super.onCleared()
    }

    companion object {
        val SORTS = listOf("modified", "created", "title", "links")
        private const val SAVED_TAB = "tab"
        private const val SAVED_STACK = "stack"
        private const val SAVED_NOTE = "selectedNote"
    }
}

/** One open note: its text being edited, what it renders to and what it links to. */
@OptIn(FlowPreview::class)
class NoteEditor(val id: String, private val vm: AppViewModel) {
    var doc by mutableStateOf<NoteDoc?>(null)
        private set
    val title = TextFieldState()
    val body = TextFieldState()
    val manualTags = mutableStateListOf<String>()
    var url by mutableStateOf("")
    var editing by mutableStateOf(vm.openInEditing)
    var rendered by mutableStateOf<Rendered?>(null)
        private set
    var details by mutableStateOf(NoteDetails())
        private set
    var suggestions by mutableStateOf<List<Suggestion>?>(null)
        private set
    var missing by mutableStateOf(false)
        private set
    private var saving: Job? = null
    private var dirty = false
    private val watchers = mutableListOf<Job>()

    fun load(initial: NoteDoc? = null) {
        vm.launchCore {
            val fresh: NoteDoc = initial ?: try {
                Core.call("open_note", "note_id" to id)
            } catch (e: CoreException) {
                missing = true
                throw e
            }
            setFrom(fresh)
            watch()
            refreshDerived()
        }
    }

    @OptIn(ExperimentalFoundationApi::class) // the undo history
    private fun setFrom(fresh: NoteDoc) {
        doc = fresh
        title.edit { replace(0, length, fresh.title) }
        body.edit { replace(0, length, fresh.body) }
        title.undoState.clearHistory()
        body.undoState.clearHistory()
        manualTags.clear()
        manualTags.addAll(fresh.manualTags)
        url = fresh.url
    }

    private fun watch() {
        val changes = snapshotFlow { listOf(title.text.toString(), body.text.toString(), manualTags.toList(), url) }
            .drop(1)
        watchers += vm.viewModelScope.launch { changes.collect { dirty = true } }
        watchers += vm.viewModelScope.launch { changes.debounce(AUTOSAVE_MS).collect { save() } }
    }

    /** Save now if anything changed. */
    fun flush() {
        if (dirty) save()
    }

    /** The note was closed: save what is pending and stop watching its text. */
    fun close() {
        flush()
        watchers.forEach { it.cancel() }
        watchers.clear()
    }

    private fun save() {
        val current = doc ?: return
        if (current.deleted) return
        dirty = false
        val t = title.text.toString()
        val b = body.text.toString()
        val tags = manualTags.toList()
        val u = url
        saving = vm.launchCore {
            val saved: NoteDoc = Core.call(
                "save_note", "note_id" to id, "title" to t, "body" to b, "tags" to tags, "url" to u,
            )
            if (saved.modified != current.modified || saved.tags != current.tags) {
                doc = saved
                vm.noteSaved()
                refreshDerived()
            }
        }
    }

    /** Read the note again, as the core has it now, dropping nothing unsaved (saved first). */
    fun reload() = vm.launchCore {
        saving?.join()
        if (dirty) save()
        saving?.join()
        val fresh: NoteDoc = try {
            Core.call("read_note", "note_id" to id)
        } catch (e: CoreException) {
            missing = true
            return@launchCore
        }
        setFrom(fresh)
        dirty = false
        refreshDerived()
    }

    fun refreshDerived() {
        vm.launchCore {
            details = Core.call("note_details", "note_id" to id)
            if (!editing) rendered = Core.call("render", "note_id" to id)
        }
    }

    fun showReading() {
        editing = false
        vm.launchCore {
            saving?.join()
            if (dirty) save()
            saving?.join()
            rendered = Core.call("render", "note_id" to id)
        }
    }

    fun loadSuggestions() {
        vm.launchCore { suggestions = Core.call("suggestions", "note_id" to id) }
    }

    fun answerSuggestion(other: String, accepted: Boolean, type: String = "related") = vm.launchCore {
        Core.call<Ok>("suggestion_feedback", "src" to id, "dst" to other, "accepted" to accepted, "link_type" to type)
        suggestions = suggestions?.filterNot { it.id == other }
        if (accepted) {
            vm.noteSaved()
            refreshDerived()
        }
    }

    fun addLink(other: String, type: String) = vm.launchCore {
        Core.call<JsonElement>("add_link", "src" to id, "dst" to other, "link_type" to type)
        vm.noteSaved()
        refreshDerived()
    }

    fun removeLink(src: String, dst: String, type: String) = vm.launchCore {
        Core.call<Ok>("remove_link", "src" to src, "dst" to dst, "link_type" to type)
        vm.noteSaved()
        refreshDerived()
    }

    fun changeLinkType(src: String, dst: String, old: String, new: String) = vm.launchCore {
        Core.call<Ok>("change_link_type", "src" to src, "dst" to dst, "old_type" to old, "new_type" to new)
        vm.noteSaved()
        refreshDerived()
    }

    fun toggleTask(index: Int) = vm.launchCore {
        saving?.join()
        val saved: NoteDoc = Core.call("toggle_task", "note_id" to id, "index" to index)
        setFrom(saved)
        dirty = false
        rendered = Core.call("render", "note_id" to id)
        vm.noteSaved()
    }

    suspend fun resolve(href: String): ResolvedLink = Core.call("resolve_link", "href" to href)

    /** Copy a picture the user picked into the vault and insert it at the cursor. */
    fun insertImage(uri: Uri) = vm.launchCore {
        val context = vm.getApplication<Application>()
        val tmp = File(context.cacheDir, "picked-image")
        context.contentResolver.openInputStream(uri)?.use { input ->
            tmp.outputStream().use { input.copyTo(it) }
        } ?: throw CoreException(tr("The picture could not be read."))
        try {
            val added: ImageAdded = Core.call("add_image", "path" to tmp.absolutePath)
            insertAtCursor("\n" + added.markdown + "\n")
        } finally {
            tmp.delete()
        }
    }

    fun insertAtCursor(text: String) {
        body.edit {
            val start = selection.min
            val end = selection.max
            replace(start, end, text)
            selection = androidx.compose.ui.text.TextRange(start + text.length)
        }
    }

    companion object {
        const val AUTOSAVE_MS = 800L
    }
}
