package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import com.dutrairs.zettelapp.ui.theme.THEME_COLOURS
import com.dutrairs.zettelapp.ui.theme.parseColorOrNull

/** The desktop's colour choices (ui/options/general.py): name, title and what it colours. */
private fun colourTitle(name: String): String = when (name) {
    "primary" -> tr("Primary colour")
    "secondary" -> tr("Secondary colour")
    "highlight" -> tr("Highlight colour")
    else -> tr("Text colour")
}

private fun colourDetail(name: String): String = when (name) {
    "primary" -> tr("Buttons, check boxes, tabs and the other accents")
    "secondary" -> tr("Links, in notes and in the program")
    "highlight" -> tr("Selected text and find matches")
    else -> tr("The text of the whole program")
}

// A palette to pick from at a tap: ZettelApp's blue, the desktop's tag colours, and greys for text.
private val SWATCHES = listOf(
    "#1B5FD9", "#6250D6", "#9C27B0", "#E87BA4", "#E34948",
    "#EB6834", "#EDA100", "#1BAF7A", "#008300", "#00897B",
    "#795548", "#607D8B", "#444444", "#000000", "#FFFFFF",
)

private val HEX = Regex("#[0-9a-fA-F]{6}")

/** A round swatch of [color], ticked when [picked]. */
@Composable
private fun Swatch(color: Color, picked: Boolean, modifier: Modifier = Modifier) {
    Box(
        modifier.size(40.dp).background(color, CircleShape).border(1.dp, MaterialTheme.colorScheme.outlineVariant, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        if (picked) Icon(Icons.Filled.Check, null, tint = if (color.luminance() > 0.5f) Color.Black else Color.White)
    }
}

/** Settings ▸ Appearance: the four colours a user may choose over the theme. */
@Composable
fun ThemeColourRows(vm: AppViewModel) {
    var editing by remember { mutableStateOf<String?>(null) }
    THEME_COLOURS.forEach { name ->
        val chosen = vm.themeColours[name].orEmpty()
        ListItem(
            headlineContent = { Text(colourTitle(name)) },
            supportingContent = { Text(colourDetail(name)) },
            leadingContent = { Icon(Icons.Outlined.Palette, null) },
            // The colour in use, the theme's own until one is chosen: a word here sat out of line.
            trailingContent = { Swatch(parseColorOrNull(chosen) ?: themeColour(name), false, Modifier.size(28.dp)) },
            modifier = Modifier.clickable { editing = name },
        )
    }
    editing?.let { name ->
        ColourDialog(name, vm.themeColours[name].orEmpty(), { editing = null }) { vm.setThemeColour(name, it) }
    }
}

/** The colour the theme gives [name] while none is chosen. */
@Composable
private fun themeColour(name: String): Color = when (name) {
    "secondary" -> LocalZettelColors.current.link
    "highlight" -> LocalZettelColors.current.highlight
    "text" -> MaterialTheme.colorScheme.onSurface
    else -> MaterialTheme.colorScheme.primary
}

/** Pick colour [name]: a swatch, a #rrggbb of one's own, or the theme's own colour (""). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ColourDialog(name: String, current: String, onDismiss: () -> Unit, onPick: (String) -> Unit) {
    var hex by remember { mutableStateOf(current.uppercase()) }
    val valid = HEX.matches(hex)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(colourTitle(name)) },
        text = {
            Column {
                FlowRow(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    SWATCHES.forEach { s ->
                        Swatch(
                            parseColorOrNull(s) ?: Color.Gray,
                            s.equals(hex, ignoreCase = true),
                            Modifier.clickable { hex = s }.semantics {
                                contentDescription = s
                                selected = s.equals(hex, ignoreCase = true)
                            },
                        )
                    }
                }
                OutlinedTextField(
                    value = hex,
                    onValueChange = { hex = it.trim().take(7).uppercase() },
                    singleLine = true,
                    placeholder = { Text("#RRGGBB") },
                    leadingIcon = parseColorOrNull(if (valid) hex else "")?.let { { Swatch(it, false, Modifier.size(24.dp)) } },
                    isError = hex.isNotEmpty() && !valid,
                    modifier = Modifier.fillMaxWidth().padding(top = 16.dp),
                )
                TextButton(onClick = { onDismiss(); onPick("") }, Modifier.padding(top = 8.dp)) { Text(tr("Use the theme's colour")) }
            }
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onPick(hex.lowercase()) }, enabled = valid) { Text(tr("OK")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}
