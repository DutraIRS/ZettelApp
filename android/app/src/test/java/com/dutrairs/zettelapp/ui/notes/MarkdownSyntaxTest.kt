package com.dutrairs.zettelapp.ui.notes

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MarkdownSyntaxTest {
    private fun spans(line: String) = MarkdownSyntax.emphasisSpans(line).map { Triple(it.start, it.end, it.bold) }

    private fun kinds(text: String) = MarkdownSyntax.marks(text).map { it.kind to text.substring(it.start, it.end) }

    @Test
    fun emphasisPairsAsTheDesktopDoes() {
        // Each expectation is what core.textutil.emphasis_spans returns for the line.
        assertEquals(emptyList<Triple<Int, Int, Boolean>>(), spans("plain text"))
        assertEquals(listOf(Triple(3, 8, true), Triple(0, 11, false)), spans("*a **b** c*"))
        assertEquals(listOf(Triple(1, 9, true), Triple(0, 10, false)), spans("***both***"))
        assertEquals(emptyList<Triple<Int, Int, Boolean>>(), spans("snake_case_names and 2 * 3"))
        assertEquals(
            listOf(Triple(0, 8, true), Triple(13, 21, false), Triple(26, 33, false)),
            spans("**bold** and *italic* and _under_"),
        )
        assertEquals(listOf(Triple(14, 18, false)), spans("`*code*` then *it*"))
        assertEquals(listOf(Triple(26, 31, false)), spans("[[*not*]] and \$a*b*c\$ but *yes*"))
        assertEquals(listOf(Triple(27, 30, false)), spans("a [link](http://x.com/*y*) *z*"))
        assertEquals(listOf(Triple(0, 6, false)), spans("*a**b*"))
        assertEquals(listOf(Triple(8, 13, false)), spans("""\*not\* *yes*"""))
        assertEquals(emptyList<Triple<Int, Int, Boolean>>(), spans("**unclosed"))
        assertEquals(listOf(Triple(5, 10, false), Triple(13, 20, false)), spans("café *été* — *naïve*"))
        assertEquals(listOf(Triple(0, 8, true)), spans("__bold__ and a_b_c"))
        assertEquals(
            listOf(Triple(0, 3, false), Triple(4, 9, true), Triple(11, 16, true), Triple(10, 17, false)),
            spans("*a* **b** ***c***"),
        )
    }

    @Test
    fun offsetsCountUtf16UnitsAroundEmoji() {
        // Python finds (7, 10) in code points; the emoji takes two UTF-16 units here.
        assertEquals(listOf(Triple(8, 11, false)), spans("emoji 😀*x*😀"))
    }

    @Test
    fun linkTypesNoOneHasAreMarked() {
        val text = "supports::[[A]] equivalent-to::[[B]] `foo::[[C]]` [[D]]\n```\nfoo::[[E]]\n```\nApóia:: [[F]]"
        fun unknown(names: Set<String>?) =
            MarkdownSyntax.marks(text, names).filter { it.kind == MarkKind.UNKNOWN_TYPE }.map { text.substring(it.start, it.end) }
        assertEquals(listOf("equivalent-to", "Apóia"), unknown(setOf("supports")))
        assertEquals(emptyList<String>(), unknown(setOf("supports", "equivalent_to", "apoia")))
        assertEquals(emptyList<String>(), unknown(null)) // not known yet
        // The names as core.textutil.slugify_type makes them.
        assertEquals("grosse", MarkdownSyntax.typeSlug("Größe"))
        assertEquals("equivalent_to", MarkdownSyntax.typeSlug("Equivalent-To"))
        assertEquals("acao_e_reacao", MarkdownSyntax.typeSlug("Ação e reação"))
    }

    @Test
    fun codeSpansPairRunsOfTheSameLength() {
        assertEquals(listOf(2..4, 8..14), MarkdownSyntax.codeSpans("a `b` c ``d`e`` f `g"))
    }

    @Test
    fun eachLineGetsTheDesktopRules() {
        val found = kinds("# Title\n- [ ] task #todo\n> quoted\nQ: What? [[Other note]]\n{{c1::Paris}} and \$x^2\$")
        assertEquals(
            listOf(
                MarkKind.HEADING1 to "# Title",
                MarkKind.LIST_MARK to "- [ ] ",
                MarkKind.TAG to "#todo",
                MarkKind.QUOTE to "> quoted",
                MarkKind.NOTE_LINK to "[[Other note]]",
                MarkKind.CARD_MARK to "Q:",
                MarkKind.MATH to "\$x^2\$",
                MarkKind.CLOZE to "{{c1::Paris}}",
            ),
            found,
        )
    }

    @Test
    fun tagsNeedALetterAndNoWordBefore() {
        assertEquals(listOf(MarkKind.TAG to "#ideia-boa"), kinds("Uma #ideia-boa, not a#b or #1 or &#38;"))
        assertEquals(listOf(MarkKind.TAG to "#日本"), kinds("#日本"))
        assertEquals(listOf(MarkKind.HEADING2 to "## Two"), kinds("## Two"))
    }

    @Test
    fun aFencedBlockIsOnlyCode() {
        val text = "```\n# not a heading *x*\n```\n*after*"
        assertEquals(
            listOf(
                MarkKind.CODE to "```",
                MarkKind.CODE to "# not a heading *x*",
                MarkKind.CODE to "```",
                MarkKind.ITALIC to "*after*",
            ),
            kinds(text),
        )
    }

    @Test
    fun enterContinuesAndEndsLists() {
        assertEquals(ListEnter.Next("- "), MarkdownSyntax.listEnter("- milk", ""))
        assertEquals(ListEnter.Next("  * "), MarkdownSyntax.listEnter("  * nested", ""))
        assertEquals(ListEnter.Next("10. "), MarkdownSyntax.listEnter("9. nine", ""))
        assertEquals(ListEnter.Next("3) "), MarkdownSyntax.listEnter("2) two", ""))
        assertEquals(ListEnter.Next("- [ ] "), MarkdownSyntax.listEnter("- [x] done", ""))
        assertEquals(ListEnter.Next("- "), MarkdownSyntax.listEnter("- spl", "it")) // Enter inside the item
        assertEquals(ListEnter.End, MarkdownSyntax.listEnter("- ", ""))
        assertEquals(ListEnter.End, MarkdownSyntax.listEnter("1. ", ""))
        assertEquals(ListEnter.End, MarkdownSyntax.listEnter("- [ ] ", ""))
        assertNull(MarkdownSyntax.listEnter("Just a line", ""))
        assertNull(MarkdownSyntax.listEnter("-not a list", ""))
    }

    private fun applied(text: String, result: EditResult): String {
        var out = text
        for (e in result.edits.sortedByDescending { it.start }) out = out.substring(0, e.start) + e.text + out.substring(e.end)
        return out
    }

    @Test
    fun indentTakesEveryLineTheSelectionTouches() {
        val text = "- a\n- b\n- c"
        val caret = MarkdownSyntax.indent(text, 5, 5) // in "- b"
        assertEquals("- a\n    - b\n- c", applied(text, caret))
        assertEquals(9 to 9, caret.selectionStart to caret.selectionEnd)
        val lines = MarkdownSyntax.indent(text, 1, 6) // from "- a" into "- b"
        assertEquals("    - a\n    - b\n- c", applied(text, lines))
        assertEquals(5 to 14, lines.selectionStart to lines.selectionEnd)
        // Whole lines chosen up to the next line's start leave that line alone.
        val whole = MarkdownSyntax.indent(text, 0, 4)
        assertEquals("    - a\n- b\n- c", applied(text, whole))
        assertEquals(0 to 8, whole.selectionStart to whole.selectionEnd)
    }

    @Test
    fun outdentTakesOneLevelOff() {
        val text = "      - a\n\t- b\n  - c\n- d"
        val result = MarkdownSyntax.outdent(text, 3, text.length)
        assertEquals("  - a\n- b\n- c\n- d", applied(text, result))
        assertEquals(0 to text.length - 4 - 1 - 2, result.selectionStart to result.selectionEnd)
        val caret = MarkdownSyntax.outdent("  - x", 5, 5)
        assertEquals("- x", applied("  - x", caret))
        assertEquals(3 to 3, caret.selectionStart to caret.selectionEnd)
    }
}
