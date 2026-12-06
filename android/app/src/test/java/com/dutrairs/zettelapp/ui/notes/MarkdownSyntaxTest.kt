package com.dutrairs.zettelapp.ui.notes

import org.junit.Assert.assertEquals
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
}
