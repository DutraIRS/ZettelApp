package com.dutrairs.zettelapp.ui.notes

import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.outlined.FontDownload
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import com.dutrairs.zettelapp.core.SourceCheck
import kotlinx.coroutines.launch
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.outlined.Alarm
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Link
import androidx.core.net.toUri
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.InputTransformation
import androidx.compose.foundation.text.input.OutputTransformation
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.FormatIndentDecrease
import androidx.compose.material.icons.automirrored.filled.FormatIndentIncrease
import androidx.compose.material.icons.automirrored.filled.Redo
import androidx.compose.material.icons.automirrored.filled.Undo
import androidx.compose.material.icons.automirrored.outlined.Label
import androidx.compose.material.icons.filled.FormatBold
import androidx.compose.material.icons.filled.FormatItalic
import androidx.compose.material.icons.filled.FormatListBulleted
import androidx.compose.material.icons.filled.FormatQuote
import androidx.compose.material.icons.filled.Title
import androidx.compose.material.icons.outlined.AddLink
import androidx.compose.material.icons.outlined.CheckBox
import androidx.compose.material.icons.outlined.Draw
import androidx.compose.material.icons.outlined.Functions
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.Public
import androidx.compose.material.icons.outlined.Quiz
import androidx.compose.material.icons.outlined.ShortText
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.foundation.layout.size
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.TagName
import com.dutrairs.zettelapp.core.TitleMatch
import com.dutrairs.zettelapp.core.LinkType
import com.dutrairs.zettelapp.core.TypeHelp
import com.dutrairs.zettelapp.ui.theme.parseColor
import com.dutrairs.zettelapp.ui.settings.LinkPreview
import com.dutrairs.zettelapp.ui.settings.LinkTypeEditor
import com.dutrairs.zettelapp.ui.settings.newLinkType
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.outlined.Polyline
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.NoteEditor
import com.dutrairs.zettelapp.ui.components.TagLabel
import kotlinx.coroutines.flow.collectLatest

private val OPEN_LINK = Regex("""\[\[([^\[\]\n|]{0,60})$""")

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NoteEditorPane(vm: AppViewModel, editor: NoteEditor, modifier: Modifier = Modifier) {
    var addingTag by remember { mutableStateOf(false) }
    var linking by remember { mutableStateOf(false) }
    var sourcing by remember { mutableStateOf(false) }
    var webLink by remember { mutableStateOf(false) }
    var formula by remember { mutableStateOf<String?>(null) } // the LaTeX it starts from
    var drawing by remember { mutableStateOf(false) }
    val completions = remember { mutableStateOf<List<TitleMatch>>(emptyList()) }
    var typeHelp by remember { mutableStateOf(TypeHelp()) }
    var creatingType by remember { mutableStateOf<TypeHelp?>(null) } // where its name goes
    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) editor.insertImage(uri)
    }

    // [[ typed before the cursor: offer the notes whose titles match what follows it.
    LaunchedEffect(editor) {
        snapshotFlow { editor.body.text.toString() to editor.body.selection }.collectLatest { (text, sel) ->
            val before = if (sel.collapsed) text.substring(0, sel.start.coerceIn(0, text.length)) else ""
            val match = OPEN_LINK.find(before)
            completions.value = if (match == null) emptyList() else runCatching {
                Core.call<List<TitleMatch>>("titles", "prefix" to match.groupValues[1], "limit" to 12, "exclude" to editor.id)
            }.getOrDefault(emptyList())
            // A \ and a type's name, or a link written with a type that doesn't exist.
            typeHelp = if (match != null || !sel.collapsed) TypeHelp() else typeHelpAt(text, sel.start)
        }
    }

    Column(modifier.fillMaxSize()) {
        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                .wrapContentWidth().widthIn(max = 760.dp).padding(horizontal = 20.dp), // a readable line on a tablet
        ) {
            Spacer(Modifier.height(8.dp))
            var titleFocused by remember(editor) { mutableStateOf(false) }
            PlainField(
                state = editor.title,
                placeholder = tr("Title"),
                style = MaterialTheme.typography.headlineSmall,
                singleLine = true,
                modifier = Modifier.fillMaxWidth().onFocusChanged {
                    if (titleFocused && !it.isFocused) editor.finishTitle()
                    titleFocused = it.isFocused
                },
            )
            Spacer(Modifier.height(8.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), itemVerticalAlignment = Alignment.CenterVertically) {
                editor.manualTags.forEach { tag -> TagLabel(tag, onRemove = { editor.manualTags.remove(tag) }) }
                val fromText = (editor.doc?.tags ?: emptyList()).filterNot { it in editor.manualTags }
                fromText.forEach { TagLabel(it) }
                AssistChip(
                    onClick = { addingTag = true },
                    label = { Text(tr("Add tag")) },
                    leadingIcon = { Icon(Icons.AutoMirrored.Outlined.Label, null, Modifier.size(AssistChipDefaults.IconSize)) },
                    modifier = Modifier.align(Alignment.CenterVertically),
                )
                SourceChip(editor.url, onClick = { sourcing = true }, modifier = Modifier.align(Alignment.CenterVertically))
                editor.doc?.alarm?.takeIf { it.isNotBlank() }?.let { alarm ->
                    AlarmChip(alarm, onClick = { editor.settingAlarm = true }, modifier = Modifier.align(Alignment.CenterVertically))
                }
            }
            Spacer(Modifier.height(12.dp))
            PlainField(
                state = editor.body,
                placeholder = tr("Write one idea. Link it with [[Another note]], tag it with #tag, quiz yourself with Q: and A:."),
                style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 26.sp).let { style ->
                    noteFontFamily(vm.noteFont)?.let { style.copy(fontFamily = it) } ?: style
                },
                singleLine = false,
                modifier = Modifier.fillMaxWidth().heightIn(min = 320.dp).indentKeys(editor.body).focusRequester(editor.find.bodyFocus),
                inputTransformation = ListContinuation,
                outputTransformation = rememberMarkdownColouring(editor.find, vm.linkTypeNames),
            )
            Spacer(Modifier.height(96.dp))
        }
        if (completions.value.isNotEmpty()) {
            LinkCompletions(completions.value) { match -> completeLink(editor.body, match.link) }
        }
        if (typeHelp.choices.isNotEmpty() || typeHelp.create.isNotEmpty()) {
            TypeCompletions(typeHelp, vm.linkTypes, onPick = { writeType(editor.body, typeHelp, it) }) { creatingType = typeHelp }
        }
        if (editor.find.open) FindBar(editor.find, editor.body)
        FormatBar(
            editor = editor,
            font = vm.noteFont,
            onFont = vm::chooseNoteFont,
            onLink = { linking = true },
            types = vm.linkTypes,
            onNewType = { tail -> creatingType = TypeHelp(createTail = tail) },
            onWebLink = { webLink = true },
            onFormula = { formula = editor.selectedText().trim('$', ' ') },
            onImage = { pickImage.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
            onDrawing = { drawing = true },
        )
    }

    if (addingTag) {
        AddTagDialog(vm, onDismiss = { addingTag = false }) { typed ->
            vm.launchCore {
                val tag = Core.call<TagName>("normalize_tag", "text" to typed).tag
                if (tag.isNotEmpty() && tag !in editor.manualTags) editor.manualTags.add(tag)
            }
        }
    }
    creatingType?.let { help ->
        LinkTypeEditor(newLinkType(help.createLabel), onDismiss = { creatingType = null }) { type ->
            vm.saveLinkType(type) { saved ->
                // A name already written that means the new type now stays as it is.
                val written = help.create.isNotEmpty() && help.createTail.isEmpty() &&
                    MarkdownSyntax.typeSlug(help.create) in listOf(saved.id, MarkdownSyntax.typeSlug(saved.inverseLabel))
                if (!written) writeType(editor.body, help, saved.id + help.createTail)
                editor.refreshDerived()
            }
        }
    }
    if (webLink) WebLinkDialog(onDismiss = { webLink = false }) { editor.insertWebLink(it) }
    if (drawing) {
        DrawingDialog(onDismiss = { drawing = false }) { png ->
            drawing = false
            editor.insertDrawing(png)
        }
    }
    formula?.let { latex ->
        FormulaDialog(latex, vm.info?.assets ?: "", vm.readingTextSize, onDismiss = { formula = null }) { markdown, block ->
            editor.insertFormula(markdown, block)
        }
    }
    if (sourcing) {
        SourceLinkDialog(editor.url, onDismiss = { sourcing = false }) { editor.url = it }
    }
    if (linking) {
        NotePickerDialog(
            title = tr("Link to a note"),
            exclude = editor.id,
            onDismiss = { linking = false },
        ) { match -> editor.insertAtCursor("[[${match.link}]]") }
    }
}

/** The note's source link: its site when it has one, else a chip to add one. */
@Composable
private fun SourceChip(url: String, onClick: () -> Unit, modifier: Modifier) {
    val site = remember(url) { url.toUri().let { it.host?.removePrefix("www.") ?: it.scheme } }
    AssistChip(
        onClick = onClick,
        label = { Text(if (url.isBlank()) tr("Source link") else site ?: url, maxLines = 1, overflow = TextOverflow.Ellipsis) },
        leadingIcon = { Icon(Icons.Outlined.Link, null, Modifier.size(AssistChipDefaults.IconSize)) },
        modifier = modifier.widthIn(max = 220.dp),
    )
}

/** When the note's alarm goes off; a tap changes or removes it. */
@Composable
private fun AlarmChip(alarm: String, onClick: () -> Unit, modifier: Modifier) {
    AssistChip(
        onClick = onClick,
        label = { Text(alarmLabel(alarm), maxLines = 1) },
        leadingIcon = { Icon(Icons.Outlined.Alarm, null, Modifier.size(AssistChipDefaults.IconSize)) },
        modifier = modifier,
    )
}

/** Edit the source link: the core checks it and says how it will be saved. */
@Composable
private fun SourceLinkDialog(current: String, onDismiss: () -> Unit, onSave: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var text by remember { mutableStateOf(current) }
    var error by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Source link")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = text,
                    onValueChange = { text = it; error = "" },
                    placeholder = { Text(tr("Source link (optional): https://… or a zotero:// item link")) },
                    isError = error.isNotEmpty(),
                    supportingText = if (error.isNotEmpty()) ({ Text(error) }) else null,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                    modifier = Modifier.fillMaxWidth(),
                )
                if (current.isNotBlank()) {
                    TextButton(onClick = {
                        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, current.toUri())) }
                    }) {
                        Icon(Icons.AutoMirrored.Outlined.OpenInNew, null, Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(tr("Open the source link"))
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = {
                if (text.isBlank()) {
                    onSave(""); onDismiss()
                } else {
                    scope.launch {
                        val checked = Core.call<SourceCheck>("check_source_url", "text" to text)
                        val url = checked.url
                        if (url == null) error = checked.error else { onSave(url); onDismiss() }
                    }
                }
            }) { Text(tr("Save")) }
        },
        dismissButton = {
            Row {
                if (current.isNotBlank()) TextButton(onClick = { onSave(""); onDismiss() }) { Text(tr("Remove")) }
                TextButton(onClick = onDismiss) { Text(tr("Cancel")) }
            }
        },
    )
}

@Composable
private fun PlainField(
    state: TextFieldState,
    placeholder: String,
    style: TextStyle,
    singleLine: Boolean,
    modifier: Modifier = Modifier.fillMaxWidth(),
    inputTransformation: InputTransformation? = null,
    outputTransformation: OutputTransformation? = null,
) {
    val color = MaterialTheme.colorScheme.onSurface
    BasicTextField(
        state = state,
        modifier = modifier,
        inputTransformation = inputTransformation,
        outputTransformation = outputTransformation,
        textStyle = style.copy(color = color),
        cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
        lineLimits = if (singleLine) TextFieldLineLimits.SingleLine else TextFieldLineLimits.Default,
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        decorator = { inner ->
            Box {
                if (state.text.isEmpty()) {
                    Text(placeholder, style = style, color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f))
                }
                inner()
            }
        },
    )
}

@Composable
private fun LinkCompletions(matches: List<TitleMatch>, onPick: (TitleMatch) -> Unit) {
    Surface(color = MaterialTheme.colorScheme.surfaceContainerHigh, modifier = Modifier.fillMaxWidth()) {
        LazyRow(
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(matches, key = { it.id }) { match ->
                SuggestionChip(onClick = { onPick(match) }, label = { Text(match.title, maxLines = 1) })
            }
        }
    }
}

/** What the core offers at [cursor] for link types; asked only where there may be something. */
private suspend fun typeHelpAt(text: String, cursor: Int): TypeHelp {
    val at = cursor.coerceIn(0, text.length)
    val lineStart = text.lastIndexOf('\n', at - 1) + 1
    val lineEnd = text.indexOf('\n', at).let { if (it < 0) text.length else it }
    val line = text.substring(lineStart, lineEnd)
    if ('\\' !in line && "::" !in line) return TypeHelp()
    return runCatching {
        Core.call<TypeHelp>("link_type_help", "before" to text.substring(0, at), "after" to text.substring(at, lineEnd))
    }.getOrDefault(TypeHelp())
}

/** Put [text] where [help] says, over what was typed there. */
private fun writeType(state: TextFieldState, help: TypeHelp, text: String) {
    state.edit {
        val start = (selection.min - help.back).coerceAtLeast(0)
        replace(start, (selection.max + help.ahead).coerceAtMost(length), text)
        selection = TextRange(start + text.length)
    }
}

@Composable
private fun TypePreview(type: LinkType?) {
    if (type == null) return
    LinkPreview(parseColor(type.color), type.lineStyle, if (type.directed) type.arrow else type.startArrow, type.startArrow)
}

/** The link types for the \ being typed, or what to do about a type that doesn't exist. */
@Composable
private fun TypeCompletions(help: TypeHelp, types: List<LinkType>, onPick: (String) -> Unit, onCreate: () -> Unit) {
    Surface(color = MaterialTheme.colorScheme.surfaceContainerHigh, modifier = Modifier.fillMaxWidth()) {
        LazyRow(
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(help.choices) { choice ->
                SuggestionChip(
                    onClick = { onPick(choice.insert) },
                    icon = { TypePreview(types.find { it.id == choice.type }) },
                    label = {
                        Text(if (help.createTail.isEmpty()) tr("Change to “{name}”", "name" to choice.label) else choice.label, maxLines = 1)
                    },
                )
            }
            if (help.create.isNotEmpty()) {
                item {
                    SuggestionChip(
                        onClick = onCreate,
                        icon = { Icon(Icons.Filled.Add, null, Modifier.size(18.dp)) },
                        label = { Text(tr("Create link type “{name}”…", "name" to help.createLabel), maxLines = 1) },
                    )
                }
            }
        }
    }
}

/** The text from the cursor to the end of its line. */
private fun restOfLine(state: TextFieldState): String =
    state.text.substring(state.selection.max.coerceIn(0, state.text.length)).substringBefore('\n')

/** The list a \ opens, from a button: phone keyboards hide the \ away. [onNewType] gets what
 *  goes after the new type's name (the start of a link, unless one is already there). */
@Composable
private fun LinkTypeButton(body: TextFieldState, types: List<LinkType>, onNewType: (String) -> Unit) {
    val scope = rememberCoroutineScope()
    var help by remember { mutableStateOf<TypeHelp?>(null) }
    Box {
        IconButton(onClick = { scope.launch { help = typeHelpAt("\\" + restOfLine(body), 1) } }) {
            Icon(Icons.Outlined.Polyline, tr("Link type"))
        }
        DropdownMenu(expanded = help != null, onDismissRequest = { help = null }) {
            help?.choices.orEmpty().forEach { choice ->
                DropdownMenuItem(
                    text = { Text(choice.label) },
                    leadingIcon = { TypePreview(types.find { it.id == choice.type }) },
                    onClick = { help = null; writeType(body, TypeHelp(), choice.insert) },
                )
            }
            DropdownMenuItem(
                text = { Text(tr("New link type")) },
                leadingIcon = { Icon(Icons.Filled.Add, null) },
                onClick = { val tail = help?.createTail ?: "::[["; help = null; onNewType(tail) },
            )
        }
    }
}

/** Replace the "[[part" before the cursor with "[[target]]" (see TitleMatch.link). */
private fun completeLink(state: TextFieldState, target: String) {
    state.edit {
        val cursor = selection.start
        val before = toString().substring(0, cursor)
        val match = OPEN_LINK.find(before) ?: return@edit
        val start = match.range.first
        val after = toString().substring(cursor)
        val closing = if (after.startsWith("]]")) "" else "]]"
        replace(start, cursor, "[[$target$closing")
        selection = TextRange(start + target.length + 4)
    }
}

/** Wrap the selection in [mark] (or put the cursor between two of them). */
private fun wrap(state: TextFieldState, mark: String) {
    state.edit {
        val start = selection.min
        val end = selection.max
        val chosen = toString().substring(start, end)
        replace(start, end, "$mark$chosen$mark")
        selection = if (chosen.isEmpty()) TextRange(start + mark.length) else TextRange(start, end + 2 * mark.length)
    }
}

/** Start the current line with [prefix], or take it off if it is already there. */
private fun linePrefix(state: TextFieldState, prefix: String) {
    state.edit {
        val text = toString()
        val lineStart = text.lastIndexOf('\n', (selection.min - 1).coerceAtLeast(0)).let {
            if (selection.min == 0) 0 else it + 1
        }
        val cursor = selection.start
        if (text.startsWith(prefix, lineStart)) {
            replace(lineStart, lineStart + prefix.length, "")
            selection = TextRange((cursor - prefix.length).coerceAtLeast(lineStart))
        } else {
            replace(lineStart, lineStart, prefix)
            selection = TextRange(cursor + prefix.length)
        }
    }
}

private fun insertBlock(state: TextFieldState, block: String, cursorOffset: Int) {
    state.edit {
        val start = selection.min
        val text = toString()
        val lead = if (start > 0 && text[start - 1] != '\n') "\n" else ""
        replace(start, selection.max, lead + block)
        selection = TextRange(start + lead.length + cursorOffset)
    }
}

@OptIn(ExperimentalFoundationApi::class) // the undo history
@Composable
private fun FormatBar(
    editor: NoteEditor,
    font: String,
    onFont: (String) -> Unit,
    onLink: () -> Unit,
    types: List<LinkType>,
    onNewType: (String) -> Unit,
    onWebLink: () -> Unit,
    onFormula: () -> Unit,
    onImage: () -> Unit,
    onDrawing: () -> Unit,
) {
    val body = editor.body
    Surface(color = MaterialTheme.colorScheme.surfaceContainer, tonalElevation = 2.dp) {
        Column(Modifier.navigationBarsPadding()) {
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
            Row(
                Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = { body.undoState.undo() }, enabled = body.undoState.canUndo) {
                    Icon(Icons.AutoMirrored.Filled.Undo, tr("Undo"))
                }
                IconButton(onClick = { body.undoState.redo() }, enabled = body.undoState.canRedo) {
                    Icon(Icons.AutoMirrored.Filled.Redo, tr("Redo"))
                }
                FontButton(font, onFont)
                IconButton(onClick = onLink) { Icon(Icons.Outlined.AddLink, tr("Link to a note")) }
                LinkTypeButton(body, types, onNewType)
                IconButton(onClick = onWebLink) { Icon(Icons.Outlined.Public, tr("Insert web link")) }
                IconButton(onClick = { wrap(body, "**") }) { Icon(Icons.Filled.FormatBold, tr("Bold")) }
                IconButton(onClick = { wrap(body, "*") }) { Icon(Icons.Filled.FormatItalic, tr("Italic")) }
                IconButton(onClick = { linePrefix(body, "## ") }) { Icon(Icons.Filled.Title, tr("Heading")) }
                IconButton(onClick = { linePrefix(body, "- ") }) { Icon(Icons.Filled.FormatListBulleted, tr("Bulleted list")) }
                IconButton(onClick = { linePrefix(body, "- [ ] ") }) { Icon(Icons.Outlined.CheckBox, tr("Checklist")) }
                IconButton(onClick = { body.indentLines() }) {
                    Icon(Icons.AutoMirrored.Filled.FormatIndentIncrease, tr("Increase indent"))
                }
                IconButton(onClick = { body.outdentLines() }) {
                    Icon(Icons.AutoMirrored.Filled.FormatIndentDecrease, tr("Decrease indent"))
                }
                IconButton(onClick = { linePrefix(body, "> ") }) { Icon(Icons.Filled.FormatQuote, tr("Quote")) }
                IconButton(onClick = { insertBlock(body, "Q: \nA: \n", 3) }) { Icon(Icons.Outlined.Quiz, tr("Flashcard")) }
                IconButton(onClick = { clozeSelection(body) }) {
                    Icon(Icons.Outlined.ShortText, tr("Cloze deletion"))
                }
                IconButton(onClick = onImage) { Icon(Icons.Outlined.Image, tr("Picture")) }
                IconButton(onClick = onDrawing) { Icon(Icons.Outlined.Draw, tr("Insert a drawing")) }
                IconButton(onClick = onFormula) { Icon(Icons.Outlined.Functions, tr("Insert formula")) }
            }
        }
    }
}

@Composable
private fun FontButton(font: String, onFont: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton(onClick = { open = true }) { Icon(Icons.Outlined.FontDownload, tr("Editor text font")) }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            NOTE_FONTS.forEach { key ->
                DropdownMenuItem(
                    text = { Text(noteFontName(key), fontFamily = noteFontFamily(key)) },
                    trailingIcon = { if (key == font) Icon(Icons.Filled.Check, null) },
                    onClick = {
                        open = false
                        onFont(key)
                    },
                )
            }
        }
    }
}

/** Turn the selection into a cloze deletion, {{c1::text}} (or an empty one at the cursor). */
private fun clozeSelection(state: TextFieldState) {
    state.edit {
        val start = selection.min
        val end = selection.max
        val chosen = toString().substring(start, end)
        val numbers = Regex("""\{\{c(\d+)::""").findAll(toString()).map { it.groupValues[1].toInt() }.toList()
        val n = (numbers.maxOrNull() ?: 0) + 1
        val open = "{{c$n::"
        replace(start, end, "$open$chosen}}")
        selection = if (chosen.isEmpty()) TextRange(start + open.length) else TextRange(start + open.length + chosen.length + 2)
    }
}

@Composable
fun AddTagDialog(vm: AppViewModel, onDismiss: () -> Unit, onAdd: (String) -> Unit) {
    var text by remember { mutableStateOf("") }
    val typed = text.trim().trimStart('#').replace(' ', '-')
    val known = vm.tags.map { it.tag }.filter { typed.isEmpty() || it.contains(typed, ignoreCase = true) }.take(12)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Add tag")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedTextField(
                    value = text,
                    onValueChange = { text = it },
                    label = { Text(tr("Tag")) },
                    prefix = { Text("#") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                if (known.isNotEmpty()) {
                    @OptIn(ExperimentalLayoutApi::class)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        known.forEach { tag ->
                            SuggestionChip(onClick = { onAdd(tag); onDismiss() }, label = { Text("#$tag") })
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onAdd(typed); onDismiss() }, enabled = typed.isNotEmpty()) { Text(tr("Add")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}
