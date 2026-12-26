package com.dutrairs.zettelapp.ui

import com.dutrairs.zettelapp.ui.notes.NOTE_FONTS
import android.app.Application
import android.net.Uri
import androidx.documentfile.provider.DocumentFile
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.theme.THEME_COLOURS
import com.dutrairs.zettelapp.core.Imported
import com.dutrairs.zettelapp.core.AnkiPreview
import com.dutrairs.zettelapp.core.AnkiSummary
import com.dutrairs.zettelapp.core.Exported
import com.dutrairs.zettelapp.core.ExportRequest
import com.dutrairs.zettelapp.core.AnkiSent
import com.dutrairs.zettelapp.core.SyncCheck
import com.dutrairs.zettelapp.core.SyncFolder
import com.dutrairs.zettelapp.core.SyncJoined
import com.dutrairs.zettelapp.core.SyncPictures
import com.dutrairs.zettelapp.core.SyncRound
import com.dutrairs.zettelapp.core.SyncVault
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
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
import com.dutrairs.zettelapp.core.Alarms
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.NoteAlarm
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.ImageAdded
import com.dutrairs.zettelapp.core.LinkType
import com.dutrairs.zettelapp.core.NoteDetails
import com.dutrairs.zettelapp.core.NoteDoc
import com.dutrairs.zettelapp.core.NoteRow
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.Followed
import com.dutrairs.zettelapp.core.Rendered
import com.dutrairs.zettelapp.core.ResolvedLink
import com.dutrairs.zettelapp.core.StartInfo
import com.dutrairs.zettelapp.core.VaultEntry
import com.dutrairs.zettelapp.core.VaultOpened
import com.dutrairs.zettelapp.core.Suggestion
import com.dutrairs.zettelapp.core.TagCount
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.asBoolOr
import com.dutrairs.zettelapp.core.asStringOr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.ask.AskSession
import com.dutrairs.zettelapp.ui.notes.MindMapState
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.encodeToJsonElement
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
    /** A session: [noteIds], or the notes up to [depth] links [around] a note, or a [tag]'s, or all. */
    data class Quiz(
        val mode: String,
        val noteIds: List<String>? = null,
        val dueOnly: Boolean = true,
        val count: Int = 20,
        val around: String? = null,
        val depth: Int = 2,
        val tag: String? = null,
    ) : Route
    data class MindMap(val id: String) : Route
    data class History(val id: String) : Route
    data object Activity : Route
    data object Ask : Route
    data object WifiSync : Route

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
            WifiSync -> "wifi"
        }

        fun decode(text: String): Route? = when {
            text.startsWith("note:") -> Note(text.removePrefix("note:"))
            text.startsWith("mindmap:") -> MindMap(text.removePrefix("mindmap:"))
            text.startsWith("history:") -> History(text.removePrefix("history:"))
            text == "activity" -> Activity
            text == "ask" -> Ask
            text == "wifi" -> WifiSync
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
    const val COLOUR = "ui/colour/" // + a name from THEME_COLOURS: "#rrggbb", or "" for the theme's
    const val LANGUAGE = "ui/language"
    const val SORT = "notes/sort"
    const val FONT = "editor/fontFamily" // the note text's: a key of NOTE_FONTS
    const val LINE_BREAKS = "preview/lineBreaks"
    const val ALIGN = "preview/align"
    const val LINE_SPACING = "preview/lineSpacing" // percent of the text size
    const val PARAGRAPH_SPACING = "preview/paragraphSpacing" // under a paragraph, percent of the text size
    const val SUGGEST = "suggest/enabled"
    const val SUGGEST_FEATURES = "suggest/features" // none chosen: all of them
    const val SUGGEST_LIMIT = "suggest/limit"
    const val SUGGEST_MIN_PROB = "suggest/minProbability"
    const val SUGGEST_PRIOR = "suggest/priorStrength"
    const val SEARCH_FUZZY_WEIGHT = "search/fuzzyWeight"
    const val SEARCH_LEXICAL_WEIGHT = "search/lexicalWeight"
    const val SEARCH_SEMANTIC_WEIGHT = "search/semanticWeight"
    const val SEARCH_ONTOLOGY_WEIGHT = "search/ontologyWeight"
    const val SEARCH_ADAPTIVE = "search/adaptiveEnabled" // learn from Relevant / Not relevant marks
    const val SEARCH_ADAPTIVE_STATE = "search/adaptiveState"
    const val MIRROR = "links/mirror"
    const val WALLPAPER = "android/wallpaperColors"
    const val TEXT_SIZE = "android/readingTextSize"
    const val OPEN_IN = "android/openNotesIn" // reading | editing
    const val AUTOSAVE = "editor/autosaveMs" // save after typing stops for this long
    const val ASK_BUTTON = "android/askButton" // Ask your notes has a button on the notes list
    const val GRAPH = "android/graph" // the graph view's options (GraphPrefs)
    const val SYNC_FOLDER = "android/syncFolder" // the picked folder's tree URI
    const val SYNC_DECLINED = "android/syncDeclined" // vaults in it the user chose not to join
    const val SYNC_VAULT = "android/syncVault" // the vault the synced folder was chosen in
    const val WIFI = "sync/wifi" // sync over Wi-Fi with paired devices (shared with the desktop)
    const val ANKI_DECK = "anki/deck" // the deck flashcards go to (shared with the desktop)
    const val BACKUP_ENABLED = "backup/enabled" // a copy of the database once a day
    const val BACKUP_KEEP = "backup/keep" // how many copies to keep
    const val LINK_MIRROR = "links/mirror" // "" | top | bottom: also write a new [[link]] in the linked note
    const val LINKS_ALLOW_DUPLICATE = "links/allowDuplicate" // re-adding the same link creates a second one
}

/** The graph view's options, as the desktop's graph page has them. */
@Serializable
data class GraphPrefs(
    val colorBy: String = "tag", // tag | kmeans | hierarchical | none
    val k: Int = 0, // clusters wanted; 0 picks the best
    val overlap: Boolean = false,
    val group: Boolean = true, // as on the desktop: groups pulled together, each inside its frontier
    val labels: Boolean = true,
    val dims: Int = 2,
    val spin: Boolean = false, // 3D: turn slowly by itself
    val hiddenTypes: List<String> = emptyList(),
    val implied: Boolean = false, // draw the links that follow from those of a transitive type
    val hiddenTags: List<String> = emptyList(),
    val ungroupedTags: List<String> = emptyList(),
    val anyTag: Boolean = true, // a hidden tag hides a note that has it (else: all its tags hidden)
    val measure: String = "distance", // the diffusion's: distance | similarity
)

/** A vault in the synced folder this one could join, and how many notes of its own the phone has. */
data class SyncOffer(val vault: SyncVault, val ownNotes: Int)

/** A message for the snackbar, with a button ([action], such as Undo) when it has one. */
class Message(val text: String, val action: String? = null, val onAction: (() -> Unit)? = null)

class AppViewModel(app: Application, private val saved: SavedStateHandle) : AndroidViewModel(app) {
    var info by mutableStateOf<StartInfo?>(null)
        private set
    var startError by mutableStateOf<String?>(null)
        private set

    // Preferences the interface reads; stored by the core with the desktop's keys.
    var themeMode by mutableStateOf("system")
    var wallpaperColors by mutableStateOf(true)
    /** The colours chosen over the theme, by name (THEME_COLOURS): "#rrggbb", none for the theme's. */
    var themeColours by mutableStateOf<Map<String, String>>(emptyMap())
    var readingTextSize by mutableStateOf(17)
    var noteFont by mutableStateOf("")
        private set
    var openInEditing by mutableStateOf(false)
    /** How long after the last keystroke a note is saved, as the desktop's editor/autosaveMs. */
    var autosaveMs by mutableStateOf(800)
    var askButton by mutableStateOf(false)

    /** Notes are being picked on the list: New note steps aside until the picking ends. */
    var picking by mutableStateOf(false)
    var adaptiveSearch by mutableStateOf(false)
    var graphPrefs by mutableStateOf(GraphPrefs())
        private set
    var sort by mutableStateOf("modified")

    var tab by mutableStateOf(Tab.NOTES)
    val stack = mutableStateListOf<Route>()

    /** One-off messages for the snackbar. */
    private val _messages = MutableSharedFlow<Message>(extraBufferCapacity = 8)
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

    /** The names a [[link]] can have before its ::, null until they are known. */
    var linkTypeNames by mutableStateOf<Set<String>?>(null)
        private set

    /** The note opened last: the sorts by meaning and by links order the list around it. */
    var anchor by mutableStateOf<String?>(null)
        private set

    /** The note in the detail pane of a two-pane layout. */
    var selectedNote by mutableStateOf<String?>(null)

    private var centerOfGraph by mutableStateOf<String?>(null)

    /** The note the graph is centred on (a local graph), or null for the whole vault. It is selected too. */
    var graphCenter: String?
        get() = centerOfGraph
        set(value) {
            centerOfGraph = value
            graphSelected = value
        }

    /** The note selected in the graph, with its card open: kept while another tab is shown. */
    var graphSelected by mutableStateOf<String?>(null)

    /** Open notes, by id; each keeps its unsaved text across rotations. A note left with a
     *  save that failed stays here too, so its text comes back when it is opened again. */
    private val editors = mutableMapOf<String, NoteEditor>()

    /** Mind maps left with a save that failed: opening them again brings their changes back. */
    private val unsavedMaps = mutableMapOf<String, MindMapState>()

    /** Bumped when anything in the vault changed, so screens reload what they show. */
    var generation by mutableStateOf(0)
        private set

    /** Bumped when the interface language changed, so every screen is composed again. */
    var languageVersion by mutableStateOf(0)
        private set

    private var listJob: Job? = null
    private var tagsJob: Job? = null

    /** Ask your notes: its question and answer outlive the screen. */
    val ask = AskSession(this)

    /** Sync over Wi-Fi with paired devices: see [WifiSync]. Before init, which starts it. */
    val wifi = WifiSync(this)
    val quest = QuestRunner(this)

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
                "keys" to listOf(
                    Keys.THEME, Keys.LANGUAGE, Keys.SORT, Keys.WALLPAPER, Keys.TEXT_SIZE, Keys.FONT, Keys.OPEN_IN, Keys.ASK_BUTTON, Keys.GRAPH, Keys.AUTOSAVE,
                    Keys.SEARCH_ADAPTIVE, Keys.SYNC_FOLDER, Keys.SYNC_DECLINED, Keys.SYNC_VAULT, Keys.WIFI,
                ) + THEME_COLOURS.map { Keys.COLOUR + it },
            )
            themeMode = prefs[Keys.THEME].asStringOr("system")
            wallpaperColors = prefs[Keys.WALLPAPER].asBoolOr(true)
            themeColours = THEME_COLOURS.associateWith { prefs[Keys.COLOUR + it].asStringOr("") }.filterValues { it.isNotBlank() }
            readingTextSize = prefs[Keys.TEXT_SIZE].asStringOr("17").toIntOrNull() ?: 17
            noteFont = prefs[Keys.FONT].asStringOr("").takeIf { it in NOTE_FONTS } ?: ""
            openInEditing = prefs[Keys.OPEN_IN].asStringOr("reading") == "editing"
            autosaveMs = (prefs[Keys.AUTOSAVE].asStringOr("800").toIntOrNull() ?: 800).coerceIn(300, 10000)
            askButton = prefs[Keys.ASK_BUTTON].asBoolOr(false)
            adaptiveSearch = prefs[Keys.SEARCH_ADAPTIVE].asBoolOr(false)
            prefs[Keys.GRAPH]?.let { saved -> runCatching { graphPrefs = Core.json.decodeFromJsonElement<GraphPrefs>(saved) } }
            sort = prefs[Keys.SORT].asStringOr("modified").let { if (it in SORTS) it else "modified" }
            val language = prefs[Keys.LANGUAGE].asStringOr("system")
            val started: StartInfo = Core.call("start", "language" to language, "system_language" to Tr.systemCode())
            Tr.load(getApplication(), started.language)
            info = started
            refreshAll()
            checkAlarms()
            // The synced folder belongs to the vault it was chosen in. One chosen before there were
            // several vaults belongs to the vault there was: the one open at this first start.
            val savedFolder = prefs[Keys.SYNC_FOLDER].asStringOr("")
            var syncVault = prefs[Keys.SYNC_VAULT].asStringOr("")
            if (syncVault.isBlank() && savedFolder.isNotBlank()) {
                syncVault = started.vault
                Core.call<Ok>("put_setting", "key" to Keys.SYNC_VAULT, "value" to syncVault)
            }
            if (syncVault == started.vault) restoreSyncFolder(savedFolder, prefs[Keys.SYNC_DECLINED])
            viewModelScope.launch { quest.startUp() }
            try {
                wifi.restore(prefs[Keys.WIFI].asBoolOr(false))
            } catch (e: CoreException) {
                say(e.message ?: "") // Wi-Fi sync stays off; the notes are there
            }
        } catch (e: CoreException) {
            startError = e.message
        } catch (e: Exception) {
            startError = e.message ?: e.toString()
        }
    }

    fun say(message: String) {
        _messages.tryEmit(Message(message))
    }

    /** A message with a button, such as Undo, that runs [onAction] when tapped. */
    fun say(message: String, action: String, onAction: () -> Unit) {
        _messages.tryEmit(Message(message, action, onAction))
    }

    /** Run [block] against the core, reporting a failure in the snackbar. */
    /**
     * Notes' alarms: show those whose time has come (the system shows them on time, but not one
     * set on another device or while the phone was off), then schedule the rest with the system.
     */
    fun checkAlarms() {
        if (info == null) return // the vault is not open yet: the start checks them
        launchCore {
            val context = getApplication<Application>()
            Alarms.showDue(context, Core.call<List<NoteAlarm>>("take_due_alarms"))
            Alarms.schedule(context, Core.call<List<NoteAlarm>>("pending_alarms"))
        }
    }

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

    /** The note text's font, a key of NOTE_FONTS ("" is the theme's), for every note. */
    fun chooseNoteFont(name: String) {
        noteFont = name
        putSetting(Keys.FONT, name)
    }

    /** Choose colour [name] over the theme ("" goes back to the theme's), and keep it. */
    fun setThemeColour(name: String, hex: String) {
        themeColours = if (hex.isBlank()) themeColours - name else themeColours + (name to hex)
        putSetting(Keys.COLOUR + name, hex)
    }

    /** Change the graph view's options, and keep them. */
    fun updateGraph(change: GraphPrefs.() -> GraphPrefs) {
        graphPrefs = graphPrefs.change()
        putSetting(Keys.GRAPH, Core.json.encodeToJsonElement(graphPrefs))
    }

    /** Switch the interface language (a code from Tr.languages, or "system") right away. */
    fun changeLanguage(code: String) = launchCore {
        Core.call<Ok>("put_setting", "key" to Keys.LANGUAGE, "value" to code)
        val started: StartInfo = Core.call("start", "language" to code, "system_language" to Tr.systemCode())
        Tr.load(getApplication(), started.language)
        info = started
        quest.reloadTexts()
        languageVersion++
        refreshAll()
    }

    /** The vaults on this phone, for Settings ▸ Vault. */
    suspend fun vaults(): List<VaultEntry> = Core.call("list_vaults")

    /**
     * Open another vault ([path]) or a new one ([newName]): the open notes are saved first, then
     * the app starts again on it, from the notes list. Its synced folder, if it has one, comes
     * back with it; another vault's is left alone.
     */
    fun switchVault(path: String? = null, newName: String? = null) = launchCore {
        val open = editors.values.toList()
        open.forEach { it.close() }
        open.forEach { it.settle() }
        val opened: VaultOpened = if (newName != null) Core.call("new_vault", "name" to newName)
        else Core.call("open_vault", "path" to path)
        editors.clear()
        stack.clear()
        selectedNote = null
        anchor = null // notes of the vault that was open
        graphCenter = null
        syncOffer = null
        tab = Tab.NOTES
        query = ""
        tagFilter.clear()
        wifi.vaultClosed()
        syncFolder = null
        syncFolderName = ""
        syncStatus = ""
        start()
        say(tr("Opened {name}.", "name" to opened.vaultName))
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
        val gone = stack.removeLastOrNull() ?: return closeSelected()
        if (gone is Route.Note && stack.none { it is Route.Note && it.id == gone.id }) closeEditor(gone.id)
        return true
    }

    /** With two panes, Back closes the note open beside the list before it leaves the app. */
    private fun closeSelected(): Boolean {
        val id = selectedNote?.takeIf { tab == Tab.NOTES } ?: return false
        selectedNote = null
        closeEditor(id)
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

    /** Open Ask your notes, unless it is open already. */
    fun openAsk() {
        if (top != Route.Ask) push(Route.Ask)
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

    /** Whether mind maps open drawn rather than as an outline, for the rest of the session. */
    var mindMapDrawn by mutableStateOf(false)

    /** What a screen makes (a picture, a map) written to the document the user created. */
    fun saveFile(target: Uri, done: String, bytes: suspend () -> ByteArray) = launchCore {
        val context = getApplication<Application>()
        val data = bytes()
        withContext(Dispatchers.IO) {
            telling(tr("The file could not be saved.")) {
                context.contentResolver.openOutputStream(target, "wt")?.use { it.write(data) }
                    ?: throw CoreException(tr("The file could not be saved."))
            }
        }
        say(done)
    }

    /** Export the notes in [request]'s format and scope to the document the user created. */
    fun exportVault(request: ExportRequest, target: Uri) = launchCore {
        val context = getApplication<Application>()
        val staged = File(context.cacheDir, "export/vault${request.extension}")
        staged.parentFile?.mkdirs()
        try {
            val done: Exported = Core.call(
                "export_vault",
                "fmt" to request.format,
                "path" to staged.absolutePath,
                "around" to request.around,
                "depth" to request.depth,
                "tag" to request.tag,
            )
            withContext(Dispatchers.IO) {
                telling(tr("The file could not be saved.")) {
                    context.contentResolver.openOutputStream(target, "wt")?.use { out ->
                        staged.inputStream().use { it.copyTo(out) }
                    } ?: throw CoreException(tr("The file could not be saved."))
                }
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
     * An Anki package stays there while its import screen ([ankiImport]) asks what it becomes.
     */
    fun importFile(source: Uri, twoPane: Boolean, open: Boolean = false) = launchCore {
        val context = getApplication<Application>()
        val name = displayName(source)
        val anki = name.substringAfterLast('.', "").lowercase() in ANKI_PACKAGES
        val folder = File(context.cacheDir, if (anki) "anki-import" else "import").apply { deleteRecursively(); mkdirs() }
        val staged = File(folder, name)
        var kept = false
        try {
            withContext(Dispatchers.IO) {
                telling(tr("The file could not be read.")) {
                    context.contentResolver.openInputStream(source)?.use { input ->
                        staged.outputStream().use { input.copyTo(it) }
                    } ?: throw CoreException(tr("The file could not be read."))
                }
            }
            if (anki) {
                kept = askAnki(staged)
                return@launchCore
            }
            val done: Imported = Core.call("import_file", "path" to staged.absolutePath)
            refreshAll()
            say(importSummary(done))
            val opened = done.opened
            if (open && opened != null) openNote(opened, twoPane)
        } finally {
            if (!kept) folder.deleteRecursively()
        }
    }

    /** An Anki package staged for import, and what it holds; its import screen shows while set. */
    data class AnkiImport(val path: String, val summary: AnkiSummary)

    var ankiImport by mutableStateOf<AnkiImport?>(null)
        private set

    /** Open the import screen for the package at [staged]; false when there is nothing in it. */
    private suspend fun askAnki(staged: File): Boolean {
        val summary: AnkiSummary = Core.call("anki_summary", "path" to staged.absolutePath)
        if (summary.notes == 0) {
            Core.call<Ok>("anki_close")
            say(tr("This Anki package holds no notes."))
            return false
        }
        ankiImport = AnkiImport(staged.absolutePath, summary)
        return true
    }

    /** One note of the package being imported as [choices] make it (core AnkiOptions, as a map). */
    suspend fun ankiPreview(choices: Map<String, Any?>, typeId: Long, index: Int): AnkiPreview {
        val path = ankiImport?.path ?: return AnkiPreview()
        return Core.call("anki_preview", "path" to path, "options" to choices, "type_id" to typeId, "index" to index)
    }

    /** Import the package as [choices] say, or with null leave it; either way the staged copy goes. */
    fun finishAnkiImport(choices: Map<String, Any?>?) = launchCore {
        val job = ankiImport ?: return@launchCore
        ankiImport = null
        try {
            if (choices == null) {
                Core.call<Ok>("anki_close")
                return@launchCore
            }
            val done: Imported = Core.call("import_file", "path" to job.path, "anki" to choices)
            refreshAll()
            say(importSummary(done))
        } finally {
            File(job.path).parentFile?.deleteRecursively()
        }
    }

    /**
     * The desktop's *Import Markdown Folder*: an Obsidian vault, a Notion export. The folder's
     * Markdown files and pictures are copied out of the picked tree (hidden folders such as
     * .obsidian left out, as the desktop leaves them), then imported as one folder.
     */
    fun importFolder(tree: Uri) = launchCore {
        val context = getApplication<Application>()
        val root = DocumentFile.fromTreeUri(context, tree) ?: throw CoreException(tr("The file could not be read."))
        val staging = File(context.cacheDir, "import").apply { deleteRecursively(); mkdirs() }
        val folder = File(staging, safeFileName(root.name ?: "Markdown"))
        try {
            withContext(Dispatchers.IO) {
                telling(tr("The file could not be read.")) { copyTree(context, root, folder, 0, intArrayOf(0)) }
            }
            val done: Imported = Core.call("import_file", "path" to folder.absolutePath)
            refreshAll()
            say(importSummary(done))
        } finally {
            staging.deleteRecursively()
        }
    }

    private fun copyTree(context: Application, from: DocumentFile, to: File, depth: Int, count: IntArray) {
        if (depth > MAX_FOLDER_DEPTH) return
        to.mkdirs()
        for (child in from.listFiles()) {
            val own = child.name ?: continue
            if (own.startsWith(".")) continue
            val name = safeFileName(own)
            if (child.isDirectory) {
                copyTree(context, child, File(to, name), depth + 1, count)
                continue
            }
            val ext = name.substringAfterLast('.', "").lowercase()
            val limit = when (ext) {
                "md" -> MAX_MARKDOWN_BYTES
                in FOLDER_PICTURES -> MAX_PICTURE_BYTES
                else -> continue
            }
            if (child.length() > limit) continue
            if (++count[0] > MAX_FOLDER_FILES) throw CoreException(tr("The folder contains too many Markdown files."))
            context.contentResolver.openInputStream(child.uri)?.use { input ->
                File(to, name).outputStream().use { input.copyTo(it) }
            }
        }
    }

    // --- sync through a folder -------------------------------------------------

    /** The folder the user keeps synchronised, or null; rounds run on start, on leaving and on demand. */
    var syncFolder by mutableStateOf<Uri?>(null)
        private set
    var syncFolderName by mutableStateOf("")
        private set

    /** How the last round went, for Settings. */
    var syncStatus by mutableStateOf("")
        private set
    var syncing by mutableStateOf(false)
        private set

    /** A vault in the folder this one could join: a dialog asks what becomes of the phone's notes. */
    var syncOffer by mutableStateOf<SyncOffer?>(null)
        private set
    private var syncDeclined = setOf<String>()
    private val syncLock = Mutex()

    private suspend fun restoreSyncFolder(saved: String, declined: JsonElement?) {
        if (saved.isBlank()) return
        val tree = Uri.parse(saved)
        syncDeclined = (declined as? JsonArray)?.mapNotNull { it.jsonPrimitive.contentOrNull }?.toSet().orEmpty()
        syncFolder = tree
        val folder = SyncFolder(getApplication(), tree)
        syncFolderName = withContext(Dispatchers.IO) { folder.name() }
        syncNow()
    }

    /** Sync through [tree] from now on (the user picked it), starting with a round. */
    fun chooseSyncFolder(tree: Uri) = launchCore {
        val context = getApplication<Application>()
        syncFolder?.takeIf { it != tree }?.let { SyncFolder.forget(context, it) }
        SyncFolder.remember(context, tree)
        val folder = SyncFolder(context, tree)
        syncFolderName = withContext(Dispatchers.IO) {
            folder.clearStaging()
            folder.name()
        }
        syncFolder = tree
        syncStatus = ""
        syncDeclined = emptySet()
        Core.call<Ok>("put_setting", "key" to Keys.SYNC_FOLDER, "value" to tree.toString())
        Core.call<Ok>("put_setting", "key" to Keys.SYNC_DECLINED, "value" to emptyList<String>())
        Core.call<Ok>("put_setting", "key" to Keys.SYNC_VAULT, "value" to (info?.vault ?: ""))
        syncNow(manual = true)
    }

    /** No more rounds: the notes stay here, and the folder keeps what was sent. */
    fun stopSyncing() = launchCore {
        val tree = syncFolder ?: return@launchCore
        val context = getApplication<Application>()
        SyncFolder.forget(context, tree)
        withContext(Dispatchers.IO) { SyncFolder(context, tree).clearStaging() }
        syncFolder = null
        syncFolderName = ""
        syncStatus = ""
        Core.call<Ok>("put_setting", "key" to Keys.SYNC_FOLDER, "value" to "")
    }

    /**
     * One round. [manual] (Sync now, a folder just picked) says how it went; the rounds on
     * start say so only when notes came in; [leaving] (the app went to the background, its
     * notes already saved) says nothing and never asks about joining.
     */
    fun syncNow(manual: Boolean = false, leaving: Boolean = false): Job = viewModelScope.launch {
        val tree = syncFolder ?: return@launch
        if (!syncLock.tryLock()) return@launch
        syncing = true
        try {
            if (!leaving) flushAll()
            val folder = SyncFolder(getApplication(), tree)
            withContext(Dispatchers.IO) { folder.copyIn() }
            val check: SyncCheck = Core.call("sync_check", "folder" to folder.staging.absolutePath)
            val other = check.others.firstOrNull { it.id !in syncDeclined }
            when {
                other == null -> syncRound(folder, manual)
                // Nothing of its own to lose (only the starter notes): it simply joins.
                !check.joined && check.ownNotes == 0 -> {
                    syncJoin(folder, other.id, replace = false)
                    syncRound(folder, manual)
                }
                leaving -> if (check.joined) syncRound(folder, manual = false)
                else -> {
                    if (check.joined) syncRound(folder, manual)
                    syncOffer = SyncOffer(other, check.ownNotes)
                }
            }
        } catch (e: CoreException) {
            syncFailed(e.message ?: "", leaving)
        } catch (e: Exception) {
            syncFailed(tr("ZettelApp can't reach the synced folder. Choose it again in Settings."), leaving)
        } finally {
            syncing = false
            syncLock.unlock()
        }
    }

    private fun syncFailed(message: String, leaving: Boolean) {
        syncStatus = message
        if (!leaving) say(message)
    }

    /** The answer to [syncOffer]: "merge", "replace" (after a backup) or "later". */
    fun answerSyncOffer(choice: String) = viewModelScope.launch {
        val offer = syncOffer ?: return@launch
        syncOffer = null
        val tree = syncFolder ?: return@launch
        if (choice == "later") {
            syncDeclined = syncDeclined + offer.vault.id
            runCatching { Core.call<Ok>("put_setting", "key" to Keys.SYNC_DECLINED, "value" to syncDeclined.toList()) }
            return@launch
        }
        syncLock.withLock {
            syncing = true
            try {
                val folder = SyncFolder(getApplication(), tree)
                flushAll()
                syncJoin(folder, offer.vault.id, replace = choice == "replace")
                syncRound(folder, manual = true)
            } catch (e: CoreException) {
                syncFailed(e.message ?: "", leaving = false)
            } catch (e: Exception) {
                syncFailed(tr("ZettelApp can't reach the synced folder. Choose it again in Settings."), leaving = false)
            } finally {
                syncing = false
            }
        }
    }

    private suspend fun syncJoin(folder: SyncFolder, vaultId: String, replace: Boolean) {
        Core.call<SyncJoined>(
            "sync_join", "folder" to folder.staging.absolutePath, "vault_id" to vaultId, "replace" to replace,
        )
        syncDeclined = emptySet()
        runCatching { Core.call<Ok>("put_setting", "key" to Keys.SYNC_DECLINED, "value" to emptyList<String>()) }
        reloadOpenNotes() // the starter notes (or all of them) went, whatever the round brings
    }

    private suspend fun syncRound(folder: SyncFolder, manual: Boolean) {
        flushAll() // typed while the logs were copied in: saved before theirs is weighed
        val done: SyncRound =
            Core.call("sync_round", "folder" to folder.staging.absolutePath, "target" to folder.tree.toString())
        val pictures = withContext(Dispatchers.IO) { folder.copyOut(done.ownLog, done.have, done.need, File(done.assets)) }
        val received = if (pictures.isEmpty()) 0 else {
            Core.call<SyncPictures>("sync_pictures", "folder" to folder.staging.absolutePath, "names" to pictures).received
        }
        if (done.imported > 0 || received > 0) reloadOpenNotes()
        var text = tr(
            "Synced: {exported} notes sent, {imported} notes brought in ({peers} other devices seen).",
            "exported" to done.exported, "imported" to done.imported, "peers" to done.peers,
        )
        if (done.conflicts > 0) {
            text += " " + trn(
                "{n} replaced an edit made here: see Activity ▸ Conflicts.",
                "{n} replaced edits made here: see Activity ▸ Conflicts.",
                done.conflicts,
            )
        }
        val time = LocalTime.now().format(DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT))
        syncStatus = tr("Last synced at {time}", "time" to time) + " · " + text
        if (manual || done.imported > 0 || done.conflicts > 0) say(text)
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
        return safeFileName(name).ifBlank { "import" }
    }

    /**
     * [name] as a file in the app's own storage can have it: no "/", and no more than the 255
     * bytes that fit there (fewer letters of Japanese or Russian than of English), its ending
     * kept. Anything else stays, as links between imported files go by their names.
     */
    private fun safeFileName(name: String): String {
        val plain = name.replace(Regex("""[/\x00-\x1f]"""), "_")
        val safe = if (plain == "." || plain == "..") "_" else plain
        val dot = safe.lastIndexOf('.')
        val ending = if (dot > 0 && safe.length - dot <= 16) safe.substring(dot) else ""
        var stem = safe.removeSuffix(ending)
        while ((stem + ending).toByteArray().size > MAX_NAME_BYTES) {
            stem = stem.dropLast(if (stem.last().isLowSurrogate()) 2 else 1)
        }
        return stem + ending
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
            linkTypeNames = Core.call<List<String>>("link_type_names").toSet()
        }
    }

    /** Add a link type, or change the one it has the id of; [then] gets it as saved. */
    fun saveLinkType(type: LinkType, then: (LinkType) -> Unit = {}) = launchCore {
        val saved: LinkType = Core.call(
            "save_link_type",
            "type_id" to type.id, "label" to type.label, "inverse_label" to type.inverseLabel,
            "color" to type.color, "directed" to type.directed, "line_style" to type.lineStyle,
            "arrow" to type.arrow, "start_arrow" to type.startArrow, "transitive" to type.transitive,
        )
        then(saved)
        refreshAll()
    }

    fun createNote(twoPane: Boolean, title: String = "", body: String = "") = launchCore {
        val doc: NoteDoc = Core.call("create_note", "title" to title, "body" to body)
        refreshAll()
        editor(doc.id, doc).editing = true
        openNote(doc.id, twoPane)
    }

    // --- open notes ----------------------------------------------------------

    fun editor(id: String, doc: NoteDoc? = null): NoteEditor =
        editors.getOrPut(id) { NoteEditor(id, this).also { it.load(doc) } }.also { it.reopen() }

    private fun closeEditor(id: String) {
        val editor = editors[id] ?: return
        editor.close()
        viewModelScope.launch {
            editor.settle()
            // Saved: it can go. Not saved: it stays, for the note opened again, the app being
            // left or a sync round to try once more.
            if (editor.done && editors[id] === editor) {
                editors.remove(id)
                // A New note left without a word in it goes, rather than stay as Untitled.
                val gone = runCatching {
                    Core.call<JsonObject>("discard_if_empty", "note_id" to id)["discarded"]?.jsonPrimitive?.booleanOrNull
                }.getOrNull() == true
                if (gone) refreshNotes()
            }
        }
    }

    internal fun keepMindMap(state: MindMapState) {
        unsavedMaps[state.noteId] = state
    }

    internal fun takeMindMap(noteId: String): MindMapState? = unsavedMaps.remove(noteId)

    internal fun mindMapKept(state: MindMapState) {
        if (unsavedMaps[state.noteId] === state) unsavedMaps.remove(state.noteId)
    }

    /** Save every open note now (before a sync round, or a rotation). */
    fun flushAll() {
        editors.values.toList().forEach { it.flush() }
        unsavedMaps.values.toList().forEach { it.flush() }
    }

    /** The app is leaving the screen and may be killed: save, and finish any rename. */
    fun finishTitles() {
        editors.values.toList().forEach { it.finishTitle() }
        unsavedMaps.values.toList().forEach { it.flush() }
    }

    /** A rename was written into other notes' texts: show those as they are now. */
    internal fun linksRewritten(renamed: String) {
        editors.values.filter { it.id != renamed }.forEach { it.reload() }
        editors[renamed]?.refreshDerived()
        noteSaved()
    }

    fun trashNote(id: String) = launchCore {
        editors[id]?.let { it.finishTitle(); it.settle() }
        Core.call<Ok>("trash_note", "note_id" to id)
        stack.removeAll { it is Route.Note && it.id == id }
        editors.remove(id)?.close()
        if (selectedNote == id) selectedNote = null
        refreshAll()
        sayTrashed(listOf(id))
    }

    /** Moved to the trash, with Undo: the notes come back. */
    private fun sayTrashed(ids: List<String>) {
        say(tr("Moved to the trash"), tr("Undo")) {
            launchCore {
                for (id in ids) Core.call<Ok>("restore_note", "note_id" to id)
                refreshAll()
            }
        }
    }

    /** Search results marked relevant or not: the kinds of match they were found by count for more or less. */
    fun searchFeedback(ids: List<String>, relevant: Boolean) = launchCore {
        for (id in ids) Core.call<Ok>("search_feedback", "note_id" to id, "relevant" to relevant)
        refreshNotes()
        say(if (relevant) tr("Marked as relevant.") else tr("Marked as not relevant."))
    }

    /** Trash several notes at once, picked in the list. */
    fun trashNotes(ids: List<String>) = launchCore {
        for (id in ids) {
            editors[id]?.let { it.finishTitle(); it.settle() }
            Core.call<Ok>("trash_note", "note_id" to id)
            stack.removeAll { it is Route.Note && it.id == id }
            editors.remove(id)?.close()
            if (selectedNote == id) selectedNote = null
        }
        refreshAll()
        sayTrashed(ids)
    }

    /** Copy several notes at once, picked in the list; the copies join the list. */
    fun duplicateNotes(ids: List<String>) = launchCore {
        for (id in ids) {
            editors[id]?.flush()
            Core.call<NoteDoc>("duplicate_note", "note_id" to id)
        }
        refreshAll()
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

    /**
     * A note changed: the list and, if [tagsChanged], the tags are read again. Each refresh
     * replaces the one still waiting for the Python thread, so a run of autosaves while typing
     * costs one list read, not one per save.
     */
    internal fun noteSaved(tagsChanged: Boolean = true) {
        wifi.noteSaved()
        generation++
        refreshNotes(debounce = true)
        if (!tagsChanged) return
        tagsJob?.cancel()
        tagsJob = viewModelScope.launch {
            runCatching { tags = Core.call("tags") }
        }
    }

    override fun onCleared() {
        flushAll()
        wifi.close()
        super.onCleared()
    }

    companion object {
        val SORTS = listOf("modified", "created", "title", "links", "meaning", "distance")
        private const val SAVED_TAB = "tab"
        private const val SAVED_STACK = "stack"
        private const val SAVED_NOTE = "selectedNote"
        private const val MAX_NAME_BYTES = 255
        private const val MAX_FOLDER_DEPTH = 32
        private const val MAX_FOLDER_FILES = 20_000 // the core's MAX_MARKDOWN_FILES
        private const val MAX_MARKDOWN_BYTES = 5L * 1024 * 1024 // the core's, for one file
        private const val MAX_PICTURE_BYTES = 25L * 1024 * 1024 // core/security.py's MAX_IMAGE_BYTES
        private val FOLDER_PICTURES = setOf("png", "jpg", "jpeg", "gif", "webp", "bmp")
        private val ANKI_PACKAGES = setOf("apkg", "colpkg")
    }
}

/** What to say when a note or a mind map that was left could not be saved: its changes are kept. */
internal fun notSaved(e: CoreException, title: String): String = tr(
    "Not saved: {reason}. Your changes to «{title}» are kept while ZettelApp stays open: open it again to save them.",
    "reason" to (e.message ?: "").trim().trimEnd('.'),
    "title" to title.ifBlank { tr("Untitled") },
)

/** [work] on a document another app holds: what goes wrong with it is said, not a crash. */
private inline fun <T> telling(message: String, work: () -> T): T = try {
    work()
} catch (e: java.io.IOException) {
    throw CoreException(message)
} catch (e: SecurityException) {
    throw CoreException(message)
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
    private var deriving: Job? = null
    private var dirty = false
    private var closed = false

    /** Closed with nothing left to save: the editor can go. */
    val done: Boolean get() = closed && !dirty

    /** The title other notes' [[links]] may still use while a rename is being typed. */
    private var titleBefore = ""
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
            if (closed) return@launchCore // left before it had loaded: nothing to watch
            watch()
            refreshDerived()
        }
    }

    @OptIn(ExperimentalFoundationApi::class) // the undo history
    private fun setFrom(fresh: NoteDoc) {
        if (fresh.title.trim() != title.text.toString().trim()) titleBefore = fresh.title
        doc = fresh
        title.edit { replace(0, length, fresh.title) }
        body.edit { replace(0, length, fresh.body) }
        title.undoState.clearHistory()
        body.undoState.clearHistory()
        manualTags.clear()
        manualTags.addAll(fresh.manualTags)
        url = fresh.url
    }

    /** What the editor holds that a save writes. */
    private fun fields() = listOf(title.text.toString(), body.text.toString(), manualTags.toList(), url)

    private fun watch() {
        val changes = snapshotFlow { fields() }.drop(1)
        watchers += vm.viewModelScope.launch { changes.collect { dirty = true } }
        watchers += vm.viewModelScope.launch { changes.debounce { vm.autosaveMs.toLong() }.collect { save() } }
    }

    /** Save now if anything changed. */
    fun flush() {
        if (dirty) save()
    }

    /** Wait for the last save to reach the core. */
    suspend fun settle() {
        saving?.join()
    }

    /**
     * The title is done (its field or the note was left): save, and write the new title into
     * other notes' [[old title]] links. The autosave, which may catch a title half typed,
     * never does this.
     */
    fun finishTitle() {
        flush()
        val before = titleBefore
        val now = title.text.toString()
        if (now.isBlank() || now.trim() == before.trim()) return // between two names, or unchanged
        titleBefore = now
        if (before.isBlank()) return // a note getting its first title
        val save = saving
        saving = vm.launchCore {
            save?.join()
            val done: Followed = Core.call("follow_rename", "note_id" to id, "old_title" to before)
            if (done.changed) vm.linksRewritten(id)
        }
    }

    /** The note is open again: a text whose save failed is back on screen, and saved again. */
    fun reopen() {
        if (!closed) return
        closed = false
        if (doc != null && watchers.isEmpty()) watch()
        if (dirty) save()
    }

    /** The note was closed: save what is pending and stop watching its text. */
    fun close() {
        closed = true
        finishTitle()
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
            val saved: NoteDoc = try {
                Core.first(
                    "save_note", "note_id" to id, "title" to t, "body" to b, "tags" to tags, "url" to u,
                    "follow_rename" to false, // finishTitle does it, once the title is done
                )
            } catch (e: CoreException) {
                dirty = true // still to be saved: tried again when the note or the app is left
                throw if (closed) CoreException(notSaved(e, t)) else e
            }
            if (saved.modified != current.modified || saved.tags != current.tags) {
                doc = saved
                vm.noteSaved(tagsChanged = saved.tags != current.tags)
                refreshDerived()
            }
        }
    }

    /** Read the note again, as the core has it now, dropping nothing unsaved (saved first). */
    fun reload() = vm.launchCore {
        saving?.join()
        if (dirty) save()
        saving?.join()
        if (dirty) return@launchCore // the save failed: what was typed stays, not the stored text
        val shown = fields()
        val fresh: NoteDoc = try {
            Core.call("read_note", "note_id" to id)
        } catch (e: CoreException) {
            missing = true
            return@launchCore
        }
        if (fields() != shown) return@launchCore // typed meanwhile: that stays, and is saved
        // Only a note that did change is put in anew, which forgets its undo history.
        if (listOf(fresh.title, fresh.body, fresh.manualTags, fresh.url) != shown) setFrom(fresh) else doc = fresh
        dirty = false
        refreshDerived()
    }

    /** Read the note's links and the like (and, when reading, its rendering) again; a read still
     * waiting for the Python thread is dropped for this one. */
    fun refreshDerived() {
        deriving?.cancel()
        deriving = vm.launchCore {
            details = Core.call("note_details", "note_id" to id)
            if (!editing) rendered = Core.call("render", "note_id" to id)
        }
    }

    fun showReading() {
        editing = false
        finishTitle()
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

    fun reverseLink(src: String, dst: String, type: String) = vm.launchCore {
        Core.call<Ok>("reverse_link", "src" to src, "dst" to dst, "link_type" to type)
        vm.noteSaved()
        refreshDerived()
    }

    /** Add a flashcard by hand, or edit one added by hand ([cardId]). */
    fun saveCard(front: String, back: String, kind: String, cardId: Int? = null) = vm.launchCore {
        Core.call<JsonElement>(
            "save_card", "note_id" to id, "front" to front, "back" to back, "card_id" to cardId, "kind" to kind,
        )
        vm.noteSaved()
        refreshDerived()
    }

    fun deleteCard(cardId: Int) = vm.launchCore {
        Core.call<Ok>("delete_card", "card_id" to cardId)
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
        withContext(Dispatchers.IO) {
            telling(tr("The picture could not be read.")) {
                context.contentResolver.openInputStream(uri)?.use { input ->
                    tmp.outputStream().use { input.copyTo(it) }
                } ?: throw CoreException(tr("The picture could not be read."))
            }
        }
        try {
            val added: ImageAdded = Core.call("add_image", "path" to tmp.absolutePath, "note_id" to id)
            insertAtCursor("\n" + added.markdown + "\n")
        } finally {
            tmp.delete()
        }
    }

    /** Put a drawing (PNG bytes, from the drawing pad) into the vault and at the cursor. */
    fun insertDrawing(png: ByteArray) = vm.launchCore {
        val tmp = File(vm.getApplication<Application>().cacheDir, "drawing.png")
        withContext(Dispatchers.IO) { tmp.writeBytes(png) }
        try {
            val added: ImageAdded = Core.call("add_image", "path" to tmp.absolutePath, "note_id" to id)
            insertAtCursor("\n![${tr("Drawing")}](asset:${added.name})\n")
        } finally {
            tmp.delete()
        }
    }

    /** Find and replace in the text, while editing. */
    val find = com.dutrairs.zettelapp.ui.notes.FindState()

    /** The alarm dialog is open (from the note's menu, or its alarm chip). */
    var settingAlarm by mutableStateOf(false)

    /** The text selected in the note, if any. */
    fun selectedText(): String = body.text.toString().substring(body.selection.min, body.selection.max)

    /** Write [url] as a web link over the selected text (or at the cursor), as the core spells it. */
    fun insertWebLink(url: String) = vm.launchCore {
        val link: com.dutrairs.zettelapp.ui.notes.WebLink = Core.call("web_link", "url" to url, "text" to selectedText())
        insertAtCursor(link.markdown)
    }

    /** A formula: inline at the cursor, or [block] on a line of its own. */
    fun insertFormula(markdown: String, block: Boolean) {
        if (!block) return insertAtCursor(markdown)
        body.edit {
            val start = selection.min
            val text = toString()
            val lead = if (start > 0 && text[start - 1] != '\n') "\n" else ""
            val tail = if (selection.max < text.length && text[selection.max] == '\n') "" else "\n"
            replace(start, selection.max, lead + markdown + tail)
            selection = androidx.compose.ui.text.TextRange(start + lead.length + markdown.length + tail.length)
        }
    }

    /** The pictures in the text, to choose the title image from (the text saved first). */
    suspend fun pictures(): List<com.dutrairs.zettelapp.ui.notes.NotePicture> =
        Core.call("note_pictures", "text" to body.text.toString())

    /** Remind the user of the note at [whenIso] (an ISO time with its offset), or "" for no alarm. */
    fun setAlarm(whenIso: String) = vm.launchCore {
        saving?.join()
        if (dirty) save()
        saving?.join()
        val saved: NoteDoc = Core.call("set_alarm", "note_id" to id, "when" to whenIso)
        doc = saved
        vm.noteSaved()
        vm.checkAlarms()
    }

    /** Show picture [name] at the top of the note ("" for none). */
    fun setTitleImage(name: String) = vm.launchCore {
        saving?.join()
        if (dirty) save()
        saving?.join()
        val saved: NoteDoc = Core.call("set_title_image", "note_id" to id, "name" to name)
        doc = saved
        vm.noteSaved()
        refreshDerived()
    }

    fun insertAtCursor(text: String) {
        body.edit {
            val start = selection.min
            val end = selection.max
            replace(start, end, text)
            selection = androidx.compose.ui.text.TextRange(start + text.length)
        }
    }
}
