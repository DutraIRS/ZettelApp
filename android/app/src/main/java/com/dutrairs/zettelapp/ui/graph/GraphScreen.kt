package com.dutrairs.zettelapp.ui.graph

import android.content.Context
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.CenterFocusStrong
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.IosShare
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.OpenInFull
import androidx.compose.material.icons.outlined.PlayArrow
import androidx.compose.material.icons.outlined.Quiz
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Stop
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.ZoomOutMap
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.InputChip
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.ExportRequest
import com.dutrairs.zettelapp.core.GraphData
import com.dutrairs.zettelapp.core.GraphNode
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.GraphPrefs
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.BottomBarRoom
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.LocalDockedButton
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.SliderTitle
import com.dutrairs.zettelapp.ui.components.TagLabel
import com.dutrairs.zettelapp.ui.notes.SectionLabel
import com.dutrairs.zettelapp.ui.settings.ExportDialog
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** A group's colour from the palette, or the outline's for a note in none. */
@Composable
fun groupColors(): (GraphNode) -> Color {
    val palette = LocalZettelColors.current.groups
    val none = MaterialTheme.colorScheme.outline
    return { node -> node.group?.let { palette[it % palette.size] } ?: none }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GraphScreen(vm: AppViewModel, twoPane: Boolean) {
    val prefs = vm.graphPrefs
    var data by remember { mutableStateOf<GraphData?>(null) }
    var depth by remember { mutableIntStateOf(2) }
    var selected by vm::graphSelected
    var cardHeight by remember { mutableIntStateOf(0) } // the selected note's card, which the drawing keeps it clear of
    var fitRequest by remember { mutableIntStateOf(0) }
    var relayout by remember { mutableIntStateOf(0) }
    var relaidOut by remember { mutableIntStateOf(0) }
    var options by remember { mutableStateOf(false) }
    var finding by remember { mutableStateOf(false) }
    var query by remember { mutableStateOf("") }
    var legendGroup by remember { mutableStateOf<Int?>(null) }
    var frames by remember { mutableStateOf<List<Map<String, Float>>>(emptyList()) }
    var diffusionFrom by remember { mutableStateOf<String?>(null) }
    // Export with linked notes: the note it starts from, then the format chosen, waiting for the file.
    var exportFrom by remember { mutableStateOf<String?>(null) }
    var exporting by remember { mutableStateOf<ExportRequest?>(null) }
    val exporter = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val request = exporting
        exporting = null
        if (uri != null && request != null) vm.exportVault(request, uri)
    }
    var step by remember { mutableIntStateOf(0) }
    val center = vm.graphCenter
    val layer = rememberGraphicsLayer()
    val scope = rememberCoroutineScope()
    val context = LocalContext.current

    LaunchedEffect(center, depth, vm.generation, prefs, relayout) {
        frames = emptyList()
        diffusionFrom = null
        data = try {
            if (relayout > relaidOut) { // once for each Recompute layout, not on every change after it
                Core.call<Ok>("relayout")
                relaidOut = relayout
            }
            Core.call(
                "graph",
                "center" to (center ?: ""), "depth" to depth,
                "hidden_types" to prefs.hiddenTypes, "hidden_tags" to prefs.hiddenTags, "any_tag" to prefs.anyTag,
                "ungrouped_tags" to prefs.ungroupedTags, "color_by" to prefs.colorBy, "k" to prefs.k,
                "overlap" to prefs.overlap, "group" to prefs.group, "dims" to prefs.dims, "implied" to prefs.implied,
            )
        } catch (e: CoreException) {
            vm.say(e.message ?: ""); GraphData()
        }
        if (data?.nodes?.none { it.id == selected } == true) selected = null
        fitRequest++
    }
    // A diffusion loops through its frames, one step every 700 ms.
    LaunchedEffect(frames) {
        step = 0
        while (frames.isNotEmpty()) {
            delay(700)
            step++
        }
    }
    val graph = data
    val matches = remember(graph, query, finding) {
        if (!finding || query.isBlank() || graph == null) null
        else graph.nodes.filter { it.title.contains(query.trim(), ignoreCase = true) }.map { it.id }.toSet()
    }
    val highlight = matches ?: legendGroup?.let { g -> graph?.nodes?.filter { it.group == g || g in it.extra }?.map { it.id }?.toSet() }
    val heat = frames.takeIf { it.isNotEmpty() }?.let { it[step % it.size] }
    val centerTitle = graph?.nodes?.firstOrNull { it.id == center }?.title

    fun startDiffusion(source: String) {
        val shown = graph?.nodes?.map { it.id } ?: return
        vm.launchCore {
            frames = Core.call("diffusion", "source" to source, "ids" to shown, "measure" to prefs.measure, "hidden_types" to prefs.hiddenTypes)
            diffusionFrom = source
        }
    }

    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            if (finding) {
                FindBar(query, onQuery = { query = it }, onDone = {
                    matches?.firstOrNull()?.let { selected = it }
                }, onClose = { finding = false; query = "" })
            } else {
                GraphTopBar(
                    graph = graph,
                    prefs = prefs,
                    onFind = { finding = true },
                    onDims = { vm.updateGraph { copy(dims = if (dims == 3) 2 else 3) } },
                    onOptions = { options = true },
                    onFit = { fitRequest++ },
                    onRelayout = { relayout++ },
                    onSpin = { vm.updateGraph { copy(spin = !spin) } },
                    onSave = { scope.launch { shareImage(context, layer) } },
                )
            }
        },
        bottomBar = { BottomBarRoom() },
    ) { padding ->
        // The drawing runs on behind a phone's bar; what sits on it keeps clear of the bar.
        val barRoom = padding.calculateBottomPadding()
        Column(Modifier.padding(top = padding.calculateTopPadding()).fillMaxSize()) {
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
            val from = diffusionFrom
            if (from != null && heat != null) {
                DiffusionLegend(graph?.nodes?.firstOrNull { it.id == from }?.title ?: "", onStop = { frames = emptyList(); diffusionFrom = null })
            } else if (graph != null && graph.groups.isNotEmpty() && prefs.colorBy != "none") {
                Legend(graph.groups, legendGroup, onPick = { legendGroup = if (legendGroup == it) null else it })
            }
            Box(Modifier.fillMaxSize()) {
                when {
                    graph == null -> Loading(Modifier.padding(bottom = barRoom))
                    graph.nodes.isEmpty() -> EmptyState(
                        Icons.Outlined.Hub,
                        tr("Nothing to show yet"),
                        tr("Notes appear here once you write them, and links join them."),
                        Modifier.padding(bottom = barRoom),
                    )
                    else -> GraphCanvas(
                        graph, selected, fitRequest, onSelect = { selected = it }, colorOf = groupColors(),
                        labels = prefs.labels, groups = prefs.group && prefs.colorBy != "none", heat = heat,
                        highlight = highlight, spin = prefs.spin, layer = layer, bottomInset = barRoom,
                        keepClear = if (selected == null) 0.dp else with(LocalDensity.current) { cardHeight.toDp() } + 32.dp + LocalDockedButton.current,
                    )
                }
                val node = graph?.nodes?.firstOrNull { it.id == selected }
                if (node != null) {
                    SelectedCard(
                        node = node,
                        neighbours = graph.ownEdges.count { it.src == node.id || it.dst == node.id },
                        isCenter = node.id == center,
                        diffusing = diffusionFrom == node.id,
                        onOpen = { vm.openNote(node.id, twoPane) },
                        onCenter = { vm.graphCenter = node.id },
                        onDiffusion = { if (diffusionFrom == node.id) { frames = emptyList(); diffusionFrom = null } else startDiffusion(node.id) },
                        onQuiz = { vm.push(Route.Quiz("auto", around = node.id)) },
                        onExport = { exportFrom = node.id },
                        onClose = { selected = null },
                        modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = barRoom + LocalDockedButton.current)
                            .padding(16.dp).widthIn(max = 560.dp).fillMaxWidth().onSizeChanged { cardHeight = it.height },
                    )
                }
            }
        }
    }
    if (options && graph != null) {
        ModalBottomSheet(onDismissRequest = { options = false }) {
            GraphOptions(vm, graph)
        }
    }
    exportFrom?.let { from ->
        ExportDialog(vm, onDismiss = { exportFrom = null }, around = from, startScope = "subgraph") { request, name ->
            exporting = request
            exporter.launch(name)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GraphTopBar(
    graph: GraphData?,
    prefs: GraphPrefs,
    onFind: () -> Unit,
    onDims: () -> Unit,
    onOptions: () -> Unit,
    onFit: () -> Unit,
    onRelayout: () -> Unit,
    onSpin: () -> Unit,
    onSave: () -> Unit,
) {
    var menu by remember { mutableStateOf(false) }
    TopAppBar(
        title = {
            Column {
                Text(tr("Graph"))
                if (graph != null) {
                    Text(
                        // Each count stays whole: a narrow bar breaks the line between them.
                        trn("{n} note", "{n} notes", graph.nodes.size).replace(' ', '\u00A0') + " · " +
                            trn("{n} link", "{n} links", graph.ownEdges.size).replace(' ', '\u00A0'),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        },
        actions = {
            IconButton(onClick = onFind) { Icon(Icons.Outlined.Search, tr("Find in graph")) }
            // Both choices in sight, the current one filled: a single cube icon didn't say which view it gives.
            SingleChoiceSegmentedButtonRow(Modifier.padding(horizontal = 4.dp)) {
                listOf(2 to tr("2D view"), 3 to tr("3D view")).forEachIndexed { i, (dims, name) ->
                    SegmentedButton(
                        selected = prefs.dims == dims,
                        onClick = { if (prefs.dims != dims) onDims() },
                        shape = SegmentedButtonDefaults.itemShape(i, 2),
                        icon = {},
                        modifier = Modifier.semantics { contentDescription = name },
                    ) { Text("${dims}D") }
                }
            }
            IconButton(onClick = onOptions) { Icon(Icons.Outlined.Tune, tr("Options")) }
            Box {
                IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, tr("More")) }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(text = { Text(tr("Fit to window")) }, leadingIcon = { Icon(Icons.Outlined.ZoomOutMap, null) }, onClick = { menu = false; onFit() })
                    DropdownMenuItem(text = { Text(tr("Recompute layout")) }, leadingIcon = { Icon(Icons.Outlined.Hub, null) }, onClick = { menu = false; onRelayout() })
                    if (prefs.dims == 3) {
                        DropdownMenuItem(
                            text = { Text(tr("Rotate automatically (3D)")) },
                            leadingIcon = { Checkbox(checked = prefs.spin, onCheckedChange = null) },
                            onClick = { menu = false; onSpin() },
                        )
                    }
                    DropdownMenuItem(text = { Text(tr("Save as image…")) }, leadingIcon = { Icon(Icons.Outlined.Image, null) }, onClick = { menu = false; onSave() })
                }
            }
        },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FindBar(query: String, onQuery: (String) -> Unit, onDone: () -> Unit, onClose: () -> Unit) {
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { focus.requestFocus() } // opening Find means typing next
    TopAppBar(
        navigationIcon = { IconButton(onClick = onClose) { Icon(Icons.AutoMirrored.Filled.ArrowBack, tr("Close")) } },
        title = {
            TextField(
                value = query,
                onValueChange = onQuery,
                placeholder = { Text(tr("Find in graph")) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { onDone() }),
                modifier = Modifier.fillMaxWidth().focusRequester(focus),
            )
        },
    )
}

/** The groups' colours and names; tapping one shows its notes and dims the rest. */
@Composable
private fun Legend(groups: List<String>, picked: Int?, onPick: (Int) -> Unit) {
    val palette = LocalZettelColors.current.groups
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        groups.forEachIndexed { i, name ->
            FilterChip(
                selected = picked == i,
                onClick = { onPick(i) },
                label = { Text(name, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.widthIn(max = 180.dp)) },
                leadingIcon = { Box(Modifier.size(10.dp).background(palette[i % palette.size], CircleShape)) },
            )
        }
    }
}

@Composable
private fun DiffusionLegend(title: String, onStop: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(tr("Diffusion from “{title}”", "title" to title), style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(tr("Not reached yet"), style = MaterialTheme.typography.labelSmall)
                Box(Modifier.width(80.dp).height(8.dp).background(androidx.compose.ui.graphics.Brush.horizontalGradient(listOf(Color(0xFFFED976), Color(0xFFB30018))), RoundedCornerShape(4.dp)))
                Text(tr("The most influence"), style = MaterialTheme.typography.labelSmall)
            }
        }
        AssistChip(onClick = onStop, label = { Text(tr("Stop")) }, leadingIcon = { Icon(Icons.Outlined.Stop, null) })
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SelectedCard(
    node: GraphNode,
    neighbours: Int,
    isCenter: Boolean,
    diffusing: Boolean,
    onOpen: () -> Unit,
    onCenter: () -> Unit,
    onDiffusion: () -> Unit,
    onQuiz: () -> Unit,
    onExport: () -> Unit,
    onClose: () -> Unit,
    modifier: Modifier,
) {
    ElevatedCard(modifier, shape = RoundedCornerShape(24.dp)) {
        Column(Modifier.padding(start = 20.dp, end = 8.dp, top = 8.dp, bottom = 16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(node.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                IconButton(onClick = onClose) { Icon(Icons.Filled.Close, tr("Close")) }
            }
            Text(trn("{n} link", "{n} links", neighbours), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (node.tags.isNotEmpty()) {
                Row(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    node.tags.take(4).forEach { TagLabel(it) }
                }
            }
            FlowRow(Modifier.padding(top = 12.dp, end = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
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
                OutlinedButton(onClick = onDiffusion) {
                    Icon(if (diffusing) Icons.Outlined.Stop else Icons.Outlined.PlayArrow, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(if (diffusing) tr("Stop") else tr("Diffusion"))
                }
                // The desktop's node menu.
                OutlinedButton(onClick = onQuiz) {
                    Icon(Icons.Outlined.Quiz, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(tr("Quiz on this neighbourhood"))
                }
                OutlinedButton(onClick = onExport) {
                    Icon(Icons.Outlined.IosShare, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(tr("Export with linked notes…"))
                }
            }
        }
    }
}

/** The graph's options, as the desktop's graph page has them: colours, groups, labels, filters, diffusion. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun GraphOptions(vm: AppViewModel, graph: GraphData) {
    val prefs = vm.graphPrefs
    Column(Modifier.verticalScroll(rememberScrollState()).padding(bottom = 32.dp)) {
        SectionLabel(tr("Colour by"))
        FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("tag" to tr("Tags"), "kmeans" to tr("Clusters: k-means"), "hierarchical" to tr("Clusters: hierarchical"), "none" to tr("Nothing"))
                .forEach { (id, label) ->
                    FilterChip(selected = prefs.colorBy == id, onClick = { vm.updateGraph { copy(colorBy = id) } }, label = { Text(label) })
                }
        }
        if (graph.quality.isNotBlank()) {
            Text(
                graph.quality,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
        }
        if (prefs.colorBy == "kmeans" || prefs.colorBy == "hierarchical") {
            var k by remember(prefs.k) { mutableStateOf(prefs.k.toFloat()) }
            ListItem(
                headlineContent = { SliderTitle(tr("Clusters"), if (k.toInt() == 0) tr("Auto k") else "${k.toInt()}") },
                supportingContent = {
                    Slider(
                        value = k,
                        onValueChange = { k = it },
                        onValueChangeFinished = { vm.updateGraph { copy(k = k.toInt()) } },
                        valueRange = 0f..12f,
                        steps = 11,
                        // The number on the title line says where it is; twelve dots only add noise.
                        colors = SliderDefaults.colors(activeTickColor = Color.Transparent, inactiveTickColor = Color.Transparent),
                    )
                },
                colors = SheetRow,
            )
        }
        if (prefs.colorBy != "none") {
            OptionSwitch(tr("Overlapping groups"), null, prefs.overlap) { vm.updateGraph { copy(overlap = it) } }
            OptionSwitch(tr("Group"), tr("Pull notes of the same group together and shade each group's area"), prefs.group) { vm.updateGraph { copy(group = it) } }
        }
        OptionSwitch(tr("Labels"), null, prefs.labels) { vm.updateGraph { copy(labels = it) } }

        SectionLabel(tr("Link types"))
        FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            graph.types.forEach { type ->
                val shown = type.id !in prefs.hiddenTypes
                FilterChip(
                    selected = shown,
                    onClick = { vm.updateGraph { copy(hiddenTypes = if (shown) hiddenTypes + type.id else hiddenTypes - type.id) } },
                    label = { Text(type.label) },
                    leadingIcon = { Box(Modifier.size(10.dp).background(com.dutrairs.zettelapp.ui.theme.parseColor(type.color), CircleShape)) },
                )
            }
        }

        if (graph.types.any { it.transitive }) {
            OptionSwitch(
                tr("Show implied links"),
                tr("Draw the links that follow from those of a transitive type, fainter than the rest"),
                prefs.implied,
            ) { vm.updateGraph { copy(implied = it) } }
        }

        SectionLabel(tr("Tags"))
        OptionSwitch(tr("Hide a note when any of its tags is hidden"), null, prefs.anyTag) { vm.updateGraph { copy(anyTag = it) } }
        vm.tags.forEach { t ->
            val shown = t.tag !in prefs.hiddenTags
            val grouped = t.tag !in prefs.ungroupedTags
            ListItem(
                headlineContent = { Text("#${t.tag}") },
                leadingContent = {
                    Checkbox(checked = shown, onCheckedChange = { on ->
                        vm.updateGraph { copy(hiddenTags = if (on) hiddenTags - t.tag else hiddenTags + t.tag) }
                    })
                },
                colors = SheetRow,
                trailingContent = {
                    FilterChip(
                        selected = grouped,
                        onClick = { vm.updateGraph { copy(ungroupedTags = if (grouped) ungroupedTags + t.tag else ungroupedTags - t.tag) } },
                        label = { Text(tr("Group")) },
                    )
                },
            )
        }

        SectionLabel(tr("Diffusion"))
        FlowRow(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("distance" to tr("By link distance"), "similarity" to tr("By links weighted by similarity")).forEach { (id, label) ->
                FilterChip(selected = prefs.measure == id, onClick = { vm.updateGraph { copy(measure = id) } }, label = { Text(label) })
            }
        }
    }
}

/** Rows on the sheet's own colour, not the list's. */
private val SheetRow
    @Composable get() = ListItemDefaults.colors(containerColor = Color.Transparent)

@Composable
private fun OptionSwitch(title: String, detail: String?, checked: Boolean, onChange: (Boolean) -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = detail?.let { { Text(it) } },
        trailingContent = { Switch(checked = checked, onCheckedChange = onChange) },
        colors = SheetRow,
    )
}

/** The graph as drawn, as a PNG offered to the share sheet (Save as image…). */
private suspend fun shareImage(context: Context, layer: GraphicsLayer) {
    val bitmap = layer.toImageBitmap().asAndroidBitmap()
    val file = withContext(Dispatchers.IO) {
        val folder = File(context.cacheDir, "graph-images").apply { mkdirs() }
        File(folder, "graph.png").also { out -> out.outputStream().use { bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) } }
    }
    val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "image/png"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(Intent.createChooser(send, tr("Save as image…")))
}
