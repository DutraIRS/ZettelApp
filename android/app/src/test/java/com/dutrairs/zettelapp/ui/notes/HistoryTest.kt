package com.dutrairs.zettelapp.ui.notes

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextDecoration
import org.junit.Assert.assertEquals
import org.junit.Test

class HistoryTest {
    @Test
    fun wordDiffsAreMarkedInTheTextItself() {
        val runs = listOf(listOf("=", "The "), listOf("-", "quick"), listOf("+", "slow"), listOf("=", " fox"))
        val text = diffText(runs, Color.Red, Color.Green)
        assertEquals("The [-quick-]{+slow+} fox", text.text)
        val styles = text.spanStyles.map { text.text.substring(it.start, it.end) to it.item.textDecoration }
        assertEquals(listOf("[-quick-]" to TextDecoration.LineThrough, "{+slow+}" to TextDecoration.Underline), styles)
    }

    @Test
    fun spacesAtARunsEndsStayOutsideItsMarks() {
        val text = diffText(listOf(listOf("=", "One"), listOf("+", "\n\nTwo\n")), Color.Red, Color.Green)
        assertEquals("One\n\n{+Two+}\n", text.text)
        assertEquals("", diffText(listOf(listOf("+")), Color.Red, Color.Green).text) // a broken run is skipped
    }
}
