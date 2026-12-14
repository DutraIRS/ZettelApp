package com.dutrairs.zettelapp.ui.settings

import androidx.compose.material3.HorizontalDivider
import com.dutrairs.zettelapp.core.VaultEntry
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.selection.selectable
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.FileOpen
import androidx.compose.material.icons.outlined.Style
import androidx.compose.material.icons.outlined.Sync
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.core.trn
import androidx.compose.material.icons.outlined.VerticalAlignBottom
import androidx.compose.material.icons.outlined.Wifi
import androidx.compose.material.icons.outlined.SyncDisabled
import androidx.compose.material.icons.outlined.DriveFolderUpload
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Contrast
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.SyncAlt
import androidx.compose.material.icons.outlined.Timer
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.FolderOpen
import androidx.compose.material.icons.outlined.FormatAlignJustify
import androidx.compose.material.icons.outlined.FormatLineSpacing
import androidx.compose.material.icons.outlined.FormatSize
import androidx.compose.material.icons.outlined.Language
import androidx.compose.material.icons.outlined.MenuBook
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material.icons.outlined.RestartAlt
import androidx.compose.material.icons.outlined.ThumbsUpDown
import androidx.compose.material.icons.outlined.WrapText
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.ui.graphics.Color
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.SliderTitle
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.asBoolOr
import com.dutrairs.zettelapp.core.asStringOr
import com.dutrairs.zettelapp.core.AnkiDroid
import com.dutrairs.zettelapp.core.ExportRequest
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trMenu
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Keys
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import com.dutrairs.zettelapp.ui.theme.ThemeMode
import kotlinx.serialization.json.JsonElement
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(vm: AppViewModel, onBack: () -> Unit) {
    var lineBreaks by remember { mutableStateOf(true) }
    var justify by remember { mutableStateOf(false) }
    var suggest by remember { mutableStateOf(true) }
    var language by remember { mutableStateOf("system") }
    var choosing by remember { mutableStateOf<String?>(null) }
    var deck by remember { mutableStateOf("ZettelApp") }
    var mirror by remember { mutableStateOf("") }
    var duplicates by remember { mutableStateOf(false) }
    var lineSpacing by remember { mutableStateOf(160) }
    var paragraphSpacing by remember { mutableStateOf(80) }
    LaunchedEffect(Unit) {
        runCatching {
            val prefs: Map<String, JsonElement> = Core.call(
                "get_settings", "keys" to listOf(Keys.LINE_BREAKS, Keys.ALIGN, Keys.SUGGEST, Keys.LANGUAGE, Keys.ANKI_DECK, Keys.LINK_MIRROR, Keys.LINKS_ALLOW_DUPLICATE,
                    Keys.LINE_SPACING, Keys.PARAGRAPH_SPACING,
                ),
            )
            lineSpacing = prefs[Keys.LINE_SPACING].asStringOr("160").toIntOrNull() ?: 160
            paragraphSpacing = prefs[Keys.PARAGRAPH_SPACING].asStringOr("80").toIntOrNull() ?: 80
            mirror = prefs[Keys.LINK_MIRROR].asStringOr("")
            duplicates = prefs[Keys.LINKS_ALLOW_DUPLICATE].asBoolOr(false)
            deck = prefs[Keys.ANKI_DECK].asStringOr("ZettelApp")
            lineBreaks = prefs[Keys.LINE_BREAKS].asBoolOr(true)
            justify = prefs[Keys.ALIGN].asStringOr("start") == "justify"
            suggest = prefs[Keys.SUGGEST].asBoolOr(true)
            language = prefs[Keys.LANGUAGE].asStringOr("system")
        }
    }
    val themeNames = mapOf(
        ThemeMode.SYSTEM to tr("Follow the system"),
        ThemeMode.LIGHT to tr("Light"),
        ThemeMode.DARK to tr("Dark"),
        ThemeMode.BLACK to tr("Black (OLED)"),
        ThemeMode.CONTRAST to tr("High contrast"),
    )
    val languageNames = linkedMapOf("system" to tr("Follow the system")) + Tr.languages
    // The system's pickers: Python never sees a content:// address, the view model copies.
    val importer = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) vm.importFile(uri, twoPane = false)
    }
    val folderImporter = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) vm.importFolder(uri)
    }
    // The format and scope chosen in the Export dialog, waiting for the file to be created.
    var exporting by remember { mutableStateOf<ExportRequest?>(null) }
    val exporter = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val request = exporting
        exporting = null
        if (uri != null && request != null) vm.exportVault(request, uri)
    }
    val context = androidx.compose.ui.platform.LocalContext.current
    val syncPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) vm.chooseSyncFolder(uri)
    }
    val ankiPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) vm.sendToAnkiDroid() else vm.say(tr("ZettelApp needs AnkiDroid's permission to send it flashcards."))
    }
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = { Text(tr("Settings")) },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Back")) } },
            )
        },
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(bottom = 32.dp)) {
            SectionLabel(tr("Appearance"))
            Choice(Icons.Outlined.Contrast, tr("Theme"), themeNames[vm.themeMode] ?: "") { choosing = "theme" }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                Toggle(Icons.Outlined.Palette, tr("Wallpaper colours"), tr("Colour the app from your wallpaper, like the rest of Android."), vm.wallpaperColors) {
                    vm.wallpaperColors = it
                    vm.putSetting(Keys.WALLPAPER, it)
                }
            }
            ThemeColourRows(vm)
            Choice(Icons.Outlined.Language, tr("Language"), languageNames[language] ?: language) { choosing = "language" }
            Toggle(Icons.Outlined.AutoAwesome, tr("Ask your notes"), tr("Show a button for it on the notes list."), vm.askButton) {
                vm.askButton = it
                vm.putSetting(Keys.ASK_BUTTON, it)
            }

            SectionLabel(tr("Reading"))
            ListItem(
                headlineContent = { SliderTitle(tr("Text size"), "${vm.readingTextSize}") },
                supportingContent = {
                    Slider(
                        value = vm.readingTextSize.toFloat(),
                        onValueChange = { vm.readingTextSize = it.toInt() },
                        onValueChangeFinished = { vm.putSetting(Keys.TEXT_SIZE, vm.readingTextSize.toString()) },
                        valueRange = 13f..26f,
                        steps = 12,
                        // Thirteen dots on the track only add noise: the number says where it is.
                        colors = SliderDefaults.colors(activeTickColor = Color.Transparent, inactiveTickColor = Color.Transparent),
                    )
                },
                leadingContent = { Icon(Icons.Outlined.FormatSize, null) },
            )
            Choice(Icons.Outlined.MenuBook, tr("Open notes"), if (vm.openInEditing) tr("Ready to edit") else tr("In the reading view")) {
                choosing = "open"
            }
            Choice(Icons.Outlined.Timer, tr("Save after typing stops for"), "${vm.autosaveMs} ms") { choosing = "autosave" }
            Toggle(Icons.Outlined.WrapText, tr("A line break starts a new line"), tr("Otherwise lines join into paragraphs, as in standard Markdown."), lineBreaks) {
                lineBreaks = it
                vm.putSetting(Keys.LINE_BREAKS, it)
            }
            Toggle(Icons.Outlined.FormatAlignJustify, tr("Justify text"), "", justify) {
                justify = it
                vm.putSetting(Keys.ALIGN, if (it) "justify" else "start")
            }
            PercentSlider(Icons.Outlined.FormatLineSpacing, tr("Line spacing"), "", lineSpacing, 100..250, { lineSpacing = it }) {
                vm.putSetting(Keys.LINE_SPACING, lineSpacing)
            }
            PercentSlider(
                Icons.Outlined.VerticalAlignBottom,
                tr("Space between paragraphs"),
                tr("The space under each paragraph, as a share of the text size"),
                paragraphSpacing,
                0..250,
                { paragraphSpacing = it },
            ) { vm.putSetting(Keys.PARAGRAPH_SPACING, paragraphSpacing) }

            SectionLabel(tr("Links"))
            Toggle(Icons.Outlined.AutoAwesome, tr("Suggest links"), tr("Notes that may belong together, learnt from the links you make and dismiss."), suggest) {
                suggest = it
                vm.putSetting(Keys.SUGGEST, it)
            }
            if (suggest) {
                Action(Icons.Outlined.Tune, tr("Link suggestions"), tr("Features used by the Naive Bayes classifier")) { choosing = "suggestions" }
            }
            Choice(Icons.Outlined.SyncAlt, tr("When a note links another in its text:"), mirrorNames()[mirror] ?: "") { choosing = "mirror" }
            Toggle(
                Icons.Outlined.ContentCopy,
                tr("Allow the same link more than once"),
                tr("Adding a link that is already there does nothing by default: same notes, same type, same direction. Tick this to let the repeated link be created."),
                duplicates,
            ) {
                duplicates = it
                vm.putSetting(Keys.LINKS_ALLOW_DUPLICATE, it)
            }

            SectionLabel(tr("Search"))
            Action(Icons.Outlined.Search, tr("Ranking"), tr("Only the proportions between the weights matter. A weight of 0 turns that kind of match off.")) {
                choosing = "ranking"
            }
            Toggle(
                Icons.Outlined.ThumbsUpDown,
                tr("Improve ranking from my explicit feedback"),
                tr("When this is on, touch and hold search results to mark them as relevant or not, and the kinds of match you prefer count for more. Only those marks are used and they stay on this device: no searches are logged and browsing is never tracked."),
                vm.adaptiveSearch,
            ) {
                vm.adaptiveSearch = it
                vm.launchCore {
                    Core.call<Ok>("put_setting", "key" to Keys.SEARCH_ADAPTIVE, "value" to it)
                    vm.refreshNotes()
                }
            }
            if (vm.adaptiveSearch) {
                Action(Icons.Outlined.RestartAlt, tr("Reset learned preferences"), "") {
                    vm.launchCore {
                        Core.call<Ok>("put_setting", "key" to Keys.SEARCH_ADAPTIVE_STATE, "value" to "")
                        vm.refreshNotes()
                        vm.say(tr("Learned preferences reset."))
                    }
                }
            }

            SectionLabel(tr("Vault"))
            ListItem(
                headlineContent = { Text(vm.info?.vaultName ?: "") },
                supportingContent = { Text(vm.info?.vault ?: "") },
                leadingContent = { Icon(Icons.Outlined.FolderOpen, null) },
                trailingContent = { TextButton(onClick = { choosing = "vaults" }) { Text(tr("Change")) } },
                modifier = Modifier.clickable { choosing = "vaults" },
            )

            SectionLabel(tr("Sync"))
            val synced = vm.syncFolder
            if (synced == null) {
                Action(
                    Icons.Outlined.Sync,
                    tr("Sync through a folder"),
                    tr("Pick a folder your devices keep synchronised (Syncthing, Nextcloud, Drive…). On the computer, choose the same folder in Tools ▸ Sync with a Synced Folder."),
                ) { syncPicker.launch(null) }
            } else {
                ListItem(
                    headlineContent = { Text(vm.syncFolderName.ifBlank { tr("Synced folder") }) },
                    supportingContent = { Text(vm.syncStatus.ifBlank { tr("Rounds run when the app starts, when you leave it and from Sync now.") }) },
                    leadingContent = { Icon(Icons.Outlined.Sync, null) },
                    trailingContent = {
                        if (vm.syncing) {
                            CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp)
                        } else {
                            TextButton(onClick = { vm.syncNow(manual = true) }) { Text(tr("Sync now")) }
                        }
                    },
                )
                Action(Icons.Outlined.DriveFolderUpload, tr("Change folder…"), "") { syncPicker.launch(null) }
                Action(Icons.Outlined.SyncDisabled, tr("Stop syncing"), tr("The notes stay on this phone, and the folder keeps what was sent.")) {
                    vm.stopSyncing()
                }
            }
            val wifi = vm.wifi
            Action(
                Icons.Outlined.Wifi,
                tr("Sync over Wi-Fi"),
                when {
                    !wifi.enabled -> tr("Pair with the computer once; then they sync on the same network, no folder needed.")
                    wifi.peers.isEmpty() -> tr("On · no paired devices yet")
                    else -> trn("On · {n} paired device", "On · {n} paired devices", wifi.peers.size)
                },
            ) { vm.push(Route.WifiSync) }

            SectionLabel(tr("Import and export"))
            Action(Icons.Outlined.FileOpen, tr("Import notes"), tr("ZettelApp archives, Markdown files and zips of them, Evernote exports, Anki decks")) {
                importer.launch(IMPORT_TYPES)
            }
            Action(
                Icons.Outlined.FolderOpen,
                trMenu("Import Markdown &Folder…"),
                tr("Import a folder of Markdown files, such as an Obsidian vault or a Notion export"),
            ) { folderImporter.launch(null) }
            Action(Icons.Outlined.Description, tr("Export…"), exportSummary()) { choosing = "export" }
            Choice(Icons.Outlined.Style, tr("Anki deck name"), deck) { choosing = "deck" }
            Action(Icons.Outlined.Style, tr("Send flashcards to AnkiDroid"), tr("Adds the new cards to AnkiDroid on this phone and updates the ones sent before.")) {
                when {
                    !AnkiDroid.installed(context) -> vm.say(tr("AnkiDroid is not installed on this phone."))
                    AnkiDroid.permitted(context) -> vm.sendToAnkiDroid()
                    else -> ankiPermission.launch(AnkiDroid.PERMISSION)
                }
            }

            BackupSection(vm)
        }
    }
    when (choosing) {
        "suggestions" -> SuggestionTuningDialog(vm) { choosing = null }
        "ranking" -> SearchRankingDialog(vm) { choosing = null }
        "vaults" -> VaultsDialog(vm) { choosing = null }
        "export" -> ExportDialog(vm, { choosing = null }) { request, name ->
            exporting = request
            exporter.launch(name)
        }
        "theme" -> OptionsDialog(tr("Theme"), themeNames, vm.themeMode, { choosing = null }) {
            vm.themeMode = it
            vm.putSetting(Keys.THEME, it)
        }
        "language" -> OptionsDialog(tr("Language"), languageNames, language, { choosing = null }) {
            language = it
            vm.changeLanguage(it)
        }
        "mirror" -> OptionsDialog(tr("Write links in both notes"), mirrorNames(), mirror, { choosing = null }) {
            mirror = it
            vm.putSetting(Keys.LINK_MIRROR, it)
        }
        "autosave" -> OptionsDialog(
            tr("Save after typing stops for"),
            AUTOSAVE_CHOICES.associate { "$it" to "$it ms" },
            "${vm.autosaveMs}",
            { choosing = null },
        ) {
            vm.autosaveMs = it.toInt()
            vm.putSetting(Keys.AUTOSAVE, it.toInt())
        }
        "deck" -> DeckDialog(deck, { choosing = null }) {
            deck = it
            vm.putSetting(Keys.ANKI_DECK, it)
        }
        "open" -> OptionsDialog(
            tr("Open notes"),
            mapOf("reading" to tr("In the reading view"), "editing" to tr("Ready to edit")),
            if (vm.openInEditing) "editing" else "reading",
            { choosing = null },
        ) {
            vm.openInEditing = it == "editing"
            vm.putSetting(Keys.OPEN_IN, it)
        }
    }
}

/** The autosave delays offered, in milliseconds, within the desktop's 300 to 10 000. */
private val AUTOSAVE_CHOICES = listOf(300, 500, 800, 1000, 2000, 5000, 10000)

/** A setting in percent, moved in steps of 5 and kept once let go. */
@Composable
private fun PercentSlider(
    icon: ImageVector,
    title: String,
    detail: String,
    value: Int,
    range: IntRange,
    onChange: (Int) -> Unit,
    onDone: () -> Unit,
) {
    ListItem(
        headlineContent = { SliderTitle(title, "$value %") },
        supportingContent = {
            Column {
                if (detail.isNotEmpty()) Text(detail)
                Slider(
                    value = value.toFloat(),
                    onValueChange = { onChange((it / 5).roundToInt() * 5) },
                    onValueChangeFinished = onDone,
                    valueRange = range.first.toFloat()..range.last.toFloat(),
                    steps = (range.last - range.first) / 5 - 1,
                    colors = SliderDefaults.colors(activeTickColor = Color.Transparent, inactiveTickColor = Color.Transparent),
                )
            }
        },
        leadingContent = { Icon(icon, null) },
    )
}

@Composable
fun Choice(icon: ImageVector, title: String, value: String, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = { Text(value) },
        leadingContent = { Icon(icon, null) },
        modifier = Modifier.clickable(onClick = onClick),
    )
}

@Composable
fun Action(icon: ImageVector, title: String, detail: String, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = if (detail.isNotEmpty()) ({ Text(detail) }) else null,
        leadingContent = { Icon(icon, null) },
        modifier = Modifier.clickable(onClick = onClick),
    )
}

/** What Import notes offers: archives and zips, JSON, Markdown and Evernote exports. */
private val IMPORT_TYPES = arrayOf(
    "application/zip", "application/x-zip-compressed", "application/json", "text/markdown", "text/x-markdown",
    "text/plain", "application/xml", "text/xml", "application/enex+xml", "application/octet-stream",
    "application/apkg", "application/x-apkg", "application/vnd.anki",
)

@Composable
fun Toggle(icon: ImageVector, title: String, detail: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = if (detail.isNotEmpty()) ({ Text(detail) }) else null,
        leadingContent = { Icon(icon, null) },
        trailingContent = { Switch(checked = checked, onCheckedChange = onChange) },
        modifier = Modifier.clickable { onChange(!checked) },
    )
}

@Composable
fun OptionsDialog(title: String, options: Map<String, String>, current: String, onDismiss: () -> Unit, onPick: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            LazyColumn(Modifier.heightIn(max = 420.dp)) {
                items(options.entries.toList(), key = { it.key }) { (key, label) ->
                    Row(
                        Modifier.fillMaxWidth().clickable { onPick(key); onDismiss() }.padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = key == current, onClick = { onPick(key); onDismiss() })
                        Text(label, style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** The Anki deck the flashcards go to, by export and to AnkiDroid ("::" makes a subdeck). */
@Composable
private fun DeckDialog(current: String, onDismiss: () -> Unit, onSave: (String) -> Unit) {
    var name by remember { mutableStateOf(current) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Anki deck name")) },
        text = {
            OutlinedTextField(value = name, onValueChange = { name = it.take(120) }, singleLine = true, label = { Text(tr("Deck")) })
        },
        confirmButton = {
            TextButton(onClick = { onSave(name.trim()); onDismiss() }, enabled = name.isNotBlank()) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

/** Whether a [[link]] written in a note is also written, seen from its side, in the linked note. */
private fun mirrorNames(): Map<String, String> = linkedMapOf(
    "" to tr("Don't change the linked note"),
    "bottom" to tr("Write it at the end of the linked note"),
    "top" to tr("Write it at the start of the linked note"),
)

/** Settings ▸ Vault: the vaults on this phone, the open one ticked; a new one by name. */
@Composable
private fun VaultsDialog(vm: AppViewModel, onDismiss: () -> Unit) {
    var vaults by remember { mutableStateOf<List<VaultEntry>?>(null) }
    var name by remember { mutableStateOf("") }
    LaunchedEffect(Unit) { runCatching { vaults = vm.vaults() } }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Open vault")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                vaults?.forEach { vault ->
                    ListItem(
                        headlineContent = { Text(vault.name) },
                        leadingContent = { RadioButton(selected = vault.current, onClick = null) },
                        modifier = Modifier.selectable(selected = vault.current, role = Role.RadioButton) {
                            onDismiss()
                            if (!vault.current) vm.switchVault(path = vault.path)
                        },
                    )
                }
                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                Text(trMenu("New &Vault…").removeSuffix("…"), style = MaterialTheme.typography.titleSmall)
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it },
                    label = { Text(tr("Name")) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                )
            }
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); vm.switchVault(newName = name.trim()) }, enabled = name.isNotBlank()) {
                Text(tr("Create"))
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}
