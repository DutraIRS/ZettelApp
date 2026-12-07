package com.dutrairs.zettelapp.ui.notes

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.tr
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import java.io.File

/** The desktop's Insert web link: an address, written as [the selected text](address). */
@Composable
fun WebLinkDialog(onDismiss: () -> Unit, onInsert: (String) -> Unit) {
    var address by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Insert web link")) },
        text = {
            OutlinedTextField(
                value = address,
                onValueChange = { address = it },
                label = { Text(tr("Address (http, https or mailto):")) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false),
                modifier = Modifier.fillMaxWidth(),
            )
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onInsert(address.trim()) }, enabled = address.isNotBlank()) { Text(tr("Insert")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

@Serializable
data class WebLink(val markdown: String)

/** What the core makes of a formula: how it looks, what it did not understand, its Markdown. */
@Serializable
data class FormulaCheck(val html: String = "", val error: String = "", val markdown: String = "")

/**
 * The desktop's Insert formula: LaTeX, inline or on its own line, with a preview drawn as the
 * reading view draws formulas. [onInsert] gets the Markdown and whether it is a line of its own.
 */
@Composable
fun FormulaDialog(initial: String, assetsDir: String, textSize: Int, onDismiss: () -> Unit, onInsert: (String, Boolean) -> Unit) {
    var latex by remember { mutableStateOf(initial) }
    var display by remember { mutableStateOf(false) }
    var check by remember { mutableStateOf(FormulaCheck()) }
    LaunchedEffect(latex, display) {
        delay(250) // let the typing settle
        check = runCatching { Core.call<FormulaCheck>("formula", "latex" to latex, "display" to display) }.getOrDefault(FormulaCheck())
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Insert formula")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(
                    tr("Write the formula in LaTeX, for example {example}.", "example" to """\frac{a}{b},  x^2,  \sqrt{x},  \sum_{i=1}^{n} i,  \alpha"""),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = latex,
                    onValueChange = { latex = it },
                    label = { Text(tr("LaTeX")) },
                    textStyle = MaterialTheme.typography.bodyLarge.copy(fontFamily = FontFamily.Monospace),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Ascii, autoCorrectEnabled = false),
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                )
                listOf(false to tr("Inline, inside a sentence"), true to tr("On its own line, centred")).forEach { (block, label) ->
                    Row(
                        Modifier.fillMaxWidth().selectable(selected = display == block, role = Role.RadioButton) { display = block },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = display == block, onClick = null, modifier = Modifier.padding(8.dp))
                        Text(label)
                    }
                }
                Text(tr("Preview"), style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(top = 4.dp))
                Box(Modifier.fillMaxWidth().height(96.dp)) {
                    if (check.html.isNotEmpty()) {
                        ReadingView(
                            header = null,
                            html = if (display) check.html else "<p style=\"text-align:center\">${check.html}</p>",
                            assetsDir = assetsDir,
                            textSize = textSize + 4,
                            bottomPadding = 0.dp,
                            onLink = {},
                        )
                    }
                }
                if (check.error.isNotEmpty()) {
                    Text(check.error, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onInsert(check.markdown, display) }, enabled = check.markdown.isNotEmpty() && check.error.isEmpty()) {
                Text(tr("Insert"))
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

@Serializable
data class NotePicture(val name: String, val url: String = "")

/** A picture of the vault, made small enough for a thumbnail, off the main thread. */
@Composable
private fun thumbnail(file: File): ImageBitmap? = produceState<ImageBitmap?>(null, file) {
    value = withContext(Dispatchers.IO) {
        runCatching {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.path, bounds)
            var sample = 1
            while (maxOf(bounds.outWidth, bounds.outHeight) / (sample * 2) >= 256) sample *= 2
            BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply { inSampleSize = sample })?.asImageBitmap()
        }.getOrNull()
    }
}.value

/**
 * The note's title image, the picture shown at its top: one of the pictures in its text, as
 * the desktop's Use as title image. [current] is the one shown now ("" for none).
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun TitleImageDialog(pictures: List<NotePicture>, current: String, assetsDir: String, onDismiss: () -> Unit, onPick: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Title image")) },
        text = {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                pictures.forEach { p ->
                    val chosen = p.name == current
                    Box(
                        Modifier.size(96.dp).clip(RoundedCornerShape(12.dp))
                            .border(if (chosen) 3.dp else 1.dp, if (chosen) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(12.dp))
                            .selectable(selected = chosen, role = Role.RadioButton) { onDismiss(); onPick(p.name) },
                    ) {
                        thumbnail(File(assetsDir, p.name))?.let {
                            Image(it, tr("Use as title image"), Modifier.size(96.dp), contentScale = ContentScale.Crop)
                        }
                        if (chosen) {
                            Icon(Icons.Filled.CheckCircle, null, Modifier.align(Alignment.TopEnd).padding(4.dp), tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text(tr("Close")) } },
        dismissButton = {
            if (current.isNotEmpty()) TextButton(onClick = { onDismiss(); onPick("") }) { Text(tr("Remove title image")) }
        },
    )
}
