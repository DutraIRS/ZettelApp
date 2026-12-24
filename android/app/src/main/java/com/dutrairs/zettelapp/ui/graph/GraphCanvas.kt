package com.dutrairs.zettelapp.ui.graph

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Fill
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dutrairs.zettelapp.core.GraphData
import com.dutrairs.zettelapp.core.GraphNode
import com.dutrairs.zettelapp.ui.theme.parseColor
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/** A diffusion's ramp, from a little influence to the most: vivid at both ends (as on the desktop). */
private val HeatLight = Color(0xFFFED976) to Color(0xFFB30018)
private val HeatDark = Color(0xFFA1401A) to Color(0xFFFFB35C)

/** A note where the view shows it: on screen, how far back (3D), and how much nearer things grow. */
private class Placed(val at: Offset, val depth: Float, val grow: Float)

/**
 * The notes and links of [graph], in 2D (pan and pinch) or, when [GraphData.dims] is 3, in 3D:
 * a drag turns it, a pinch zooms, and with [spin] it turns slowly by itself. Tapping a note
 * selects it. [colorOf] gives each note's fill; [heat], while a diffusion plays, replaces it
 * with a warm ramp; [highlight] (a search, a legend entry) dims the other notes. With
 * [groups], each group's area is shaded. [layer], when given, records the drawing (Save as image).
 * The drawing's bottom [bottomInset] is under a phone's bar: fitting the notes leaves it out.
 * [keepClear] more above it is under the selected note's card: the note moves up out of it.
 */
@Composable
fun GraphCanvas(
    graph: GraphData,
    selected: String?,
    fitRequest: Int,
    onSelect: (String?) -> Unit,
    colorOf: (GraphNode) -> Color,
    modifier: Modifier = Modifier,
    labels: Boolean = true,
    groups: Boolean = false,
    heat: Map<String, Float>? = null,
    highlight: Set<String>? = null,
    spin: Boolean = false,
    layer: GraphicsLayer? = null,
    bottomInset: Dp = 0.dp,
    keepClear: Dp = 0.dp,
) {
    val density = LocalDensity.current
    val colors = MaterialTheme.colorScheme
    val dark = colors.surface.luminance() < 0.5f
    val measurer = rememberTextMeasurer()
    val labelStyle = MaterialTheme.typography.labelSmall.copy(color = colors.onSurface, fontSize = 11.sp)
    val types = remember(graph) { graph.types.associateBy { it.id } }
    val typeColors = remember(graph) { graph.types.associate { it.id to parseColor(it.color) } }
    val unknownType = remember { parseColor("#898781") }
    // Titles and group names are laid out once: the measurer keeps only a few, and a frame shows
    // hundreds.
    val titles = remember(graph, labelStyle, density) { HashMap<String, TextLayoutResult>() }
    val groupNames = remember(graph, labelStyle, colors.onSurfaceVariant, density) { HashMap<Int, TextLayoutResult>() }
    val byId = remember(graph) { graph.nodes.associateBy { it.id } }
    val neighbours = remember(graph, selected) {
        if (selected == null) emptySet() else graph.edges.flatMap {
            when (selected) { it.src -> listOf(it.dst); it.dst -> listOf(it.src); else -> emptyList() }
        }.toSet()
    }
    val threeD = graph.dims == 3
    // The layout's unit box becomes a world big enough for the notes to breathe.
    val world = remember(graph) { with(density) { (300.dp + 60.dp * sqrt(graph.nodes.size.toFloat())).toPx() } }
    var scale by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    var yaw by remember { mutableFloatStateOf(0.5f) }
    var pitch by remember { mutableFloatStateOf(-0.35f) }
    val dimmed = colors.onSurface.copy(alpha = 0.12f)
    val muted = colors.outline

    LaunchedEffect(spin, threeD) {
        if (!spin || !threeD) return@LaunchedEffect
        var last = withFrameNanos { it }
        while (true) {
            val now = withFrameNanos { it }
            yaw += (now - last) / 1e9f * 0.35f
            last = now
        }
    }

    BoxWithConstraints(modifier.fillMaxSize()) {
        val w = constraints.maxWidth.toFloat()
        val h = constraints.maxHeight.toFloat() - with(density) { bottomInset.toPx() } // what is in view
        val margin = with(density) { 48.dp.toPx() }
        LaunchedEffect(fitRequest, w, h, threeD) {
            if (threeD) {
                // Turned any way, the notes stay in the sphere around the box's centre that
                // holds the farthest of them (not the whole box: they rarely reach its corners).
                // A little more room for the nearer side, which the perspective enlarges.
                val reach = graph.nodes.maxOfOrNull { n ->
                    sqrt((n.x - 0.5f) * (n.x - 0.5f) + (n.y - 0.5f) * (n.y - 0.5f) + (n.z - 0.5f) * (n.z - 0.5f))
                }?.coerceAtLeast(0.05f) ?: 0.5f
                scale = min(w - 2 * margin, h - 2 * margin) / (world * reach * 2.6f)
                offset = Offset(w / 2, h / 2)
                return@LaunchedEffect
            }
            val xs = graph.nodes.map { it.x * world }
            val ys = graph.nodes.map { it.y * world }
            val spanX = (xs.maxOrNull() ?: 0f) - (xs.minOrNull() ?: 0f)
            val spanY = (ys.maxOrNull() ?: 0f) - (ys.minOrNull() ?: 0f)
            scale = min((w - 2 * margin) / max(spanX, 1f), (h - 2 * margin) / max(spanY, 1f)).coerceIn(0.2f, 2.5f)
            val cx = ((xs.maxOrNull() ?: 0f) + (xs.minOrNull() ?: 0f)) / 2
            val cy = ((ys.maxOrNull() ?: 0f) + (ys.minOrNull() ?: 0f)) / 2
            offset = Offset(w / 2 - cx * scale, h / 2 - cy * scale)
        }

        val camera = world * 2.2f
        // Where each note is on screen now. Worked out while drawing and when tapped, not while
        // composing: a pan, a pinch or a turn then only redraws, and a tap meets the notes where
        // they are.
        fun place(): Map<String, Placed> = graph.nodes.associate { node ->
            node.id to if (threeD) {
                // Centre the box on the origin, turn it (yaw about the vertical, pitch about the
                // horizontal), then a perspective: nearer notes grow and spread.
                val px = (node.x - 0.5f) * world
                val py = (node.y - 0.5f) * world
                val pz = (node.z - 0.5f) * world
                val x1 = px * cos(yaw) + pz * sin(yaw)
                val z1 = -px * sin(yaw) + pz * cos(yaw)
                val y2 = py * cos(pitch) - z1 * sin(pitch)
                val z2 = py * sin(pitch) + z1 * cos(pitch)
                val grow = camera / (camera - z2)
                Placed(Offset(offset.x + x1 * grow * scale, offset.y + y2 * grow * scale), -z2, grow)
            } else {
                Placed(Offset(node.x * world * scale + offset.x, node.y * world * scale + offset.y), 0f, 1f)
            }
        }
        fun radius(node: GraphNode, grow: Float): Float =
            with(density) { (5.dp + 2.dp * sqrt(node.degree.toFloat())).toPx() } * scale.coerceIn(0.6f, 2f) * grow

        // A note selected under the card that opens for it, or off the screen, comes to the
        // middle of what the card leaves in view.
        LaunchedEffect(selected, keepClear, fitRequest, w, h, threeD) { // after a fit, declared before
            val at = selected?.let { place()[it]?.at } ?: return@LaunchedEffect
            val room = h - with(density) { keepClear.toPx() }
            if (room <= 2 * margin) return@LaunchedEffect
            if (at.y < margin || at.y > room - margin || at.x < 0f || at.x > w) {
                offset += Offset((w / 2 - at.x).takeIf { at.x < 0f || at.x > w } ?: 0f, room / 2 - at.y)
            }
        }

        fun fill(node: GraphNode): Color {
            if (heat == null) return colorOf(node)
            val value = heat[node.id] ?: 0f
            if (value <= 0f) return lerp(muted, colors.surface, 0.45f)
            val (low, high) = if (dark) HeatDark else HeatLight
            return lerp(low, high, value)
        }

        val drawing = Modifier.fillMaxSize().let { base ->
            if (layer == null) base else base.drawWithContent {
                layer.record { this@drawWithContent.drawContent() }
                drawLayer(layer)
            }
        }
        Canvas(
            drawing
                .pointerInput(graph, threeD) {
                    detectTransformGestures { centroid, pan, zoom, _ ->
                        if (threeD) {
                            yaw += pan.x * 0.008f
                            pitch = (pitch - pan.y * 0.008f).coerceIn(-1.5f, 1.5f) // screen y points down
                            scale = (scale * zoom).coerceIn(0.1f, 6f)
                        } else {
                            val newScale = (scale * zoom).coerceIn(0.1f, 6f)
                            offset = (offset - centroid) * (newScale / scale) + centroid + pan
                            scale = newScale
                        }
                    }
                }
                .pointerInput(graph, threeD) {
                    detectTapGestures(
                        onTap = { tap ->
                            val placed = place()
                            val hit = graph.nodes.minByOrNull { (placed.getValue(it.id).at - tap).getDistance() }
                            val near = hit != null && placed.getValue(hit.id).let {
                                (it.at - tap).getDistance() < max(radius(hit, it.grow), 24.dp.toPx())
                            }
                            onSelect(if (near) hit!!.id else null)
                        },
                        onDoubleTap = { tap ->
                            val newScale = (scale * 1.8f).coerceAtMost(6f)
                            if (!threeD) offset = (offset - tap) * (newScale / scale) + tap
                            scale = newScale
                        },
                    )
                },
        ) {
            val placed = place()
            drawRect(colors.surface) // a saved picture has the screen's background
            val palette = graph.nodes.filter { it.group != null }
            val taken = mutableListOf<Rect>() // what the titles may not cover: group names, other titles
            // Each group's frontier, as on the desktop: a rounded hull around its notes, washed in
            // its colour, outlined, and named above. The farthest groups first in 3D.
            if (groups && heat == null) {
                val members = mutableMapOf<Int, MutableList<GraphNode>>()
                palette.forEach { node -> (listOf(node.group!!) + node.extra).forEach { members.getOrPut(it) { mutableListOf() } += node } }
                val pad = 34.dp.toPx() * scale.coerceIn(0.6f, 2f)
                members.entries.sortedByDescending { (_, list) -> list.mapNotNull { placed[it.id]?.depth }.average() }.forEach { (g, list) ->
                    val pts = list.mapNotNull { placed[it.id]?.let { p -> p.at to pad * p.grow } }
                    if (pts.isEmpty()) return@forEach
                    val outline = roundedHull(pts)
                    val path = Path().apply {
                        moveTo(outline[0].x, outline[0].y)
                        outline.drop(1).forEach { lineTo(it.x, it.y) }
                        close()
                    }
                    val tint = colorOf(list.first().copy(group = g))
                    drawPath(path, tint.copy(alpha = 0.10f))
                    drawPath(path, tint.copy(alpha = 0.45f), style = Stroke(1.2.dp.toPx()))
                    val name = graph.groups.getOrNull(g) ?: return@forEach
                    val text = groupNames.getOrPut(g) {
                        measurer.measure(
                            name,
                            style = labelStyle.copy(color = colors.onSurfaceVariant, fontWeight = FontWeight.SemiBold),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            constraints = Constraints(maxWidth = 200.dp.roundToPx()),
                        )
                    }
                    val top = outline.minBy { it.y }
                    val cx = (outline.minOf { it.x } + outline.maxOf { it.x }) / 2
                    val left = (cx - text.size.width / 2f).coerceIn(0f, (size.width - text.size.width).coerceAtLeast(0f))
                    val y = top.y - text.size.height - 2.dp.toPx()
                    var box = Rect(left, y, left + text.size.width, y + text.size.height)
                    for (step in 1..2) { // up past a name already there, as the desktop does
                        val clash = taken.firstOrNull { it.overlaps(box) } ?: break
                        box = box.translate(0f, clash.top - 2.dp.toPx() - box.bottom)
                    }
                    // Still covering one, or off the top: the legend names the group; a pile of
                    // names far from their areas named nothing.
                    if (box.top < 0f || taken.any { it.overlaps(box) }) return@forEach
                    taken += box
                    drawText(text, topLeft = box.topLeft)
                }
            }
            // Links first, under the notes; in 3D, the farther ones fainter.
            graph.edges.forEach { edge ->
                val a = byId[edge.src] ?: return@forEach
                val b = byId[edge.dst] ?: return@forEach
                val pa = placed[a.id] ?: return@forEach
                val pb = placed[b.id] ?: return@forEach
                val type = types[edge.type]
                val lit = (selected == null || edge.src == selected || edge.dst == selected) &&
                    (highlight == null || (edge.src in highlight && edge.dst in highlight))
                val fade = if (threeD) (0.35f + 0.65f * ((pa.grow + pb.grow) / 2 - 0.7f).coerceIn(0f, 1f)) else 1f
                val strength = if (edge.implied) 0.3f else 0.75f
                val color = if (lit) (typeColors[edge.type] ?: unknownType).copy(alpha = strength * fade) else dimmed
                val dash = type?.lineStyle?.let { Dashes[it] }
                drawLine(color, pa.at, pb.at, strokeWidth = 1.6.dp.toPx() * scale.coerceIn(0.6f, 1.6f), pathEffect = dash)
                if (type?.directed == true) arrow(pa.at, pb.at, radius(b, pb.grow), color)
            }
            // Notes, the farthest first so the nearer ones cover them.
            graph.nodes.sortedByDescending { placed[it.id]?.depth ?: 0f }.forEach { node ->
                val p = placed[node.id] ?: return@forEach
                val r = radius(node, p.grow)
                if (p.at.x < -r || p.at.y < -r || p.at.x > size.width + r || p.at.y > size.height + r) return@forEach
                val lit = (selected == null || node.id == selected || node.id in neighbours) &&
                    (highlight == null || node.id in highlight)
                val color = fill(node)
                drawCircle(if (lit) color else color.copy(alpha = 0.22f), r, p.at)
                // Overlapping groups: a ring in each further group's colour.
                if (heat == null) node.extra.forEachIndexed { i, g ->
                    val ringed = colorOf(node.copy(group = g))
                    drawCircle(ringed, r + (2.5f + 2.5f * i).dp.toPx(), p.at, style = Stroke(1.5.dp.toPx()))
                }
                if (node.id == selected) drawCircle(colors.primary, r + 4.dp.toPx(), p.at, style = Stroke(2.5.dp.toPx()))
            }
            // Titles as on the desktop: as many as fit without covering one another, the chosen
            // note and its neighbours first, then by links (the nearer first in 3D), at one size
            // on screen; so zooming in shows more. Drawn after every note, so none covers a title.
            val gap = 2.dp.toPx()
            var labelled = 0
            graph.nodes
                .filter { node -> labels || node.id == selected || node.id in neighbours || (highlight != null && node.id in highlight) }
                .sortedWith(
                    compareBy<GraphNode> { node ->
                        when {
                            node.id == selected -> 0
                            node.id in neighbours || (highlight != null && node.id in highlight) -> 1
                            else -> 2
                        }
                    }
                        .thenByDescending { node -> (node.degree + 1) * (placed[node.id]?.grow ?: 1f) },
                )
                .forEach { node ->
                    val focus = node.id == selected || node.id in neighbours || (highlight != null && node.id in highlight)
                    if (selected != null && !focus && scale < 1.4f) return@forEach
                    if (!focus && labelled >= MAX_LABELS) return@forEach
                    val p = placed[node.id] ?: return@forEach
                    if (p.at.x < 0f || p.at.y < 0f || p.at.x > size.width || p.at.y > size.height) return@forEach
                    val text = titles.getOrPut(node.id) {
                        measurer.measure(
                            node.title,
                            style = labelStyle,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            constraints = Constraints(maxWidth = 160.dp.roundToPx()),
                        )
                    }
                    val maxLeft = (size.width - text.size.width).coerceAtLeast(0f)
                    val x = (p.at.x - text.size.width / 2f).coerceIn(0f, maxLeft)
                    val r = radius(node, p.grow) + 3.dp.toPx()
                    fun boxAt(y: Float) = Rect(x - gap, y - gap, x + text.size.width + gap, y + text.size.height + gap)
                    var at = Offset(x, p.at.y + r) // under the note; above it when that is taken
                    var box = boxAt(at.y)
                    if (taken.any { it.overlaps(box) }) {
                        val above = p.at.y - r - text.size.height
                        if (taken.none { it.overlaps(boxAt(above)) }) {
                            at = Offset(x, above)
                            box = boxAt(above)
                        } else if (!focus) {
                            return@forEach
                        }
                    }
                    taken += box
                    labelled++
                    // A halo of the background under the title keeps it legible across the links.
                    drawText(text, color = colors.surface, topLeft = at, drawStyle = Stroke(3.dp.toPx(), join = StrokeJoin.Round))
                    drawText(text, topLeft = at, drawStyle = Fill) // explicit: the stroke above would carry over
                }
        }
    }
}

/** The most titles placed at once, whatever fits: placing them stays quick. */
private const val MAX_LABELS = 200

/** The dashes of each line style, made once: a frame draws hundreds of links. */
private val Dashes: Map<String, PathEffect> by lazy {
    val dashed = PathEffect.dashPathEffect(floatArrayOf(14f, 10f))
    val dashDot = PathEffect.dashPathEffect(floatArrayOf(14f, 6f, 3f, 6f))
    mapOf(
        "dashed" to dashed,
        "long_dash" to dashed,
        "dotted" to PathEffect.dashPathEffect(floatArrayOf(3f, 7f)),
        "dash_dot" to dashDot,
        "dash_dot_dot" to dashDot,
    )
}

private fun Color.luminance(): Float = 0.2126f * red + 0.7152f * green + 0.0722f * blue

private fun DrawScope.arrow(from: Offset, to: Offset, inset: Float, color: Color) {
    val angle = atan2(to.y - from.y, to.x - from.x)
    val tip = Offset(to.x - cos(angle) * inset, to.y - sin(angle) * inset)
    val size = 9.dp.toPx()
    if (hypot(to.x - from.x, to.y - from.y) < inset + size) return
    val path = Path().apply {
        moveTo(tip.x, tip.y)
        lineTo(tip.x - size * cos(angle - 0.45f), tip.y - size * sin(angle - 0.45f))
        lineTo(tip.x - size * cos(angle + 0.45f), tip.y - size * sin(angle + 0.45f))
        close()
    }
    drawPath(path, color)
}

/**
 * The convex hull of circles (centre, radius): each circle sampled around its rim, then the hull
 * of the samples. A rounded region around a group's notes. Only the circles that can reach the
 * outline are sampled: those at the corners of the centres' hull, and any larger than the smallest
 * of those (in 3D the nearer notes are larger).
 */
private fun roundedHull(circles: List<Pair<Offset, Float>>): List<Offset> {
    val corners = convexHull(circles.map { it.first }).toHashSet()
    val smallest = circles.filter { it.first in corners }.minOfOrNull { it.second } ?: 0f
    val reaching = circles.filter { it.first in corners || it.second > smallest }
    return convexHull(
        reaching.flatMap { (c, r) ->
            (0 until 32).map { k -> val a = k * (Math.PI.toFloat() / 16); Offset(c.x + r * cos(a), c.y + r * sin(a)) }
        },
    )
}

/** Andrew's monotone chain. */
private fun convexHull(points: List<Offset>): List<Offset> {
    val sorted = points.sortedWith(compareBy({ it.x }, { it.y }))
    fun cross(o: Offset, a: Offset, b: Offset) = (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)
    val lower = mutableListOf<Offset>()
    for (p in sorted) {
        while (lower.size >= 2 && cross(lower[lower.size - 2], lower.last(), p) <= 0) lower.removeAt(lower.size - 1)
        lower += p
    }
    val upper = mutableListOf<Offset>()
    for (p in sorted.asReversed()) {
        while (upper.size >= 2 && cross(upper[upper.size - 2], upper.last(), p) <= 0) upper.removeAt(upper.size - 1)
        upper += p
    }
    return lower.dropLast(1) + upper.dropLast(1)
}
