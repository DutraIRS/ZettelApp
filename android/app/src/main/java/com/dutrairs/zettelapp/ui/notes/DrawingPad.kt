package com.dutrairs.zettelapp.ui.notes

import android.graphics.Bitmap
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Redo
import androidx.compose.material.icons.automirrored.filled.Undo
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalIconToggleButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.PointerType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.components.FullScreenDialog
import java.io.ByteArrayOutputStream
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min

/* A drawing pad, as on the computer: freehand ink with a pen, a highlighter and an eraser, put
 * into the note as a PNG picture cropped to what was drawn, on white paper so it reads the same
 * in every theme. A stylus's pressure thickens the pen's line, and its eraser end erases. */

enum class InkTool { PEN, HIGHLIGHTER, ERASER }

private val PAPER = Color.White
private const val WIDE = 4f // the highlighter and the eraser are this many times as wide as the pen
private const val HIGHLIGHTER_ALPHA = 96 / 255f // the ink under it shows through
private const val MARGIN = 12f // px of paper left around the ink in the picture
private const val MAX_SIDE = 4096 // px: a picture no larger than this either way

/** The desktop's colours, with the names it gives them. */
private val COLOURS = listOf(
    Color(0xFF202124) to "Black",
    Color(0xFF1A73E8) to "Blue",
    Color(0xFFD93025) to "Red",
    Color(0xFF188038) to "Green",
    Color(0xFFE8710A) to "Orange",
    Color(0xFFFBBC04) to "Yellow",
)
private val WIDTHS = listOf(2f to "Fine", 4f to "Medium", 8f to "Thick") // dp

/** One line drawn without lifting the pen: its points (px) and, from a stylus, their pressure. */
class InkStroke(val tool: InkTool, val colour: Color, val width: Float) {
    val points = mutableStateListOf<Offset>() // grows while drawing, which redraws it
    val pressures = mutableListOf<Float>()

    fun add(point: Offset, pressure: Float) {
        val last = points.lastOrNull()
        if (last != null && (point - last).getDistance() < 0.5f) return
        pressures.add(pressure)
        points.add(point)
    }

    fun lineWidth(pressure: Float = 1f): Float =
        if (tool == InkTool.PEN) width * (0.35f + 0.65f * pressure) else width * WIDE

    fun bounds(): Rect {
        val half = lineWidth() / 2 + 1
        return Rect(
            points.minOf { it.x } - half, points.minOf { it.y } - half,
            points.maxOf { it.x } + half, points.maxOf { it.y } + half,
        )
    }
}

/** What is drawn, with Undo and Redo; the pen (never the eraser), colour and width chosen last
 * stay for next time, while the app runs. */
class DrawingPadState {
    var tool by mutableStateOf(lastTool)
    var colour by mutableStateOf(lastColour)
    var width by mutableStateOf(lastWidth)
    var strokes by mutableStateOf(listOf<InkStroke>())
        private set
    var active by mutableStateOf<InkStroke?>(null)
        private set
    private val past = mutableStateListOf<List<InkStroke>>()
    private val future = mutableStateListOf<List<InkStroke>>()

    val canUndo get() = past.isNotEmpty()
    val canRedo get() = future.isNotEmpty()
    val hasInk get() = strokes.any { it.tool != InkTool.ERASER }

    fun begin(stroke: InkStroke) {
        active = stroke
    }

    fun finish() {
        val stroke = active ?: return
        active = null
        change(strokes + stroke)
    }

    fun undo() {
        if (past.isEmpty()) return
        future.add(strokes)
        strokes = past.removeAt(past.lastIndex)
    }

    fun redo() {
        if (future.isEmpty()) return
        past.add(strokes)
        strokes = future.removeAt(future.lastIndex)
    }

    fun clear() {
        if (strokes.isNotEmpty()) change(emptyList())
    }

    fun remember() {
        lastTool = if (tool == InkTool.ERASER) InkTool.PEN else tool // a blank page has nothing to erase
        lastColour = colour
        lastWidth = width
    }

    private fun change(to: List<InkStroke>) {
        past.add(strokes)
        future.clear()
        strokes = to
    }

    private companion object {
        var lastTool = InkTool.PEN
        var lastColour = COLOURS[0].first
        var lastWidth = WIDTHS[1].first
    }
}

/** Draw [stroke]; the eraser paints paper over what is under it. */
private fun DrawScope.drawInk(stroke: InkStroke) {
    val points = stroke.points.toList()
    if (points.isEmpty()) return
    val colour = when (stroke.tool) {
        InkTool.PEN -> stroke.colour
        InkTool.HIGHLIGHTER -> stroke.colour.copy(alpha = HIGHLIGHTER_ALPHA)
        InkTool.ERASER -> PAPER
    }
    fun pressure(i: Int) = stroke.pressures.getOrElse(i) { 1f }
    if (points.size == 1) {
        drawCircle(colour, stroke.lineWidth(pressure(0)) / 2, points[0])
    } else if (stroke.tool == InkTool.PEN && stroke.pressures.any { it != 1f }) {
        // Segment by segment, each as thick as the pen was pressed; opaque, the round ends don't show.
        for (i in 1 until points.size) {
            val width = stroke.lineWidth((pressure(i - 1) + pressure(i)) / 2)
            drawLine(colour, points[i - 1], points[i], width, cap = StrokeCap.Round)
        }
    } else {
        // One path, so a see-through highlighter doesn't darken where the line crosses itself.
        val path = Path().apply {
            moveTo(points[0].x, points[0].y)
            for (point in points.drop(1)) lineTo(point.x, point.y)
        }
        drawPath(path, colour, style = Stroke(stroke.lineWidth(), cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

/** The drawing as PNG bytes, on white paper cropped to its ink with a margin; null with no ink. */
fun drawingPng(strokes: List<InkStroke>, density: Density): ByteArray? {
    val inked = strokes.filter { it.tool != InkTool.ERASER }.map { it.bounds() }
    if (inked.isEmpty()) return null
    val left = floor(inked.minOf { it.left } - MARGIN)
    val top = floor(inked.minOf { it.top } - MARGIN)
    val width = min(MAX_SIDE, ceil(inked.maxOf { it.right } + MARGIN - left).toInt())
    val height = min(MAX_SIDE, ceil(inked.maxOf { it.bottom } + MARGIN - top).toInt())
    val image = ImageBitmap(width, height)
    val size = Size(width.toFloat(), height.toFloat())
    CanvasDrawScope().draw(density, LayoutDirection.Ltr, androidx.compose.ui.graphics.Canvas(image), size) {
        drawRect(PAPER)
        translate(-left, -top) { strokes.forEach { drawInk(it) } }
    }
    val out = ByteArrayOutputStream()
    image.asAndroidBitmap().compress(Bitmap.CompressFormat.PNG, 100, out)
    return out.toByteArray()
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DrawingDialog(onDismiss: () -> Unit, onInsert: (ByteArray) -> Unit) {
    val pad = remember { DrawingPadState() }
    val density = LocalDensity.current
    var confirming by remember { mutableStateOf(false) }
    val close: () -> Unit = {
        if (pad.hasInk) {
            confirming = true // there is ink on the paper: ask first
        } else {
            pad.remember()
            onDismiss()
        }
    }
    FullScreenDialog(onDismissRequest = close) {
        Scaffold(
            topBar = {
                TopAppBar(
                    title = { Text(tr("Drawing")) },
                    navigationIcon = { IconButton(onClick = close) { Icon(Icons.Filled.Close, tr("Close")) } },
                    actions = {
                        IconButton(onClick = pad::undo, enabled = pad.canUndo) {
                            Icon(Icons.AutoMirrored.Filled.Undo, tr("Undo"))
                        }
                        IconButton(onClick = pad::redo, enabled = pad.canRedo) {
                            Icon(Icons.AutoMirrored.Filled.Redo, tr("Redo"))
                        }
                        IconButton(onClick = pad::clear, enabled = pad.strokes.isNotEmpty()) {
                            Icon(Icons.Outlined.Delete, tr("Clear the drawing"))
                        }
                        TextButton(
                            onClick = {
                                pad.remember()
                                drawingPng(pad.strokes, density)?.let(onInsert)
                            },
                            enabled = pad.hasInk,
                        ) { Text(tr("Insert")) }
                    },
                )
            },
            bottomBar = { InkToolbar(pad) },
        ) { padding ->
            InkCanvas(pad, Modifier.padding(padding).fillMaxSize())
        }
        if (confirming) {
            AlertDialog(
                onDismissRequest = { confirming = false },
                text = { Text(tr("Discard this drawing?")) },
                confirmButton = {
                    TextButton(onClick = { confirming = false; pad.remember(); onDismiss() }) { Text(tr("Discard")) }
                },
                dismissButton = { TextButton(onClick = { confirming = false }) { Text(tr("Cancel")) } },
            )
        }
    }
}

/** The paper: what is drawn lies in a layer of its own, redrawn only when it changes. */
@Composable
private fun InkCanvas(pad: DrawingPadState, modifier: Modifier) {
    val density = LocalDensity.current
    val description = tr("Drawing area")
    Box(
        modifier.clipToBounds().background(PAPER).semantics { contentDescription = description }
            .pointerInput(pad) {
                awaitEachGesture {
                    val down = awaitFirstDown()
                    val stylus = down.type == PointerType.Stylus || down.type == PointerType.Eraser
                    fun pressure(change: PointerInputChange) = if (stylus) change.pressure.coerceIn(0f, 1f) else 1f
                    val tool = if (down.type == PointerType.Eraser) InkTool.ERASER else pad.tool
                    val stroke = InkStroke(tool, pad.colour, with(density) { pad.width.dp.toPx() })
                    stroke.add(down.position, pressure(down))
                    pad.begin(stroke)
                    down.consume()
                    while (true) {
                        val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        change.historical.forEach { stroke.add(it.position, pressure(change)) }
                        stroke.add(change.position, pressure(change))
                        change.consume()
                        if (!change.pressed) break
                    }
                    pad.finish()
                }
            },
    ) {
        Canvas(Modifier.fillMaxSize().graphicsLayer()) { pad.strokes.forEach { drawInk(it) } }
        Canvas(Modifier.fillMaxSize()) { pad.active?.let { drawInk(it) } }
    }
}

/** Pen, highlighter or eraser and the line's width on one row; the colours on the next. */
@Composable
private fun InkToolbar(pad: DrawingPadState) {
    Surface(color = MaterialTheme.colorScheme.surfaceContainer, tonalElevation = 2.dp) {
        Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(vertical = 4.dp)) {
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                for ((tool, icon, name) in listOf(
                    Triple(InkTool.PEN, PenIcon, "Pen"),
                    Triple(InkTool.HIGHLIGHTER, HighlighterIcon, "Highlighter"),
                    Triple(InkTool.ERASER, EraserIcon, "Eraser"),
                )) {
                    FilledTonalIconToggleButton(checked = pad.tool == tool, onCheckedChange = { pad.tool = tool }) {
                        Icon(icon, tr(name))
                    }
                }
                Spacer(Modifier.width(24.dp))
                for ((width, name) in WIDTHS) {
                    Choice(selected = pad.width == width, name = tr(name), onClick = { pad.width = width }) {
                        Box(Modifier.size(max(4f, width * 1.6f).dp).background(MaterialTheme.colorScheme.onSurface, CircleShape))
                    }
                }
            }
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 8.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                for ((colour, name) in COLOURS) {
                    val pick: () -> Unit = {
                        pad.colour = colour
                        if (pad.tool == InkTool.ERASER) {
                            pad.tool = InkTool.PEN // picking a colour picks up the pen
                        }
                    }
                    Choice(selected = pad.colour == colour, name = tr(name), onClick = pick) {
                        Box(
                            Modifier.size(26.dp).background(colour, CircleShape)
                                .border(1.dp, MaterialTheme.colorScheme.outline, CircleShape),
                        )
                    }
                }
            }
        }
    }
}

/** One of a row of choices: a ring around it when chosen, read out as a radio button. */
@Composable
private fun Choice(selected: Boolean, name: String, onClick: () -> Unit, content: @Composable () -> Unit) {
    val ring = if (selected) MaterialTheme.colorScheme.primary else Color.Transparent
    Box(
        Modifier.size(48.dp).padding(4.dp).border(2.dp, ring, CircleShape)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick)
            .semantics { contentDescription = name },
        contentAlignment = Alignment.Center,
    ) { content() }
}

/** The Fluent icons the desktop draws for its tools where the Windows icon font is missing. */
private fun fluentIcon(name: String, path: String): ImageVector =
    ImageVector.Builder(name, defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 20f, viewportHeight = 20f)
        .addPath(PathParser().parsePathString(path).toNodes(), fill = SolidColor(Color.Black))
        .build()

private val PenIcon = fluentIcon(
    "inking_tool",
    "M3.5 2.5a.5.5 0 0 0-1 0v3C2.5 6.33 3.17 7 4 7h.2l3.58 7.17q.26.5.75.71c-.05.66-.03 1.31.1 1.83q.13.5.45.88" +
        ".35.4.92.41.58-.02.93-.41.32-.37.43-.88c.14-.52.17-1.17.11-1.83.32-.14.6-.39.75-.7L15.81 7H16c.83 0 1.5" +
        "-.67 1.5-1.5v-3a.5.5 0 0 0-1 0v3a.5.5 0 0 1-.5.5H4a.5.5 0 0 1-.5-.5zM5.3 7h9.4l-3.37 6.72a.5.5 0 0 1" +
        "-.45.28H9.12a.5.5 0 0 1-.45-.28zm4.22 8h.96q.06.89-.08 1.46-.1.35-.21.45A.2.2 0 0 1 10 17a.2.2 0 0 1" +
        "-.18-.09 1 1 0 0 1-.21-.45q-.15-.57-.09-1.46",
)

private val HighlighterIcon = fluentIcon(
    "highlight",
    "M3.5 2c.28 0 .5.22.5.5v4c0 .28.22.5.5.5h11a.5.5 0 0 0 .5-.5v-4a.5.5 0 0 1 1 0v4c0 .65-.42 1.2-1 1.41V9a2 2" +
        " 0 0 1-2 2v2.07a2 2 0 0 1-1.1 1.8l-6.18 3.08A.5.5 0 0 1 6 17.5V11a2 2 0 0 1-2-2V7.91c-.58-.2-1-.76-1" +
        "-1.41v-4c0-.28.22-.5.5-.5M5 8v1a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V8zm2 3v5.7l5.45-2.73a1 1 0 0 0 .55-.9V11z",
)

private val EraserIcon = fluentIcon(
    "eraser",
    "M11.2 2.44a1.5 1.5 0 0 1 2.12 0l4.24 4.24a1.5 1.5 0 0 1 0 2.12L9.36 17h5.14a.5.5 0 1 1 0 1H7.82a1.5 1.5 0 0" +
        " 1-1.14-.44l-4.24-4.24a1.5 1.5 0 0 1 0-2.12zm1.41.7a.5.5 0 0 0-.7 0L5.53 9.52l4.95 4.95 6.36-6.36a.5.5" +
        " 0 0 0 0-.71zM9.78 15.18l-4.95-4.95-1.69 1.69a.5.5 0 0 0 0 .7l4.25 4.25c.2.2.5.2.7 0z",
)
