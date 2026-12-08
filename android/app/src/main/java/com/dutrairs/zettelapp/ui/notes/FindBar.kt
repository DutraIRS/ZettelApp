package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.FindReplace
import androidx.compose.material.icons.outlined.KeyboardArrowDown
import androidx.compose.material.icons.outlined.KeyboardArrowUp
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconToggleButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn

/**
 * Find and replace in the note being edited, as the desktop's find bar: every match is
 * highlighted, the arrows select one after another, and Replace changes the selected one.
 */
class FindState {
    var open by mutableStateOf(false)
    var query by mutableStateOf("")
    var replacement by mutableStateOf("")
    var matchCase by mutableStateOf(false)
    var replacing by mutableStateOf(false)

    /** The match selected last (an index into [matches]), or -1. */
    var current by mutableIntStateOf(-1)

    /** What the last Replace all did, shown until the search changes. */
    var replaced by mutableStateOf<Int?>(null)

    /** The note's text field, focused to show the selected match. */
    val bodyFocus = FocusRequester()

    fun matches(text: String): List<IntRange> {
        if (!open || query.isEmpty()) return emptyList()
        val found = mutableListOf<IntRange>()
        var at = text.indexOf(query, 0, ignoreCase = !matchCase)
        while (at >= 0) {
            found += at until at + query.length
            at = text.indexOf(query, at + query.length, ignoreCase = !matchCase)
        }
        return found
    }

    /** Select the next (or, [backward], the previous) match after the cursor, round the end. */
    fun go(body: TextFieldState, backward: Boolean = false) {
        val found = matches(body.text.toString())
        replaced = null
        if (found.isEmpty()) {
            current = -1
            return
        }
        val sel = body.selection
        current = if (backward) {
            found.indexOfLast { it.first < sel.min }.takeIf { it >= 0 } ?: found.lastIndex
        } else {
            found.indexOfFirst { it.first > sel.min || (it.first == sel.min && sel.collapsed) }.takeIf { it >= 0 } ?: 0
        }
        val m = found[current]
        body.edit { selection = TextRange(m.first, m.last + 1) }
        runCatching { bodyFocus.requestFocus() } // scrolls the selection into view
    }

    /** Replace the selected match, then select the next one. */
    fun replaceOne(body: TextFieldState) {
        val found = matches(body.text.toString())
        val sel = body.selection
        val chosen = found.firstOrNull { it.first == sel.min && it.last + 1 == sel.max }
        if (chosen == null) {
            go(body)
            return
        }
        body.edit {
            replace(chosen.first, chosen.last + 1, replacement)
            selection = TextRange(chosen.first + replacement.length)
        }
        go(body)
    }

    /** Replace every match, as one change that Undo takes back. */
    fun replaceAll(body: TextFieldState) {
        val found = matches(body.text.toString())
        if (found.isNotEmpty()) {
            body.edit {
                for (m in found.asReversed()) replace(m.first, m.last + 1, replacement)
                selection = TextRange(0)
            }
        }
        current = -1
        replaced = found.size
    }
}

@Composable
fun FindBar(find: FindState, body: TextFieldState) {
    val field = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { field.requestFocus() } } // ready to type in when opened
    val found = find.matches(body.text.toString())
    val sel = body.selection
    val selected = found.indexOfFirst { it.first == sel.min && it.last + 1 == sel.max }
    val status = when {
        find.replaced != null -> trn("{n} replaced", "{n} replaced", find.replaced ?: 0)
        find.query.isEmpty() -> ""
        found.isEmpty() -> tr("No results")
        selected >= 0 -> tr("{i} of {n}", "i" to selected + 1, "n" to found.size)
        else -> "${found.size}" // none selected yet: how many there are
    }
    Column(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(
                value = find.query,
                onValueChange = { find.query = it; find.replaced = null; find.current = -1 },
                placeholder = { Text(tr("Find in note")) },
                singleLine = true,
                supportingText = null,
                trailingIcon = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (status.isNotEmpty()) Text(status, style = MaterialTheme.typography.labelSmall)
                        // Aa: lit when the case must match, as the desktop's toggle.
                        IconToggleButton(
                            checked = find.matchCase,
                            onCheckedChange = { find.matchCase = it; find.current = -1 },
                            modifier = Modifier.semantics { contentDescription = tr("Match case") },
                        ) {
                            Text(
                                "Aa",
                                style = MaterialTheme.typography.labelLarge,
                                color = if (find.matchCase) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                                fontWeight = if (find.matchCase) FontWeight.Bold else FontWeight.Normal,
                            )
                        }
                    }
                },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { find.go(body) }),
                modifier = Modifier.weight(1f).focusRequester(field),
            )
            IconButton(onClick = { find.go(body, backward = true) }, enabled = found.isNotEmpty()) {
                Icon(Icons.Outlined.KeyboardArrowUp, tr("Previous match"))
            }
            IconButton(onClick = { find.go(body) }, enabled = found.isNotEmpty()) {
                Icon(Icons.Outlined.KeyboardArrowDown, tr("Next match"))
            }
            IconToggleButton(checked = find.replacing, onCheckedChange = { find.replacing = it }) {
                Icon(Icons.Outlined.FindReplace, tr("Replace"))
            }
            IconButton(onClick = { find.open = false; find.replacing = false }) { Icon(Icons.Outlined.Close, tr("Close")) }
        }
        if (find.replacing) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = find.replacement,
                    onValueChange = { find.replacement = it },
                    placeholder = { Text(tr("Replace with")) },
                    singleLine = true,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = { find.replaceOne(body) }, enabled = found.isNotEmpty()) { Text(tr("Replace")) }
                TextButton(onClick = { find.replaceAll(body) }, enabled = found.isNotEmpty()) { Text(tr("Replace all")) }
            }
        }
    }
}
