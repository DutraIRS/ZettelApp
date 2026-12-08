package com.dutrairs.zettelapp.ui.components

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import kotlin.math.absoluteValue

/** A tag's colour: the desktop's group palette, picked by the tag's root (math/algebra → math). */
@Composable
fun tagColor(tag: String): Color {
    val palette = LocalZettelColors.current.groups
    val root = tag.substringBefore('/')
    var h = 0
    for (ch in root) h = 31 * h + ch.code
    return palette[h.absoluteValue % palette.size]
}

/** A small tag label, tinted with the tag's colour; with [onRemove], a × to take it off. */
@Composable
fun TagLabel(tag: String, modifier: Modifier = Modifier, onRemove: (() -> Unit)? = null) {
    val color = tagColor(tag)
    val content: @Composable () -> Unit = {
        Row(
            Modifier.padding(start = 8.dp, end = if (onRemove != null) 4.dp else 8.dp, top = 3.dp, bottom = 3.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("#$tag", style = MaterialTheme.typography.labelMedium)
            if (onRemove != null) {
                Icon(Icons.Filled.Close, tr("Remove tag"), Modifier.padding(start = 2.dp).size(14.dp))
            }
        }
    }
    val tint = color.copy(alpha = 0.14f)
    val shape = RoundedCornerShape(8.dp)
    // Only a removable tag is a button (with a button's 48 dp touch target); a label stays small.
    if (onRemove != null) {
        Surface(onClick = onRemove, color = tint, contentColor = MaterialTheme.colorScheme.onSurface, shape = shape, modifier = modifier, content = content)
    } else {
        Surface(color = tint, contentColor = MaterialTheme.colorScheme.onSurface, shape = shape, modifier = modifier, content = content)
    }
}
