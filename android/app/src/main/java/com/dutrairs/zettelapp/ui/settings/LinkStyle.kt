package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr

/** The desktop's line patterns (core.models.DASH_PATTERNS): dash and gap lengths in line widths. */
val DASH_PATTERNS: Map<String, List<Float>> = linkedMapOf(
    "solid" to emptyList(),
    "dashed" to listOf(4f, 2.5f),
    "dotted" to listOf(0f, 2.5f),
    "dash_dot" to listOf(4f, 2.5f, 0f, 2.5f),
    "dash_dot_dot" to listOf(4f, 2.5f, 0f, 2.5f, 0f, 2.5f),
    "long_dash" to listOf(9f, 3f),
)

/** The tips a link can end in, as the desktop names them (ui/link_style.py). */
val TIP_KEYS = listOf("triangle", "triangle_hollow", "diamond", "diamond_hollow", "open", "circle", "bar")

fun lineStyleName(key: String): String = when (key) {
    "solid" -> tr("Solid")
    "dashed" -> tr("Dashed")
    "dotted" -> tr("Dotted")
    "dash_dot" -> tr("Dash-dot")
    "dash_dot_dot" -> tr("Dash-dot-dot")
    "long_dash" -> tr("Long dash")
    else -> key
}

fun tipName(key: String): String = when (key) {
    "triangle" -> tr("Filled triangle")
    "triangle_hollow" -> tr("Hollow triangle")
    "diamond" -> tr("Filled diamond")
    "diamond_hollow" -> tr("Hollow diamond")
    "open" -> tr("Open arrow")
    "circle" -> tr("Circle")
    "bar" -> tr("Bar")
    else -> tr("No tip")
}

/**
 * A short link drawn as a type draws it: its colour, its line pattern, a [tip] at the right end
 * and a [startTip] at the left (an undirected type passes the same tip for both).
 */
@Composable
fun LinkPreview(color: Color, lineStyle: String, tip: String, startTip: String, modifier: Modifier = Modifier.size(44.dp, 18.dp)) {
    Canvas(modifier) {
        val width = 2.dp.toPx()
        val y = size.height / 2
        val tipSize = 7.dp.toPx()
        val start = if (startTip == "none") 0f else tipSize
        val end = if (tip == "none") size.width else size.width - tipSize
        val dashes = DASH_PATTERNS[lineStyle].orEmpty()
        // A 0-long dash is a round dot: draw it a hair long so the round cap shows.
        val effect = if (dashes.isEmpty()) null else PathEffect.dashPathEffect(dashes.map { maxOf(it, 0.01f) * width }.toFloatArray())
        drawLine(color, Offset(start, y), Offset(end, y), width, StrokeCap.Round, effect)
        // The tips' points sit half a line inside, so a hollow tip's outline is not cut off.
        if (tip != "none") drawTip(Offset(size.width - width / 2, y), 1f, tip, tipSize, color, width)
        if (startTip != "none") drawTip(Offset(width / 2, y), -1f, startTip, tipSize, color, width)
    }
}

/** A tip with its point at [point], facing along x ([dir] 1 points right, -1 left). */
private fun DrawScope.drawTip(point: Offset, dir: Float, tip: String, size: Float, color: Color, width: Float) {
    fun at(back: Float, side: Float) = Offset(point.x - dir * back, point.y + side)
    val stroke = Stroke(width)
    when {
        tip == "open" -> {
            drawLine(color, at(size, size * 0.55f), point, width, StrokeCap.Round)
            drawLine(color, at(size, -size * 0.55f), point, width, StrokeCap.Round)
        }
        tip == "bar" -> drawLine(color, at(0f, size * 0.65f), at(0f, -size * 0.65f), width, StrokeCap.Round)
        tip == "circle" -> drawCircle(color, size * 0.45f, at(size * 0.45f, 0f))
        tip.startsWith("diamond") -> {
            val path = Path().apply {
                moveTo(point.x, point.y)
                at(size * 0.8f, size * 0.5f).let { lineTo(it.x, it.y) }
                at(size * 1.6f, 0f).let { lineTo(it.x, it.y) }
                at(size * 0.8f, -size * 0.5f).let { lineTo(it.x, it.y) }
                close()
            }
            if (tip.endsWith("hollow")) drawPath(path, color, style = stroke) else drawPath(path, color)
        }
        else -> { // triangle, filled or hollow
            val path = Path().apply {
                moveTo(point.x, point.y)
                at(size, size * 0.55f).let { lineTo(it.x, it.y) }
                at(size, -size * 0.55f).let { lineTo(it.x, it.y) }
                close()
            }
            if (tip.endsWith("hollow")) drawPath(path, color, style = stroke) else drawPath(path, color)
        }
    }
}

/** A labelled dropdown whose entries are drawn: [label] above, each option a preview and its name. */
@Composable
fun StylePicker(
    label: String,
    options: List<String>,
    current: String,
    name: (String) -> String,
    preview: @Composable (String) -> Unit,
    onPick: (String) -> Unit,
) {
    var open by remember { mutableStateOf(false) }
    Text(label, style = MaterialTheme.typography.labelLarge)
    Box {
        Row(
            Modifier.fillMaxWidth().clickable { open = true }.padding(vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            preview(current)
            Spacer(Modifier.width(12.dp))
            Text(name(current), Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Icon(Icons.Filled.ArrowDropDown, null)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            options.forEach { key ->
                DropdownMenuItem(
                    text = { Text(name(key)) },
                    leadingIcon = { preview(key) },
                    onClick = { open = false; onPick(key) },
                )
            }
        }
    }
}
