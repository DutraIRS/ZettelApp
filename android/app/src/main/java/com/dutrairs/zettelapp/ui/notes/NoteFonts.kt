package com.dutrairs.zettelapp.ui.notes

import androidx.compose.ui.text.font.FontFamily
import com.dutrairs.zettelapp.core.tr

/**
 * The fonts the note text can be shown in: the system's own families. A key is kept in the
 * settings and is the family's CSS name in the reading view; "" is the theme's font.
 */
val NOTE_FONTS = listOf("", "serif", "monospace", "cursive")

fun noteFontName(key: String): String = when (key) {
    "serif" -> tr("Serif")
    "monospace" -> tr("Monospace")
    "cursive" -> tr("Cursive")
    else -> tr("Theme default")
}

fun noteFontFamily(name: String): FontFamily? = when (name) {
    "serif" -> FontFamily.Serif
    "monospace" -> FontFamily.Monospace
    "cursive" -> FontFamily.Cursive
    else -> null
}
