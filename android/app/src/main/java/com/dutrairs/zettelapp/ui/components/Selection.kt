package com.dutrairs.zettelapp.ui.components

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.SelectAll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.Dp
import androidx.compose.runtime.mutableStateListOf
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn

/**
 * Notes picked for one action, as is common on phones: a long press picks the first one, then
 * each tap picks or drops one, and dropping the last (or Back) ends the picking.
 */
class Selection {
    val ids = mutableStateListOf<String>()
    val active get() = ids.isNotEmpty()

    operator fun contains(id: String) = id in ids

    fun toggle(id: String) {
        if (!ids.remove(id)) ids += id
    }

    fun clear() = ids.clear()

    /** Keep only the notes still listed (some may have gone since they were picked). */
    fun keepOnly(listed: Collection<String>) {
        ids.retainAll(listed.toSet())
    }
}

/** The bar shown instead of a screen's own while notes are picked: how many, and what to do with them. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SelectionBar(
    selection: Selection,
    all: List<String>,
    height: Dp = TopAppBarDefaults.TopAppBarExpandedHeight,
    actions: @Composable RowScope.() -> Unit,
) {
    BackHandler { selection.clear() }
    TopAppBar(
        title = { Text(trn("{n} selected", "{n} selected", selection.ids.size)) },
        navigationIcon = { IconButton(onClick = selection::clear) { Icon(Icons.Filled.Close, tr("Clear selection")) } },
        actions = {
            Row {
                if (selection.ids.size < all.size) {
                    IconButton(onClick = { selection.ids.addAll(all.filter { it !in selection }) }) {
                        Icon(Icons.Outlined.SelectAll, tr("Select all"))
                    }
                }
                actions()
            }
        },
        expandedHeight = height,
        colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
    )
}
