package com.dutrairs.zettelapp.ui.review

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.fromHtml
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.notes.ReadingView

// What styled text can't show: it runs a table's cells together and leaves pictures, formulas
// and code blocks out.
private val PAGE_ONLY = Regex("<(?:table|img|math|pre)\\b")

fun needsPage(html: String): Boolean = PAGE_ONLY.containsMatchIn(html)

/**
 * A side of a flashcard, or another short text, as the core rendered it to HTML: styled text,
 * or a small reading view when it holds a table, a picture, a formula or code.
 */
@Composable
fun CardText(vm: AppViewModel, html: String, style: TextStyle = LocalTextStyle.current) {
    if (!needsPage(html)) {
        Text(styled(html), style = style)
        return
    }
    ReadingView(
        header = null,
        html = html,
        assetsDir = vm.info?.assets ?: "",
        textSize = if (style.fontSize.isSp) style.fontSize.value.toInt() else 16,
        bottomPadding = 0.dp,
        onLink = {},
        modifier = Modifier.fillMaxWidth(),
        font = vm.noteFont,
        embedded = true,
    )
}

private fun styled(html: String): AnnotatedString {
    // fromHtml ends a paragraph with a line break, which would leave an empty line on the card.
    val parsed = AnnotatedString.fromHtml(html.trim())
    return parsed.subSequence(0, parsed.text.trimEnd().length)
}
