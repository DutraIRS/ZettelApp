package com.dutrairs.zettelapp.ui.notes

import java.text.Normalizer
import java.util.Locale

/**
 * The Markdown the note editor colours, found the way the desktop's highlighter finds it
 * (zettelapp/ui/markdown_editor.py), so a note looks the same on both, and the desktop's list
 * continuation and indent keys. Plain Kotlin on strings: the unit tests run it on the JVM.
 *
 * Python's `\w` matches any Unicode letter or digit, Java's only ASCII ones, so the patterns
 * spell word characters out as `[\p{L}\p{N}_]`.
 */
enum class MarkKind { HEADING1, HEADING2, HEADING3, LIST_MARK, MATH, QUOTE, CODE, LINK, NOTE_LINK, CLOZE, CARD_MARK, TAG, BOLD, ITALIC, UNKNOWN_TYPE }

/** One stretch of the text to colour: [start] to [end] (exclusive), in UTF-16 offsets. */
data class Mark(val kind: MarkKind, val start: Int, val end: Int)

/** A bold or italic stretch of one line, its markers included. */
data class Emphasis(val start: Int, val end: Int, val bold: Boolean)

/** Replace the text from [start] to [end] with [text]. */
data class TextEdit(val start: Int, val end: Int, val text: String)

/** Edits to make (each against the text as it was) and where the selection goes after them. */
data class EditResult(val edits: List<TextEdit>, val selectionStart: Int, val selectionEnd: Int)

/** What Enter does in a list: the next item's marker, or the end of the list. */
sealed interface ListEnter {
    /** Start the new line with [marker] ("- ", "4. ", "- [ ] ", indented like the item). */
    data class Next(val marker: String) : ListEnter

    /** The item was empty: its marker goes, which ends the list. */
    data object End : ListEnter
}

object MarkdownSyntax {
    // The desktop's patterns (core/textutil.py and ui/markdown_editor.py).
    private val MATH = Regex("""\$\$[^$]+?\$\$|(?<![\\$\p{L}\p{N}_])\$[^\s$](?:[^$\n]*?[^\s$\\])?\$(?!\d)""")
    private val NOTE_LINK = Regex(
        """(?:[A-Za-z][\p{L}\p{N}_-]{0,30}::[ \t]*)?\[\[[^\[\]|#\n]{1,200}(?:#[^\[\]|\n]*)?(?:\|[^\[\]\n]{0,200})?\]\]""",
    )
    private val LINK_ADDRESS = Regex("""\]\([^)\n]*\)|<[A-Za-z][\p{L}\p{N}_+.-]{1,31}:[^\s<>]*>""")
    private val BACKTICKS = Regex("`+")
    private val LINK_TYPE = Regex(
        """([A-Za-z][\p{L}\p{N}_-]{0,30})::[ \t]*\[\[[^\[\]|#\n]{1,200}(?:#[^\[\]|\n]*)?(?:\|[^\[\]\n]{0,200})?\]\]""",
    )
    private val ACCENTS = Regex("""\p{Mn}+""")
    private val NOT_IN_A_NAME = Regex("[^a-z0-9_]+")

    private val RULES: List<Pair<Regex, MarkKind>> = listOf(
        Regex("""^#\s.*$""") to MarkKind.HEADING1,
        Regex("""^##\s.*$""") to MarkKind.HEADING2,
        Regex("""^#{3,6}\s.*$""") to MarkKind.HEADING3,
        Regex("""^\s*(?:[-*+]|\d+[.)])\s(?:\[[ xX]\]\s)?""") to MarkKind.LIST_MARK,
        MATH to MarkKind.MATH,
        Regex("""^>.*$""") to MarkKind.QUOTE,
        Regex("""`[^`\n]+`""") to MarkKind.CODE,
        Regex("""!?\[[^\]\n]*\]\([^)\n]*\)""") to MarkKind.LINK,
        Regex("""(?:[A-Za-z][\p{L}\p{N}_-]{0,30}::[ \t]*)?\[\[[^\]\n]+\]\]""") to MarkKind.NOTE_LINK,
        Regex("""\{\{c\d+::.*?\}\}""") to MarkKind.CLOZE,
        Regex("""^\s*(?:Q|A|Question|Answer)\s*:""", RegexOption.IGNORE_CASE) to MarkKind.CARD_MARK,
        Regex("""(?<![\p{L}\p{N}_#&/])#\p{L}[\p{L}\p{N}_/-]*""") to MarkKind.TAG,
    )

    /**
     * Everything to colour in [text], line by line as the desktop does: a fenced code block's
     * lines are only code; other lines get the rules above, then bold and italics on top. The
     * link types that [typeNames] doesn't have are marked too (none are while it is null).
     */
    fun marks(text: CharSequence, typeNames: Set<String>? = null): List<Mark> {
        val out = ArrayList<Mark>()
        var inCode = false
        var lineStart = 0
        val s = text.toString()
        while (lineStart <= s.length) {
            val newline = s.indexOf('\n', lineStart)
            val lineEnd = if (newline < 0) s.length else newline
            val line = s.substring(lineStart, lineEnd)
            if (line.trimStart().startsWith("```")) {
                if (line.isNotEmpty()) out += Mark(MarkKind.CODE, lineStart, lineEnd)
                inCode = !inCode
            } else if (inCode) {
                if (line.isNotEmpty()) out += Mark(MarkKind.CODE, lineStart, lineEnd)
            } else if (line.isNotEmpty()) {
                lineMarks(line, lineStart, out)
                if (typeNames != null && "::" in line) unknownTypes(line, lineStart, typeNames, out)
            }
            if (newline < 0) break
            lineStart = newline + 1
        }
        return out
    }

    /**
     * A type's name as the core compares it (core.textutil.slugify_type). Python folds case where
     * Kotlin lowers it: only ß differs in what is left here, "ss" there.
     */
    fun typeSlug(name: String): String =
        Normalizer.normalize(name, Normalizer.Form.NFKD).replace(ACCENTS, "").lowercase(Locale.ROOT)
            .replace("ß", "ss").replace('-', '_').replace(NOT_IN_A_NAME, "_").trim('_')

    private fun unknownTypes(line: String, offset: Int, known: Set<String>, out: MutableList<Mark>) {
        val code = codeSpans(line)
        for (m in LINK_TYPE.findAll(line)) {
            val name = m.groups[1] ?: continue
            if (typeSlug(name.value) in known || code.any { name.range.first in it }) continue
            out += Mark(MarkKind.UNKNOWN_TYPE, offset + name.range.first, offset + name.range.last + 1)
        }
    }

    private fun lineMarks(line: String, offset: Int, out: MutableList<Mark>) {
        for ((pattern, kind) in RULES) {
            for (m in pattern.findAll(line)) {
                if (m.range.isEmpty()) continue
                out += Mark(kind, offset + m.range.first, offset + m.range.last + 1)
            }
        }
        for (e in emphasisSpans(line)) {
            out += Mark(if (e.bold) MarkKind.BOLD else MarkKind.ITALIC, offset + e.start, offset + e.end)
        }
    }

    // --- bold and italics: core.textutil.emphasis_spans in Kotlin -------------------------

    /** Where the `code` in one line is, backticks included (a run up to the next of its length). */
    fun codeSpans(line: String): List<IntRange> {
        val runs = BACKTICKS.findAll(line).map { it.range }.toList()
        val spans = ArrayList<IntRange>()
        var i = 0
        while (i < runs.size) {
            val run = runs[i]
            i++
            for (j in i until runs.size) {
                if (runs[j].last - runs[j].first == run.last - run.first) {
                    spans += run.first..runs[j].last
                    i = j + 1
                    break
                }
            }
        }
        return spans
    }

    private class Markers(val char: Char, var pos: Int, var count: Int, val size: Int, val canOpen: Boolean, val canClose: Boolean)

    private fun punctuation(codePoint: Int): Boolean = when (Character.getType(codePoint).toByte()) {
        Character.CONNECTOR_PUNCTUATION, Character.DASH_PUNCTUATION, Character.START_PUNCTUATION,
        Character.END_PUNCTUATION, Character.INITIAL_QUOTE_PUNCTUATION, Character.FINAL_QUOTE_PUNCTUATION,
        Character.OTHER_PUNCTUATION, Character.MATH_SYMBOL, Character.CURRENCY_SYMBOL,
        Character.MODIFIER_SYMBOL, Character.OTHER_SYMBOL -> true
        else -> false
    }

    private fun pairs(opener: Markers, closer: Markers): Boolean {
        if (opener.char != closer.char) return false
        // CommonMark's rule of three: in *a**b* the ** neither opens nor closes.
        if ((opener.canClose || closer.canOpen) && (opener.size + closer.size) % 3 == 0) {
            return opener.size % 3 == 0 && closer.size % 3 == 0
        }
        return true
    }

    /**
     * Each *italic* or **bold** stretch of one line, paired the way CommonMark (and so the
     * reading view) pairs them: *a **b** c* nests, ***both*** is both, snake_case_names and
     * 2 * 3 stay plain. Code, formulas, [[links]] and link addresses are left alone.
     */
    fun emphasisSpans(line: String): List<Emphasis> {
        if ('*' !in line && '_' !in line) return emptyList()
        val blocked = BooleanArray(line.length)
        val covered = codeSpans(line).toMutableList()
        for (pattern in listOf(MATH, NOTE_LINK, LINK_ADDRESS)) covered += pattern.findAll(line).map { it.range }
        for (range in covered) for (k in range) blocked[k] = true
        val runs = ArrayList<Markers>()
        var i = 0
        val n = line.length
        while (i < n) {
            val ch = line[i]
            when {
                blocked[i] -> i++
                ch == '\\' -> i += 2 // \* is a plain asterisk
                ch == '*' || ch == '_' -> {
                    var j = i
                    while (j < n && line[j] == ch && !blocked[j]) j++
                    val before = if (i > 0) Character.codePointBefore(line, i) else ' '.code
                    val after = if (j < n) Character.codePointAt(line, j) else ' '.code
                    val spaceBefore = Character.isWhitespace(before)
                    val spaceAfter = Character.isWhitespace(after)
                    val left = !spaceAfter && (!punctuation(after) || spaceBefore || punctuation(before))
                    val right = !spaceBefore && (!punctuation(before) || spaceAfter || punctuation(after))
                    val canOpen: Boolean
                    val canClose: Boolean
                    if (ch == '*') {
                        canOpen = left
                        canClose = right
                    } else { // _ inside a word is just an underscore
                        canOpen = left && (!right || punctuation(before))
                        canClose = right && (!left || punctuation(after))
                    }
                    if (canOpen || canClose) runs += Markers(ch, i, j - i, j - i, canOpen, canClose)
                    i = j
                }
                else -> i++
            }
        }
        val spans = ArrayList<Emphasis>()
        val openers = ArrayList<Markers>()
        for (run in runs) {
            while (run.canClose && run.count > 0) {
                var k = openers.size - 1
                while (k >= 0 && !pairs(openers[k], run)) k--
                if (k < 0) break
                val opener = openers[k]
                val used = if (opener.count >= 2 && run.count >= 2) 2 else 1
                opener.count -= used
                spans += Emphasis(opener.pos + opener.count, run.pos + used, used == 2)
                run.pos += used
                run.count -= used
                while (openers.size > k + 1) openers.removeAt(openers.size - 1) // markers between stay text
                if (opener.count == 0) openers.removeAt(k)
            }
            if (run.canOpen && run.count > 0) openers += run
        }
        return spans
    }

    // --- lists and indentation -----------------------------------------------------------

    private val LIST_ITEM = Regex("""^(\s*)([-*+]|\d+[.)])\s+(\[[ xX]\]\s+)?(.*)$""")

    /**
     * Enter pressed in a line: [before] is the line up to the new line break, [after] the rest
     * of it. In a list item the next line gets the item's marker (the next number, an empty
     * box); in an empty item the marker goes instead, which ends the list. Null outside lists.
     */
    fun listEnter(before: String, after: String): ListEnter? {
        val m = LIST_ITEM.matchEntire(before + after) ?: return null
        val (indent, marker, box, rest) = m.destructured
        if (rest.isBlank()) return ListEnter.End
        val next = if (marker[0].isDigit()) {
            marker.dropLast(1).toLongOrNull()?.let { "${it + 1}${marker.last()}" } ?: marker
        } else {
            marker
        }
        return ListEnter.Next("$indent$next " + if (box.isNotEmpty()) "[ ] " else "")
    }

    /** The start of every line the selection touches (a selection ending at a line's start leaves that line out). */
    private fun lineStarts(text: String, start: Int, end: Int): List<Int> {
        val first = text.lastIndexOf('\n', (start - 1).coerceAtLeast(0)).let { if (start == 0) 0 else it + 1 }
        val last = if (end > start && end > 0 && text[end - 1] == '\n') end - 1 else end
        val starts = arrayListOf(first)
        var at = text.indexOf('\n', first)
        while (at in 0 until last) {
            starts += at + 1
            at = text.indexOf('\n', at + 1)
        }
        return starts
    }

    /** Indent every line the selection touches by one level (four spaces), as Tab does on the desktop. */
    fun indent(text: String, start: Int, end: Int, unit: String = "    "): EditResult {
        val starts = lineStarts(text, start, end)
        val edits = starts.map { TextEdit(it, it, unit) }
        fun moved(pos: Int, keepAtLineStart: Boolean): Int {
            val before = starts.count { it < pos || (it == pos && !keepAtLineStart) }
            return pos + before * unit.length
        }
        return if (start == end) {
            val pos = moved(start, keepAtLineStart = false)
            EditResult(edits, pos, pos)
        } else {
            EditResult(edits, moved(start, keepAtLineStart = true), moved(end, keepAtLineStart = true))
        }
    }

    private val ONE_LEVEL = Regex("""^(?:\t| {1,4})""")

    /** Take one level (a tab or up to four spaces) off every line the selection touches (Shift+Tab). */
    fun outdent(text: String, start: Int, end: Int): EditResult {
        val edits = ArrayList<TextEdit>()
        for (lineStart in lineStarts(text, start, end)) {
            val m = ONE_LEVEL.find(text.substring(lineStart, minOf(text.length, lineStart + 4))) ?: continue
            edits += TextEdit(lineStart, lineStart + m.value.length, "")
        }
        fun moved(pos: Int): Int = pos - edits.sumOf { e -> (minOf(pos, e.end) - e.start).coerceAtLeast(0) }
        return EditResult(edits, moved(start), moved(end))
    }
}
