package com.dutrairs.zettelapp.ui.insights

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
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
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.TableRows
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconToggleButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Insights
import com.dutrairs.zettelapp.core.NetworkInsights
import com.dutrairs.zettelapp.core.NoteShare
import com.dutrairs.zettelapp.core.Topic
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.ui.components.BottomBarRoom
import com.dutrairs.zettelapp.ui.components.LocalDockedButton
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.tagColor
import com.dutrairs.zettelapp.ui.theme.parseColor
import java.text.NumberFormat
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale

/** The same figures as a chart's, for Show as table: column headings, then the rows. */
private class Table(val headers: List<String>, val rows: List<List<String>>)

private fun uiLocale(): Locale =
    if (Tr.language == "en") Locale.getDefault() else Locale.forLanguageTag(Tr.language.replace('_', '-'))

private fun share(value: Double) = String.format(uiLocale(), "%.1f%%", value * 100)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InsightsScreen(vm: AppViewModel, twoPane: Boolean) {
    var data by remember { mutableStateOf<Insights?>(null) }
    // Clustering and the network measures take longer: they arrive after the counts.
    var topics by remember { mutableStateOf<List<Topic>?>(null) }
    var network by remember { mutableStateOf<NetworkInsights?>(null) }
    LaunchedEffect(vm.generation) {
        data = try { Core.call("insights") } catch (e: CoreException) { vm.say(e.message ?: ""); null }
        network = runCatching { Core.call<NetworkInsights>("insights_network") }.getOrNull()
        topics = runCatching { Core.call<List<Topic>>("insights_topics") }.getOrNull()
    }
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = { TopAppBar(title = { Text(tr("Insights")) }) },
        bottomBar = { BottomBarRoom() },
    ) { padding ->
        val d = data
        if (d == null) {
            Loading(Modifier.padding(padding))
            return@Scaffold
        }
        // The page runs on behind a phone's bar and scrolls clear of it and of its button.
        val end = padding.calculateBottomPadding() + LocalDockedButton.current
        Column(
            Modifier.padding(top = padding.calculateTopPadding()).fillMaxSize().verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp).padding(bottom = end),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(Modifier.widthIn(max = 840.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Overview(d, twoPane)
                Charts(vm, d, topics, twoPane)
                network?.let { Network(vm, it, twoPane) }
                Spacer(Modifier.height(24.dp))
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Overview(d: Insights, twoPane: Boolean) {
    val numbers = NumberFormat.getIntegerInstance()
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        maxItemsInEachRow = if (twoPane) 4 else 2,
    ) {
        val tiles = listOf(
            tr("Notes") to d.notes,
            tr("Links") to d.links,
            tr("Tags") to d.tags,
            tr("Words") to d.words,
            tr("Unlinked notes") to d.unlinked,
            tr("Flashcards") to d.cards,
            tr("Due today") to d.due,
            tr("Links per note") to -1,
        )
        tiles.forEach { (label, value) ->
            val shown = if (value >= 0) numbers.format(value) else
                String.format(Locale.getDefault(), "%.1f", if (d.notes > 0) 2.0 * d.links / d.notes else 0.0)
            StatTile(label, shown, modifier = Modifier.weight(1f))
        }
    }
}

@Composable
private fun Charts(vm: AppViewModel, d: Insights, topics: List<Topic>?, twoPane: Boolean) {
    val locale = uiLocale()
    val monthName = DateTimeFormatter.ofPattern("LLLL yyyy", locale)
    val monthTable = Table(
        listOf(tr("Month"), tr("Notes")),
        d.months.map { m -> listOf(runCatching { YearMonth.parse(m.month).format(monthName) }.getOrDefault(m.month), "${m.count}") },
    )
    ChartCard(tr("Notes written each month"), table = monthTable) {
        ColumnBars(d.months.map { m ->
            runCatching { YearMonth.parse(m.month).month.getDisplayName(TextStyle.NARROW_STANDALONE, locale) }.getOrDefault("") to m.count
        })
    }
    if (d.topTags.isNotEmpty()) {
        ChartCard(tr("Most used tags"), table = Table(listOf(tr("Tag"), tr("Notes")), d.topTags.map { listOf("#${it.tag}", "${it.count}") })) {
            val max = d.topTags.maxOf { it.count }
            d.topTags.forEach { t -> BarRow("#${t.tag}", t.count, max, tagColor(t.tag)) }
        }
    }
    if (d.linksByType.isNotEmpty()) {
        ChartCard(tr("Links by type"), table = Table(listOf(tr("Link type"), tr("Links")), d.linksByType.map { listOf(it.label, "${it.count}") })) {
            val max = d.linksByType.maxOf { it.count }
            d.linksByType.forEach { t -> BarRow(t.label, t.count, max, parseColor(t.color)) }
        }
    }
    if (d.hubs.isNotEmpty()) {
        ChartCard(tr("Hubs: the most linked notes")) {
            d.hubs.forEach { hub -> NoteLine(hub.title, hub.count.toString()) { vm.openNote(hub.id, twoPane) } }
        }
    }
    if (!topics.isNullOrEmpty()) {
        ChartCard(
            tr("Topics (k-means clusters)"),
            subtitle = tr("Notes grouped by meaning (LSA embeddings); k chosen by silhouette score"),
            table = Table(listOf(tr("Cluster"), tr("Notes")), topics.map { listOf(it.label, "${it.count}") }),
        ) {
            val max = topics.maxOf { it.count }
            topics.forEach { t -> BarRow(t.label, t.count, max, MaterialTheme.colorScheme.tertiary, labelWidth = 180) }
        }
    }
    if (d.orphans.isNotEmpty()) {
        ChartCard(tr("Waiting for a link"), subtitle = tr("Notes with no links yet. A note joins your thinking when it links to another.")) {
            d.orphans.forEach { note -> NoteLine(note.title, "") { vm.openNote(note.id, twoPane) } }
            val more = d.unlinked - d.orphans.size
            if (more > 0) {
                Text(
                    trn("and {n} more", "and {n} more", more),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

/** The desktop's Network section: how links are spread, and which notes hold the graph together. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Network(vm: AppViewModel, n: NetworkInsights, twoPane: Boolean) {
    Text(tr("Network"), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(top = 12.dp))
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        maxItemsInEachRow = if (twoPane) 3 else 2,
    ) {
        val percent = NumberFormat.getPercentInstance(uiLocale())
        StatTile(
            tr("Connected parts"),
            NumberFormat.getIntegerInstance().format(n.parts),
            if (n.parts > 0) tr("the largest holds {share} of notes", "share" to percent.format(n.largest)) else "",
            Modifier.weight(1f),
        )
        StatTile(
            tr("Clustering"),
            String.format(uiLocale(), "%.2f", n.clustering),
            tr("transitivity {value}", "value" to String.format(uiLocale(), "%.2f", n.transitivity)),
            Modifier.weight(1f),
        )
        val fit = n.powerLaw
        StatTile(
            tr("Power law"),
            if (fit == null) "–" else String.format(uiLocale(), "α ≈ %.2f", fit.alpha),
            if (fit == null) tr("Too few linked notes to fit")
            else tr("from {k} links on; distance {ks}", "k" to fit.kMin, "ks" to String.format(uiLocale(), "%.2f", fit.ks)),
            Modifier.weight(1f),
        )
    }
    if (n.degrees.isNotEmpty()) {
        ChartCard(
            tr("Degree distribution"),
            subtitle = tr("How many notes have each number of linked notes"),
            table = Table(listOf(tr("Linked notes"), tr("Notes")), n.degrees.map { listOf(it.label, "${it.count}") }),
        ) { ColumnBars(n.degrees.map { it.label to it.count }, spacing = 3) }
    }
    SharesCard(
        vm, twoPane, n.bridges, tr("Bridges (betweenness)"),
        tr("The share of shortest paths between other notes that pass through each note"),
    )
    SharesCard(vm, twoPane, n.central, tr("Central notes (PageRank)"), tr("Notes linked from notes that are themselves well linked"))
}

@Composable
private fun SharesCard(vm: AppViewModel, twoPane: Boolean, notes: List<NoteShare>, title: String, subtitle: String) {
    if (notes.isEmpty()) return
    ChartCard(title, subtitle = subtitle, table = Table(listOf(tr("Note"), tr("Share")), notes.map { listOf(it.title, share(it.share)) })) {
        notes.forEach { note -> NoteLine(note.title, share(note.share)) { vm.openNote(note.id, twoPane) } }
    }
}

@Composable
private fun StatTile(label: String, value: String, detail: String = "", modifier: Modifier) {
    Card(
        modifier,
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(value, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.primary)
            Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (detail.isNotEmpty()) {
                Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

/**
 * A titled card. With a [table], a toggle shows the same figures as a table, as the desktop's
 * Show as table: easier to read exactly, and read out in full by a screen reader.
 */
@Composable
private fun ChartCard(title: String, subtitle: String = "", table: Table? = null, content: @Composable () -> Unit) {
    var asTable by rememberSaveable(title) { mutableStateOf(false) }
    Card(
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                if (table != null) {
                    IconToggleButton(
                        checked = asTable,
                        onCheckedChange = { asTable = it },
                        modifier = Modifier.size(36.dp).semantics { contentDescription = tr("Show as table") },
                    ) { Icon(Icons.Outlined.TableRows, null) }
                }
            }
            if (subtitle.isNotEmpty()) {
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.height(4.dp))
            if (asTable && table != null) TableView(table) else content()
        }
    }
}

@Composable
private fun TableView(table: Table) {
    Column {
        TableRow(table.headers, header = true)
        HorizontalDivider()
        table.rows.forEach { TableRow(it, header = false) }
    }
}

@Composable
private fun TableRow(cells: List<String>, header: Boolean) {
    val style = if (header) MaterialTheme.typography.labelLarge else MaterialTheme.typography.bodyMedium
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
        cells.forEachIndexed { i, cell ->
            Text(
                cell,
                style = style,
                fontWeight = if (header) FontWeight.Medium else null,
                textAlign = if (i == 0) TextAlign.Start else TextAlign.End,
                modifier = if (i == 0) Modifier.weight(1f) else Modifier.widthIn(min = 72.dp),
            )
        }
    }
}

/** Upright bars, one per (label, count), labelled underneath: months, or degrees. */
@Composable
private fun ColumnBars(columns: List<Pair<String, Int>>, spacing: Int = 6) {
    val max = (columns.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
    val bar = MaterialTheme.colorScheme.primary
    val track = MaterialTheme.colorScheme.surfaceContainerHighest
    Row(Modifier.fillMaxWidth().height(150.dp), horizontalArrangement = Arrangement.spacedBy(spacing.dp), verticalAlignment = Alignment.Bottom) {
        columns.forEach { (label, count) ->
            Column(Modifier.weight(1f).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    if (count > 0) "$count" else "",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                )
                Canvas(Modifier.weight(1f).fillMaxWidth()) {
                    val r = CornerRadius(minOf(6.dp.toPx(), size.width / 2))
                    drawRoundRect(track, size = size, cornerRadius = r)
                    val h = size.height * count / max
                    if (count > 0) drawRoundRect(bar, topLeft = Offset(0f, size.height - h), size = Size(size.width, h), cornerRadius = r)
                }
                Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, softWrap = false)
            }
        }
    }
}

@Composable
private fun BarRow(label: String, value: Int, max: Int, color: Color, labelWidth: Int = 120) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.width(labelWidth.dp))
        Box(Modifier.weight(1f).height(10.dp).background(MaterialTheme.colorScheme.surfaceContainerHighest, CircleShape)) {
            Box(Modifier.fillMaxHeight().fillMaxWidth(value.toFloat() / max.coerceAtLeast(1)).background(color, CircleShape))
        }
        Text("$value", style = MaterialTheme.typography.labelMedium, modifier = Modifier.width(40.dp).padding(start = 8.dp))
    }
}

@Composable
private fun NoteLine(title: String, trailing: String, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(8.dp).background(MaterialTheme.colorScheme.primary, CircleShape))
        Spacer(Modifier.width(12.dp))
        Text(title, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        if (trailing.isNotEmpty()) Text(trailing, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
