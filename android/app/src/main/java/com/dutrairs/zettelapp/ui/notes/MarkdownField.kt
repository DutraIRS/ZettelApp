package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.text.input.OutputTransformation
import androidx.compose.foundation.text.input.TextFieldBuffer
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.em

/** Heading sizes, as the reading view sets them (h1, h2, h3), so a note keeps its look. */
private val HEADING_SCALE = mapOf(MarkKind.HEADING1 to 1.45f, MarkKind.HEADING2 to 1.25f, MarkKind.HEADING3 to 1.1f)

/**
 * Colours the Markdown of the note being edited as it is typed: headings, list marks, links,
 * code, quotes, tags, flashcards, formulas, bold and italics. Only how the text looks changes;
 * the text and the cursor are untouched.
 */
private class MarkdownColouring(private val styles: Map<MarkKind, SpanStyle>) : OutputTransformation {
    private var lastText: String? = null
    private var lastMarks: List<Mark> = emptyList()

    override fun TextFieldBuffer.transformOutput() {
        // Only spans: a paragraph style would make each heading a paragraph of its own, and the
        // text's own line break after it an empty line. The headings fit the 26 sp lines.
        val text = toString()
        if (text != lastText) {
            lastMarks = MarkdownSyntax.marks(text)
            lastText = text
        }
        for (mark in lastMarks) {
            styles[mark.kind]?.let { addStyle(it, mark.start, mark.end) }
        }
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
    )
}

/** The note text's colouring, in the theme's colours. */
@Composable
fun rememberMarkdownColouring(): OutputTransformation {
    val colors = MaterialTheme.colorScheme
    return remember(colors) { MarkdownColouring(markStyles(colors)) }
}
