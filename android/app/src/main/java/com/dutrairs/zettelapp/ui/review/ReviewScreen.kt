package com.dutrairs.zettelapp.ui.review

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Help
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.outlined.Keyboard
import androidx.compose.material.icons.outlined.Checklist
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.TaskAlt
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.ReviewHome
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.ui.components.Loading

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReviewScreen(vm: AppViewModel) {
    var home by remember { mutableStateOf<ReviewHome?>(null) }
    LaunchedEffect(vm.generation, vm.stack.size) {
        home = try { Core.call("review_home") } catch (e: CoreException) { vm.say(e.message ?: ""); null }
    }
    Scaffold(snackbarHost = { AppSnackbarHost() }, contentWindowInsets = WindowInsets(0), topBar = { TopAppBar(title = { Text(tr("Review")) }) }) { padding ->
        val h = home
        if (h == null) {
            Loading(Modifier.padding(padding))
            return@Scaffold
        }
        Column(
            Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Card(
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
                shape = RoundedCornerShape(28.dp),
                modifier = Modifier.fillMaxWidth().widthIn(max = 640.dp),
            ) {
                Column(Modifier.padding(24.dp)) {
                    Icon(Icons.Outlined.School, null, tint = MaterialTheme.colorScheme.onPrimaryContainer)
                    Spacer(Modifier.height(12.dp))
                    Text(
                        "${h.due}",
                        style = MaterialTheme.typography.displayMedium,
                        fontWeight = FontWeight.Medium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                    Text(
                        trn("card due today", "cards due today", h.due),
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                    Text(
                        trn("of {n} flashcard in your notes", "of {n} flashcards in your notes", h.total),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.8f),
                    )
                    Spacer(Modifier.height(20.dp))
                    Button(onClick = { vm.push(Route.Quiz("flashcards")) }, enabled = h.due > 0, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                        Icon(Icons.Filled.PlayArrow, null)
                        Spacer(Modifier.size(8.dp))
                        Text(if (h.due > 0) tr("Start review") else tr("All done for today"))
                    }
                }
            }
            Column(Modifier.fillMaxWidth().widthIn(max = 640.dp)) {
                Text(
                    tr("Practise"),
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(start = 4.dp, bottom = 8.dp),
                )
                val icons = mapOf(
                    "choice" to Icons.Outlined.Checklist,
                    "typed" to Icons.Outlined.Keyboard,
                    "notes" to Icons.AutoMirrored.Outlined.Help,
                )
                val about = mapOf(
                    "choice" to tr("Pick the right answer among four."),
                    "typed" to tr("Write the answer; small typos are forgiven."),
                    "notes" to tr("Read a note with its title hidden, and name it."),
                )
                Card(shape = RoundedCornerShape(24.dp), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)) {
                    h.modes.filter { it.id != "flashcards" }.forEach { mode ->
                        val usable = if (mode.id == "notes") h.notes >= 2 else h.total > 0
                        ListItem(
                            headlineContent = { Text(mode.label) },
                            supportingContent = { Text(about[mode.id] ?: "") },
                            leadingContent = { Icon(icons[mode.id] ?: Icons.Outlined.TaskAlt, null, tint = MaterialTheme.colorScheme.primary) },
                            colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                            modifier = Modifier.then(
                                if (usable) Modifier.clickable { vm.push(Route.Quiz(mode.id)) } else Modifier,
                            ),
                        )
                    }
                }
                Text(
                    tr("Flashcards come from your notes: Q: and A: lines, and {{c1::cloze}} deletions."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(12.dp),
                )
            }
        }
    }
}
