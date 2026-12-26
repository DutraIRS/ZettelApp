package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.text.input.InputTransformation
import androidx.compose.foundation.text.input.OutputTransformation
import androidx.compose.foundation.text.input.TextFieldBuffer
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isAltPressed
import androidx.compose.ui.input.key.isCtrlPressed
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.em
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors

/** Heading sizes, as the reading view sets them (h1, h2, h3), so a note keeps its look. */
private val HEADING_SCALE = mapOf(MarkKind.HEADING1 to 1.45f, MarkKind.HEADING2 to 1.25f, MarkKind.HEADING3 to 1.1f)

/**
 * Colours the Markdown of the note being edited as it is typed: headings, list marks, links,
 * code, quotes, tags, flashcards, formulas, bold and italics. Only how the text looks changes;
 * the text and the cursor are untouched.
 */
private class MarkdownColouring(
    private val styles: Map<MarkKind, SpanStyle>,
    private val find: FindState?,
    private val found: SpanStyle,
    private val typeNames: Set<String>?,
) : OutputTransformation {
    private var lastText: String? = null
    private var lastMarks: List<Mark> = emptyList()

    override fun TextFieldBuffer.transformOutput() {
        // Only spans: a paragraph style would make each heading a paragraph of its own, and the
        // text's own line break after it an empty line. The headings fit the 26 sp lines.
        val text = toString()
        if (text != lastText) {
            lastMarks = MarkdownSyntax.marks(text, typeNames)
            lastText = text
        }
        for (mark in lastMarks) {
            styles[mark.kind]?.let { addStyle(it, mark.start, mark.end) }
        }
        // What Find in note matches, over the colours (it reads the find state: typing a
        // search colours the text again).
        find?.matches(text)?.forEach { addStyle(found, it.first, it.last + 1) }
    }
}

private fun markStyles(c: ColorScheme): Map<MarkKind, SpanStyle> {
    val accent = SpanStyle(color = c.primary, fontWeight = FontWeight.SemiBold)
    return mapOf(
        MarkKind.HEADING1 to SpanStyle(fontWeight = FontWeight.SemiBold, fontSize = HEADING_SCALE.getValue(MarkKind.HEADING1).em),
        MarkKind.HEADING2 to SpanStyle(fontWeight = FontWeight.SemiBold, fontSize = HEADING_SCALE.getValue(MarkKind.HEADING2).em),
        MarkKind.HEADING3 to SpanStyle(fontWeight = FontWeight.SemiBold, fontSize = HEADING_SCALE.getValue(MarkKind.HEADING3).em),
        MarkKind.LIST_MARK to accent,
        MarkKind.CARD_MARK to accent,
        MarkKind.MATH to SpanStyle(color = c.primary),
        MarkKind.QUOTE to SpanStyle(color = c.onSurfaceVariant, fontStyle = FontStyle.Italic),
        MarkKind.CODE to SpanStyle(color = c.onSurfaceVariant, background = c.surfaceContainerHighest, fontFamily = FontFamily.Monospace),
        MarkKind.LINK to SpanStyle(color = c.primary),
        MarkKind.NOTE_LINK to SpanStyle(color = c.primary, textDecoration = TextDecoration.Underline),
        MarkKind.CLOZE to SpanStyle(fontWeight = FontWeight.SemiBold, background = c.primaryContainer.copy(alpha = 0.7f)),
        MarkKind.TAG to SpanStyle(color = c.onSurfaceVariant, fontWeight = FontWeight.SemiBold),
        MarkKind.BOLD to SpanStyle(fontWeight = FontWeight.Bold),
        MarkKind.ITALIC to SpanStyle(fontStyle = FontStyle.Italic),
        // Not underlined, so it doesn't read as part of the link even where links are red too.
        MarkKind.UNKNOWN_TYPE to SpanStyle(color = c.error, textDecoration = TextDecoration.None),
    )
}

/** The note text's colouring, in the theme's colours. */
@Composable
fun rememberMarkdownColouring(find: FindState? = null, typeNames: Set<String>? = null): OutputTransformation {
    val colors = MaterialTheme.colorScheme
    val highlight = LocalZettelColors.current.highlight
    return remember(colors, highlight, find, typeNames) {
        MarkdownColouring(markStyles(colors), find, SpanStyle(background = highlight.copy(alpha = 0.35f)), typeNames)
    }
}

/**
 * Enter in a list item starts the next item (the next number, an empty box); in an empty item
 * it takes the marker away instead, which ends the list. The desktop editor does the same.
 */
object ListContinuation : InputTransformation {
    @OptIn(ExperimentalFoundationApi::class) // the list of changes
    override fun TextFieldBuffer.transformInput() {
        if (changes.changeCount != 1 || !selection.collapsed) return
        val cursor = selection.start
        val typed = changes.getRange(0)
        if (typed.end != cursor || typed.length == 0 || charAt(cursor - 1) != '\n') return
        val text = toString()
        if (text.substring(typed.start, cursor - 1).contains('\n')) return // a paste, not Enter
        val newline = cursor - 1
        val lineStart = text.lastIndexOf('\n', newline - 1) + 1
        val lineEnd = text.indexOf('\n', cursor).let { if (it < 0) text.length else it }
        when (val enter = MarkdownSyntax.listEnter(text.substring(lineStart, newline), text.substring(cursor, lineEnd))) {
            null -> {}
            ListEnter.End -> {
                replace(lineStart, newline, "")
                selection = TextRange(lineStart + 1)
            }
            is ListEnter.Next -> {
                replace(cursor, cursor, enter.marker)
                selection = TextRange(cursor + enter.marker.length)
            }
        }
    }
}

/** Make the edits of [result] (all against the current text) as one undoable change. */
fun TextFieldState.apply(result: EditResult) {
    if (result.edits.isEmpty()) return
    edit {
        for (e in result.edits.sortedByDescending { it.start }) replace(e.start, e.end, e.text)
        selection = TextRange(result.selectionStart, result.selectionEnd)
    }
}

/** Indent the lines the selection (or the cursor) is on by one level. */
fun TextFieldState.indentLines() = apply(MarkdownSyntax.indent(text.toString(), selection.min, selection.max))

/** Take one level of indentation off the lines the selection (or the cursor) is on. */
fun TextFieldState.outdentLines() = apply(MarkdownSyntax.outdent(text.toString(), selection.min, selection.max))

/**
 * A hardware keyboard's Tab and Shift+Tab, as on the desktop: Tab indents the selected lines
 * (with nothing selected it types a tab), Shift+Tab takes a level off the lines.
 */
fun Modifier.indentKeys(state: TextFieldState): Modifier = onPreviewKeyEvent { event ->
    if (event.key != Key.Tab || event.isCtrlPressed || event.isAltPressed) return@onPreviewKeyEvent false
    if (event.type == KeyEventType.KeyDown) {
        when {
            event.isShiftPressed -> state.outdentLines()
            state.selection.collapsed -> state.edit {
                val at = selection.min
                replace(at, at, "\t")
                selection = TextRange(at + 1)
            }
            else -> state.indentLines()
        }
    }
    true // the key up too: Tab must not move the focus away from the text
}
