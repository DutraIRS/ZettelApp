package com.dutrairs.zettelapp.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import java.text.DateFormat
import java.time.Duration
import java.time.Instant
import java.time.OffsetDateTime
import java.time.ZoneId
import java.util.Date
import java.util.Locale

/** Where the app's messages show; null where another pane shows them (a two-pane layout). */
val LocalSnackbar = staticCompositionLocalOf<SnackbarHostState?> { null }

/** How far the New note button rises above the bottom bar on a phone, where it covers the screen's bottom edge. */
val LocalDockedButton = staticCompositionLocalOf { 0.dp }

/**
 * How much of a tab's screen a phone's bottom bar covers. The screen runs on behind the bar, so
 * the bar's cradle shows it; its last lines scroll up clear of the bar.
 */
val LocalBottomBar = staticCompositionLocalOf { 0.dp }

/** For a tab screen's Scaffold, as its bottomBar: room for the phone's bar, kept above its buttons and messages. */
@Composable
fun BottomBarRoom() {
    Spacer(Modifier.height(LocalBottomBar.current))
}

/**
 * A screen's button with an icon and a label. The label is also its description, so a screen
 * reader names it even while it shows only its icon ([expanded] false).
 */
@Composable
fun LabelledFab(label: String, icon: ImageVector, onClick: () -> Unit, expanded: Boolean = true) {
    ExtendedFloatingActionButton(
        onClick = onClick,
        expanded = expanded,
        icon = { Icon(icon, null) },
        text = { Text(label) },
        modifier = Modifier.semantics { contentDescription = label },
    )
}

/** A slider row's title with its value at the end of the same line, not floating beside the slider. */
@Composable
fun SliderTitle(title: String, value: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(title, Modifier.weight(1f))
        Text(value, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
    }
}

/** The app's messages, for a screen's Scaffold: each screen places them above its own FAB. */
@Composable
fun AppSnackbarHost() {
    LocalSnackbar.current?.let { SnackbarHost(it, Modifier.padding(bottom = LocalDockedButton.current)) }
}

@Composable
fun Loading(modifier: Modifier = Modifier) {
    Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
}

/** A friendly empty screen: an icon, a line saying why it is empty and what to do. */
@Composable
fun EmptyState(icon: ImageVector, title: String, body: String = "", modifier: Modifier = Modifier, action: @Composable () -> Unit = {}) {
    Box(modifier.fillMaxSize().padding(32.dp), contentAlignment = Alignment.Center) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.widthIn(max = 360.dp),
        ) {
            Icon(icon, null, Modifier.size(56.dp), tint = MaterialTheme.colorScheme.primary.copy(alpha = 0.7f))
            Spacer(Modifier.height(4.dp))
            Text(title, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            if (body.isNotEmpty()) {
                Text(
                    body,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center,
                )
            }
            action()
        }
    }
}

@Composable
fun ConfirmDialog(
    title: String,
    text: String,
    confirm: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    destructive: Boolean = false,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = { Text(text) },
        confirmButton = {
            TextButton(onClick = { onDismiss(); onConfirm() }) {
                Text(confirm, color = if (destructive) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}

private fun appLocale(): Locale = when (Tr.language) {
    "en" -> Locale.getDefault()
    else -> Locale.forLanguageTag(Tr.language.replace('_', '-'))
}

/** An ISO time from the core as "5 minutes ago", "yesterday" or a date. */
fun friendlyDate(iso: String): String {
    val instant = runCatching { OffsetDateTime.parse(iso).toInstant() }
        .recoverCatching { Instant.parse(iso) }.getOrNull() ?: return ""
    val age = Duration.between(instant, Instant.now())
    val minutes = age.toMinutes()
    return when {
        minutes < 1 -> tr("Just now")
        minutes < 60 -> trn("{n} minute ago", "{n} minutes ago", minutes.toInt())
        age.toHours() < 24 -> trn("{n} hour ago", "{n} hours ago", age.toHours().toInt())
        age.toDays() < 7 -> trn("{n} day ago", "{n} days ago", age.toDays().toInt())
        else -> DateFormat.getDateInstance(DateFormat.MEDIUM, appLocale()).format(Date.from(instant))
    }
}

/** An ISO time as a full local date and time. */
fun fullDate(iso: String): String {
    val instant = runCatching { OffsetDateTime.parse(iso).toInstant() }.getOrNull() ?: return iso
    return DateFormat.getDateTimeInstance(DateFormat.LONG, DateFormat.SHORT, appLocale())
        .format(Date.from(instant.atZone(ZoneId.systemDefault()).toInstant()))
}
