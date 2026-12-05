package com.dutrairs.zettelapp.ui.graph

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.CenterFocusStrong
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.OpenInFull
import androidx.compose.material.icons.outlined.ZoomOutMap
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.InputChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Fill
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.GraphData
import com.dutrairs.zettelapp.core.GraphNode
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.TagLabel
import com.dutrairs.zettelapp.ui.components.tagColor
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import com.dutrairs.zettelapp.ui.theme.parseColor
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GraphScreen(vm: AppViewModel, twoPane: Boolean) {
    var data by remember { mutableStateOf<GraphData?>(null) }
    var depth by remember { mutableIntStateOf(2) }
    var selected by remember { mutableStateOf<String?>(null) }
    var fitRequest by remember { mutableIntStateOf(0) }
    val center = vm.graphCenter
    LaunchedEffect(center, depth, vm.generation) {
        data = try {
            Core.call("graph", "center" to (center ?: ""), "depth" to depth)
        } catch (e: CoreException) {
            vm.say(e.message ?: ""); GraphData()
        }
        selected = center
        fitRequest++
    }
    val graph = data
    val centerTitle = graph?.nodes?.firstOrNull { it.id == center }?.title
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(tr("Graph"))
                        if (graph != null) {
                            Text(
                                trn("{n} note", "{n} notes", graph.nodes.size) + " · " + trn("{n} link", "{n} links", graph.edges.size),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                },
                actions = {
                    IconButton(onClick = { fitRequest++ }) { Icon(Icons.Outlined.ZoomOutMap, tr("Fit to screen")) }
                },
            )
        },
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            if (center != null) {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    InputChip(
                        selected = true,
                        onClick = { vm.graphCenter = null },
                        label = { Text(tr("Around “{title}”", "title" to (centerTitle ?: "…")), maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        trailingIcon = { Icon(Icons.Filled.Close, tr("Show the whole graph"), Modifier.size(18.dp)) },
                        modifier = Modifier.weight(1f, fill = false),
                    )
                    (1..3).forEach { d ->
                        FilterChip(selected = depth == d, onClick = { depth = d }, label = { Text(trn("{n} step", "{n} steps", d)) })
                    }
                }
            }
            Box(Modifier.fillMaxSize()) {
                when {
                    graph == null -> Loading()
                    graph.nodes.isEmpty() -> EmptyState(Icons.Outlined.Hub, tr("Nothing to show yet"), tr("Notes appear here once you write them, and links join them."))
                    else -> GraphCanvas(graph, selected, fitRequest, onSelect = { selected = it })
                }
                val node = graph?.nodes?.firstOrNull { it.id == selected }
                if (node != null) {
                    SelectedCard(
                        node = node,
                        neighbours = graph.edges.count { it.src == node.id || it.dst == node.id },
                        isCenter = node.id == center,
                        onOpen = { vm.openNote(node.id, twoPane) },
                        onCenter = { vm.graphCenter = node.id },
                        onClose = { selected = null },
                        modifier = Modifier.align(Alignment.BottomCenter).padding(16.dp).widthIn(max = 560.dp).fillMaxWidth(),
                    )
                }
            }
        }
    }
}

@Composable
private fun SelectedCard(
    node: GraphNode,
    neighbours: Int,
    isCenter: Boolean,
    onOpen: () -> Unit,
    onCenter: () -> Unit,
    onClose: () -> Unit,
    modifier: Modifier,
) {
    ElevatedCard(modifier, shape = RoundedCornerShape(24.dp)) {
        Column(Modifier.padding(start = 20.dp, end = 8.dp, top = 8.dp, bottom = 16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(node.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                IconButton(onClick = onClose) { Icon(Icons.Filled.Close, tr("Close")) }
            }
            Text(
                trn("{n} link", "{n} links", neighbours),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (node.tags.isNotEmpty()) {
                Row(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    node.tags.take(4).forEach { TagLabel(it) }
                }
            }
            Row(Modifier.padding(top = 12.dp, end = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onOpen) {
                    Icon(Icons.Outlined.OpenInFull, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(tr("Open"))
                }
                if (!isCenter) {
                    OutlinedButton(onClick = onCenter) {
                        Icon(Icons.Outlined.CenterFocusStrong, null, Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text(tr("Centre here"))
                    }
                }
            }
        }
    }
}

@Composable
private fun GraphCanvas(graph: GraphData, selected: String?, fitRequest: Int, onSelect: (String?) -> Unit) {
    val density = LocalDensity.current
    val colors = MaterialTheme.colorScheme
    val measurer = rememberTextMeasurer()
    val labelStyle = MaterialTheme.typography.labelSmall.copy(color = colors.onSurface, fontSize = 11.sp)
    val types = remember(graph) { graph.types.associateBy { it.id } }
    val byId = remember(graph) { graph.nodes.associateBy { it.id } }
    val neighbours = remember(graph, selected) {
        if (selected == null) emptySet() else graph.edges.flatMap {
            when (selected) { it.src -> listOf(it.dst); it.dst -> listOf(it.src); else -> emptyList() }
        }.toSet()
    }
    // The layout's unit square becomes a world big enough for the notes to breathe.
    val world = remember(graph) { with(density) { (300.dp + 60.dp * sqrt(graph.nodes.size.toFloat())).toPx() } }
    val nodeColors = graph.nodes.associate { it.id to (it.tags.firstOrNull()?.let { t -> tagColor(t) } ?: colors.outline) }
    var scale by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    val dimmed = colors.onSurface.copy(alpha = 0.12f)

    BoxWithConstraints(Modifier.fillMaxSize()) {
        val w = constraints.maxWidth.toFloat()
        val h = constraints.maxHeight.toFloat()
        LaunchedEffect(fitRequest, w, h) {
            val xs = graph.nodes.map { it.x * world }
            val ys = graph.nodes.map { it.y * world }
            val spanX = (xs.maxOrNull() ?: 0f) - (xs.minOrNull() ?: 0f)
            val spanY = (ys.maxOrNull() ?: 0f) - (ys.minOrNull() ?: 0f)
            val margin = with(density) { 48.dp.toPx() }
            scale = min((w - 2 * margin) / max(spanX, 1f), (h - 2 * margin) / max(spanY, 1f)).coerceIn(0.2f, 2.5f)
            val cx = ((xs.maxOrNull() ?: 0f) + (xs.minOrNull() ?: 0f)) / 2
            val cy = ((ys.maxOrNull() ?: 0f) + (ys.minOrNull() ?: 0f)) / 2
            offset = Offset(w / 2 - cx * scale, h / 2 - cy * scale)
        }
        fun radius(node: GraphNode): Float = with(density) { (5.dp + 2.dp * sqrt(node.degree.toFloat())).toPx() }
        fun screen(node: GraphNode) = Offset(node.x * world * scale + offset.x, node.y * world * scale + offset.y)

        Canvas(
            Modifier.fillMaxSize()
                .pointerInput(graph) {
                    detectTransformGestures { centroid, pan, zoom, _ ->
                        val newScale = (scale * zoom).coerceIn(0.1f, 6f)
                        val factor = newScale / scale
                        offset = (offset - centroid) * factor + centroid + pan
                        scale = newScale
                    }
                }
                .pointerInput(graph) {
                    detectTapGestures(
                        onTap = { tap ->
                            val hit = graph.nodes.minByOrNull { (screen(it) - tap).getDistance() }
                            val near = hit != null && (screen(hit) - tap).getDistance() < max(radius(hit) * max(scale, 1f), 24.dp.toPx())
                            onSelect(if (near) hit!!.id else null)
                        },
                        onDoubleTap = { tap ->
                            val factor = 1.8f
                            val newScale = (scale * factor).coerceAtMost(6f)
                            offset = (offset - tap) * (newScale / scale) + tap
                            scale = newScale
                        },
                    )
                },
        ) {
            // Links first, under the notes.
            graph.edges.forEach { edge ->
                val a = byId[edge.src] ?: return@forEach
                val b = byId[edge.dst] ?: return@forEach
                val type = types[edge.type]
                val lit = selected == null || edge.src == selected || edge.dst == selected
                val color = if (lit) parseColor(type?.color ?: "#898781").copy(alpha = 0.75f) else dimmed
                val p1 = screen(a)
                val p2 = screen(b)
                val dash = when (type?.lineStyle) {
                    "dashed", "long_dash" -> PathEffect.dashPathEffect(floatArrayOf(14f, 10f))
                    "dotted" -> PathEffect.dashPathEffect(floatArrayOf(3f, 7f))
                    "dash_dot", "dash_dot_dot" -> PathEffect.dashPathEffect(floatArrayOf(14f, 6f, 3f, 6f))
                    else -> null
                }
                drawLine(color, p1, p2, strokeWidth = 1.6.dp.toPx() * scale.coerceIn(0.6f, 1.6f), pathEffect = dash)
                if (type?.directed == true) arrow(p1, p2, radius(b) * scale.coerceIn(0.6f, 2f), color)
            }
            graph.nodes.forEach { node ->
                val lit = selected == null || node.id == selected || node.id in neighbours
                val c = screen(node)
                val r = radius(node) * scale.coerceIn(0.6f, 2f)
                if (c.x < -r || c.y < -r || c.x > size.width + r || c.y > size.height + r) return@forEach
                val fill = nodeColors[node.id] ?: colors.outline
                drawCircle(if (lit) fill else fill.copy(alpha = 0.25f), r, c)
                if (node.id == selected) {
                    drawCircle(colors.primary, r + 4.dp.toPx(), c, style = Stroke(2.5.dp.toPx()))
                }
            }
            // Titles where they can be read: zoomed in, or the chosen note and its neighbours.
            graph.nodes.forEach { node ->
                val focus = node.id == selected || node.id in neighbours
                if (!(scale > 0.9f || focus || graph.nodes.size <= 25)) return@forEach
                if (selected != null && !focus && scale < 1.4f) return@forEach
                val c = screen(node)
                if (c.x < -200 || c.y < -50 || c.x > size.width + 200 || c.y > size.height + 50) return@forEach
                val layout = measurer.measure(
                    node.title,
                    style = labelStyle,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    constraints = Constraints(maxWidth = 160.dp.roundToPx()),
                )
                val r = radius(node) * scale.coerceIn(0.6f, 2f)
                val at = Offset(c.x - layout.size.width / 2f, c.y + r + 3.dp.toPx())
                // A halo of the background under the title keeps it legible across the edges.
                drawText(layout, color = colors.surface, topLeft = at, drawStyle = Stroke(3.dp.toPx(), join = StrokeJoin.Round))
                drawText(layout, topLeft = at, drawStyle = Fill) // explicit: the stroke above would carry over
            }
        }
    }
}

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
