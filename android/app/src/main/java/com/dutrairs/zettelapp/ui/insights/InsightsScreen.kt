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
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Insights
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.components.Loading
import com.dutrairs.zettelapp.ui.components.tagColor
import com.dutrairs.zettelapp.ui.theme.parseColor
import java.text.NumberFormat
import java.time.YearMonth
import java.time.format.TextStyle
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun InsightsScreen(vm: AppViewModel, twoPane: Boolean) {
    var data by remember { mutableStateOf<Insights?>(null) }
    LaunchedEffect(vm.generation) {
        data = try { Core.call("insights") } catch (e: CoreException) { vm.say(e.message ?: ""); null }
    }
    Scaffold(snackbarHost = { AppSnackbarHost() }, contentWindowInsets = WindowInsets(0), topBar = { TopAppBar(title = { Text(tr("Insights")) }) }) { padding ->
        val d = data
        if (d == null) {
            Loading(Modifier.padding(padding))
            return@Scaffold
        }
        val numbers = NumberFormat.getIntegerInstance()
        Column(
            Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(Modifier.widthIn(max = 840.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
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
                        StatTile(label, shown, Modifier.weight(1f))
                    }
                }
                ChartCard(tr("Notes written each month")) { MonthBars(d.months.map { it.month to it.count }) }
                if (d.topTags.isNotEmpty()) {
                    ChartCard(tr("Most used tags")) {
                        val max = d.topTags.maxOf { it.count }
                        d.topTags.forEach { t -> BarRow("#${t.tag}", t.count, max, tagColor(t.tag)) }
                    }
                }
                if (d.linksByType.isNotEmpty()) {
                    ChartCard(tr("Links by type")) {
                        val max = d.linksByType.maxOf { it.count }
                        d.linksByType.forEach { t -> BarRow(t.label, t.count, max, parseColor(t.color)) }
                    }
                }
                if (d.hubs.isNotEmpty()) {
                    ChartCard(tr("Hubs: the most linked notes")) {
                        d.hubs.forEach { hub -> NoteLine(hub.title, hub.count.toString()) { vm.openNote(hub.id, twoPane) } }
                    }
                }
                if (d.orphans.isNotEmpty()) {
                    ChartCard(tr("Waiting for a link")) {
                        Text(
                            tr("Notes with no links yet. A note joins your thinking when it links to another."),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(bottom = 4.dp),
                        )
                        d.orphans.forEach { note -> NoteLine(note.title, "") { vm.openNote(note.id, twoPane) } }
                    }
                }
                Spacer(Modifier.height(24.dp))
            }
        }
    }
}

@Composable
private fun StatTile(label: String, value: String, modifier: Modifier) {
    Card(
        modifier,
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(value, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.primary)
            Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun ChartCard(title: String, content: @Composable () -> Unit) {
    Card(
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(4.dp))
            content()
        }
    }
}

@Composable
private fun MonthBars(months: List<Pair<String, Int>>) {
    val max = (months.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
    val bar = MaterialTheme.colorScheme.primary
    val track = MaterialTheme.colorScheme.surfaceContainerHighest
    val locale = if (Tr.language == "en") Locale.getDefault() else Locale.forLanguageTag(Tr.language.replace('_', '-'))
    Row(Modifier.fillMaxWidth().height(150.dp), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.Bottom) {
        months.forEach { (month, count) ->
            Column(Modifier.weight(1f).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    if (count > 0) "$count" else "",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Canvas(Modifier.weight(1f).fillMaxWidth()) {
                    val r = CornerRadius(6.dp.toPx())
                    drawRoundRect(track, size = size, cornerRadius = r)
                    val h = size.height * count / max
                    if (count > 0) drawRoundRect(bar, topLeft = Offset(0f, size.height - h), size = Size(size.width, h), cornerRadius = r)
                }
                val name = runCatching { YearMonth.parse(month).month.getDisplayName(TextStyle.NARROW_STANDALONE, locale) }.getOrDefault("")
                Text(name, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun BarRow(label: String, value: Int, max: Int, color: Color) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.width(120.dp))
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
