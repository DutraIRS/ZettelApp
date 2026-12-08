package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CallMerge
import androidx.compose.material.icons.outlined.SwapHoriz
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.SyncOffer

/**
 * The synced folder holds another vault: to sync with it, this phone must become one of its
 * devices. Asked every time, since only the user knows what the phone's own notes are worth.
 */
@Composable
fun SyncOfferDialog(offer: SyncOffer, onAnswer: (String) -> Unit) {
    AlertDialog(
        onDismissRequest = { onAnswer("later") },
        title = { Text(tr("Join the vault in the synced folder?")) },
        text = {
            Column {
                Text(
                    trn(
                        "The synced folder holds a vault with {n} note. To sync with it, this phone becomes one of its devices.",
                        "The synced folder holds a vault with {n} notes. To sync with it, this phone becomes one of its devices.",
                        offer.vault.notes,
                    ),
                )
                Text(
                    trn("This phone has {n} note of its own.", "This phone has {n} notes of its own.", offer.ownNotes),
                    modifier = Modifier.padding(top = 12.dp, bottom = 8.dp),
                )
                OfferChoice(
                    Icons.Outlined.CallMerge,
                    tr("Merge my notes into it"),
                    tr("Every device gets this phone's notes, and this phone gets theirs."),
                ) { onAnswer("merge") }
                OfferChoice(
                    Icons.Outlined.SwapHoriz,
                    tr("Replace my notes with its notes"),
                    tr("This phone's notes go; a backup copy of them stays on the phone."),
                ) { onAnswer("replace") }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = { onAnswer("later") }) { Text(tr("Not now")) } },
    )
}

@Composable
internal fun OfferChoice(icon: androidx.compose.ui.graphics.vector.ImageVector, title: String, detail: String, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = { Text(detail) },
        leadingContent = { Icon(icon, null) },
        colors = ListItemDefaults.colors(containerColor = Color.Transparent),
        modifier = Modifier.clickable(onClick = onClick),
    )
}
