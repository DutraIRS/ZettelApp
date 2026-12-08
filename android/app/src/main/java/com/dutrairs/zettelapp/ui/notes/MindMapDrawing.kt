package com.dutrairs.zettelapp.ui.notes

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Link
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.vector.VectorPainter
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dutrairs.zettelapp.core.MindNode
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import java.util.Locale
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * One idea placed on the drawn map: [label] is its text as it fits, [branch] the central idea's
 * child it hangs from, [text] what the measuring made of the label (drawn as it is, every frame).
 */
data class MindBox(
    val id: String,
    val label: String,
    val depth: Int,
    val branch: Int,
    val note: Boolean,
    val rect: Rect,
    val text: Any? = null,
)

/** A line from a parent's right side to a child's left side; [depth] is the parent's. */
data class MindEdge(val from: Rect, val to: Rect, val branch: Int, val depth: Int)

class MindLayout(val boxes: List<MindBox>, val edges: List<MindEdge>, val bounds: Rect)

/**
 * The desktop's mind map layout (zettelapp/ui/mindmap.py): a column for each depth, as wide as its
 * widest idea; leaves stacked top to bottom, each parent centred on its children.
 */
object MindLayouts {
    data class Measured(val label: String, val size: Size, val text: Any? = null)

    fun place(root: MindNode, gapX: Float, gapY: Float, measure: (MindNode, Int) -> Measured): MindLayout {
        val lines = MindTree.lines(root)
        val sized = HashMap<String, Measured>()
        val colWidth = HashMap<Int, Float>()
        for (line in lines) {
            val m = measure(line.node, line.depth)
            sized[line.node.id] = m
            colWidth[line.depth] = max(colWidth[line.depth] ?: 0f, m.size.width)
        }
        val colX = FloatArray(colWidth.size)
        for (d in 1 until colX.size) colX[d] = colX[d - 1] + (colWidth[d - 1] ?: 0f) + gapX
        val rects = HashMap<String, Rect>()
        var cursor = 0f
        fun place(node: MindNode, depth: Int): Pair<Float, Float> {
            val size = sized.getValue(node.id).size
            if (node.children.isEmpty()) {
                val top = cursor
                cursor += size.height + gapY
                rects[node.id] = Rect(Offset(colX[depth], top), size)
                return top to top + size.height
            }
            val spans = node.children.map { place(it, depth + 1) }
            val top = (spans.first().first + spans.last().second) / 2 - size.height / 2
            rects[node.id] = Rect(Offset(colX[depth], top), size)
            return min(top, spans.first().first) to max(top + size.height, spans.last().second)
        }
        place(root, 0)
        val branch = HashMap<String, Int>()
        root.children.forEachIndexed { i, child -> MindTree.lines(child).forEach { branch[it.node.id] = i } }
        val boxes = lines.map {
            val id = it.node.id
            val m = sized.getValue(id)
            MindBox(id, m.label, it.depth, branch[id] ?: 0, it.node.note != null, rects.getValue(id), m.text)
        }
        val edges = lines.flatMap { line ->
            line.node.children.map { MindEdge(rects.getValue(line.node.id), rects.getValue(it.id), branch[it.id] ?: 0, line.depth) }
        }
        val bounds = boxes.map { it.rect }.reduce { a, b ->
            Rect(min(a.left, b.left), min(a.top, b.top), max(a.right, b.right), max(a.bottom, b.bottom))
        }
        return MindLayout(boxes, edges, bounds)
    }
}

/** What the drawn map looks like in the current theme, and the means to measure and draw its text. */
class MindLook(
    val measurer: TextMeasurer,
    val density: Density,
    val styles: List<TextStyle>,
    val accent: Color,
    val onAccent: Color,
    val surface: Color,
    val text: Color,
    val branches: List<Color>,
    val link: VectorPainter,
) {
    private fun px(dp: Float) = dp * density.density
    val padX get() = px(14f)
    val padY get() = px(8f)

    fun style(depth: Int) = styles[min(depth, 2)]
    fun branch(i: Int) = branches[i % branches.size]

    private fun width(text: String, style: TextStyle) =
        measurer.measure(text, style, maxLines = 1, softWrap = false).size.width

    /** The idea's text cut to fit the desktop's widest box, with an ellipsis when cut. */
    private fun label(text: String, style: TextStyle): String {
        val limit = px(260f)
        if (width(text, style) <= limit) return text
        var lo = 0
        var hi = text.length
        while (lo < hi) {
            val mid = (lo + hi + 1) / 2
            if (width(cut(text, mid), style) <= limit) lo = mid else hi = mid - 1
        }
        return cut(text, lo)
    }

    private fun cut(text: String, n: Int): String {
        var end = n
        if (end > 0 && text[end - 1].isHighSurrogate()) end-- // never half an emoji
        return text.take(end).trimEnd() + "…"
    }

    fun layout(root: MindNode): MindLayout = MindLayouts.place(root, px(56f), px(12f)) { node, depth ->
        val style = style(depth)
        val label = label(node.text.replace('\n', ' ').ifBlank { "…" }, style)
        val text = measurer.measure(label, style, maxLines = 1, softWrap = false)
        val icon = if (node.note != null) px(18f) else 0f
        MindLayouts.Measured(label, Size(text.size.width + 2 * padX + icon, text.size.height + 2 * padY), text)
    }

    fun boxColors(box: MindBox): Triple<Color, Color?, Color> = when (box.depth) {
        0 -> Triple(accent, null, onAccent)
        1 -> Triple(branch(box.branch).copy(alpha = 40 / 255f), branch(box.branch), text)
        else -> Triple(surface, branch(box.branch), text)
    }

    fun strokeDp(box: MindBox) = if (box.depth == 1) 2f else 1.4f
    fun edgeDp(edge: MindEdge) = if (edge.depth == 0) 2.2f else 1.6f
}

@Composable
fun rememberMindLook(): MindLook {
    val measurer = rememberTextMeasurer(cacheSize = 64)
    val density = LocalDensity.current
    val colors = MaterialTheme.colorScheme
    val groups = LocalZettelColors.current.groups
    val link = rememberVectorPainter(Icons.Filled.Link)
    return remember(measurer, density, colors, groups, link) {
        MindLook(
            measurer = measurer,
            density = density,
            styles = listOf(
                TextStyle(fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
                TextStyle(fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
                TextStyle(fontSize = 13.sp),
            ),
            accent = colors.primary,
            onAccent = colors.onPrimary,
            surface = colors.surface,
            text = colors.onSurface,
            branches = groups.ifEmpty { listOf(colors.primary) },
            link = link,
        )
    }
}

/** The map in [layout]'s own pixels; [selected] gets the desktop's dashed outline. */
fun DrawScope.drawMindMap(layout: MindLayout, look: MindLook, selected: String?) {
    for (edge in layout.edges) {
        val start = Offset(edge.from.right, edge.from.center.y)
        val end = Offset(edge.to.left, edge.to.center.y)
        val dx = (end.x - start.x) * 0.5f
        val path = Path().apply {
            moveTo(start.x, start.y)
            cubicTo(start.x + dx, start.y, end.x - dx, end.y, end.x, end.y)
        }
        drawPath(path, look.branch(edge.branch), style = Stroke(look.edgeDp(edge).dp.toPx(), cap = StrokeCap.Round))
    }
    val corner = CornerRadius(8.dp.toPx())
    for (box in layout.boxes) {
        val (fill, stroke, ink) = look.boxColors(box)
        val r = box.rect
        if (box.depth == 1) drawRoundRect(look.surface, r.topLeft, r.size, corner)
        drawRoundRect(fill, r.topLeft, r.size, corner)
        if (stroke != null) drawRoundRect(stroke, r.topLeft, r.size, corner, style = Stroke(look.strokeDp(box).dp.toPx()))
        if (box.id == selected) {
            val out = r.inflate(3.dp.toPx())
            val dash = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 4.dp.toPx()))
            drawRoundRect(look.text, out.topLeft, out.size, CornerRadius(10.dp.toPx()), style = Stroke(1.5.dp.toPx(), pathEffect = dash))
        }
        val text = box.text as? TextLayoutResult
            ?: look.measurer.measure(box.label, look.style(box.depth), maxLines = 1, softWrap = false)
        drawText(text, color = ink, topLeft = Offset(r.left + look.padX, r.center.y - text.size.height / 2f))
        if (box.note) {
            val icon = 12.dp.toPx()
            translate(r.right - look.padX - icon, r.center.y - icon / 2) {
                with(look.link) { draw(Size(icon, icon), colorFilter = ColorFilter.tint(ink)) }
            }
        }
    }
}

/** The drawn map: pinch to zoom, drag to move, tap an idea to pick it. */
@Composable
fun MindMapCanvas(root: MindNode, selected: String?, onTap: (String?) -> Unit, modifier: Modifier = Modifier) {
    val look = rememberMindLook()
    val layout = remember(root, look) { look.layout(root) }
    var scale by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    var size by remember { mutableStateOf(IntSize.Zero) }
    var fitted by remember { mutableStateOf(false) }
    val current by rememberUpdatedState(layout)
    val tap by rememberUpdatedState(onTap)
    LaunchedEffect(size) {
        if (size == IntSize.Zero || fitted) return@LaunchedEffect
        fitted = true
        val margin = 24 * look.density.density
        val b = layout.bounds
        scale = min((size.width - 2 * margin) / b.width, (size.height - 2 * margin) / b.height).coerceIn(0.5f, 1.25f)
        // A map bigger than the screen starts at its central idea; a smaller one sits in the middle.
        val x = if (b.width * scale <= size.width - 2 * margin) (size.width - b.width * scale) / 2 - b.left * scale
        else margin - b.left * scale
        val rootY = layout.boxes.first().rect.center.y
        val y = if (b.height * scale <= size.height - 2 * margin) (size.height - b.height * scale) / 2 - b.top * scale
        else size.height / 2f - rootY * scale
        offset = Offset(x, y)
    }
    Canvas(
        modifier
            .clipToBounds()
            .onSizeChanged { size = it }
            .semantics { contentDescription = tr("Mind map") }
            .pointerInput(Unit) {
                detectTransformGestures { centroid, pan, zoom, _ ->
                    val next = (scale * zoom).coerceIn(0.2f, 4f)
                    offset = (offset - centroid) * (next / scale) + centroid + pan
                    scale = next
                }
            }
            .pointerInput(Unit) {
                detectTapGestures { at ->
                    val world = (at - offset) / scale
                    tap(current.boxes.lastOrNull { it.rect.inflate(4.dp.toPx()).contains(world) }?.id)
                }
            },
    ) {
        withTransform({
            translate(offset.x, offset.y)
            scale(scale, scale, pivot = Offset.Zero)
        }) { drawMindMap(layout, look, selected) }
    }
}

private const val EXPORT_MARGIN_DP = 24f
private const val MAX_PIXELS = 40_000_000f
private const val MAX_SIDE = 16_000f

/** The map as a picture at twice its size in dp (less for a huge map), on the theme's surface. */
fun MindLook.image(layout: MindLayout): ImageBitmap {
    val margin = EXPORT_MARGIN_DP * density.density
    val w = layout.bounds.width + 2 * margin
    val h = layout.bounds.height + 2 * margin
    val k = minOf(2f / density.density, sqrt(MAX_PIXELS / (w * h)), MAX_SIDE / w, MAX_SIDE / h)
    val image = ImageBitmap(ceil(w * k).toInt().coerceAtLeast(1), ceil(h * k).toInt().coerceAtLeast(1))
    CanvasDrawScope().draw(density, LayoutDirection.Ltr, Canvas(image), Size(image.width.toFloat(), image.height.toFloat())) {
        drawRect(surface)
        withTransform({
            scale(k, k, pivot = Offset.Zero)
            translate(margin - layout.bounds.left, margin - layout.bounds.top)
        }) { drawMindMap(layout, this@image, null) }
    }
    return image
}

/** Material's link icon, for the SVG (24 by 24). */
private const val LINK_PATH =
    "M3.9,12c0,-1.71 1.39,-3.1 3.1,-3.1h4V7H7c-2.76,0 -5,2.24 -5,5s2.24,5 5,5h4v-1.9H7c-1.71,0 -3.1,-1.39 " +
        "-3.1,-3.1zM8,13h8v-2H8v2zM17,7h-4v1.9h4c1.71,0 3.1,1.39 3.1,3.1s-1.39,3.1 -3.1,3.1h-4V17h4c2.76,0 " +
        "5,-2.24 5,-5s-2.24,-5 -5,-5z"

private fun Color.hex() = String.format(Locale.ROOT, "#%06X", toArgb() and 0xFFFFFF)

private fun xml(text: String) = buildString {
    for (c in text) when (c) {
        '&' -> append("&amp;")
        '<' -> append("&lt;")
        '>' -> append("&gt;")
        '"' -> append("&quot;")
        else -> if (c < ' ' && c != '\t') append(' ') else append(c)
    }
}

/** The same map as an SVG, in dp, which browsers and drawing programs open. */
fun MindLook.svg(layout: MindLayout, title: String): String {
    val d = density.density
    val margin = EXPORT_MARGIN_DP
    fun u(v: Float) = String.format(Locale.ROOT, "%.1f", v)
    fun x(v: Float) = u(v / d - layout.bounds.left / d + margin)
    fun y(v: Float) = u(v / d - layout.bounds.top / d + margin)
    val w = layout.bounds.width / d + 2 * margin
    val h = layout.bounds.height / d + 2 * margin
    val out = StringBuilder()
    out.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n")
    out.append("<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"${u(w)}\" height=\"${u(h)}\" viewBox=\"0 0 ${u(w)} ${u(h)}\">\n")
    out.append("<title>${xml(title)}</title>\n")
    // In numbers, not 100%: SVG Tiny renderers (Qt's among them) ignore percentages here.
    out.append("<rect width=\"${u(w)}\" height=\"${u(h)}\" fill=\"${surface.hex()}\"/>\n")
    for (e in layout.edges) {
        val sx = e.from.right
        val sy = e.from.center.y
        val ex = e.to.left
        val ey = e.to.center.y
        val dx = (ex - sx) * 0.5f
        out.append(
            "<path d=\"M${x(sx)},${y(sy)} C${x(sx + dx)},${y(sy)} ${x(ex - dx)},${y(ey)} ${x(ex)},${y(ey)}\" " +
                "fill=\"none\" stroke=\"${branch(e.branch).hex()}\" stroke-width=\"${edgeDp(e)}\" stroke-linecap=\"round\"/>\n",
        )
    }
    for (box in layout.boxes) {
        val (fill, stroke, ink) = boxColors(box)
        val r = box.rect
        val geometry = "x=\"${x(r.left)}\" y=\"${y(r.top)}\" width=\"${u(r.width / d)}\" height=\"${u(r.height / d)}\" rx=\"8\""
        if (box.depth == 1) out.append("<rect $geometry fill=\"${surface.hex()}\"/>\n")
        out.append("<rect $geometry fill=\"${fill.hex()}\" fill-opacity=\"${u(fill.alpha)}\"")
        if (stroke != null) out.append(" stroke=\"${stroke.hex()}\" stroke-width=\"${strokeDp(box)}\"")
        out.append("/>\n")
        val style = style(box.depth)
        val weight = if (box.depth <= 1) "600" else "400"
        out.append(
            "<text x=\"${x(r.left + padX)}\" y=\"${y(r.center.y)}\" dominant-baseline=\"central\" " +
                "font-family=\"Roboto, 'Segoe UI', sans-serif\" font-size=\"${u(style.fontSize.value * density.fontScale)}\" " +
                "font-weight=\"$weight\" fill=\"${ink.hex()}\">${xml(box.label)}</text>\n",
        )
        if (box.note) {
            val left = x(r.right - padX - 12 * d)
            val top = y(r.center.y - 6 * d)
            out.append("<path d=\"$LINK_PATH\" fill=\"${ink.hex()}\" transform=\"translate($left $top) scale(0.5)\"/>\n")
        }
    }
    out.append("</svg>\n")
    return out.toString()
}
