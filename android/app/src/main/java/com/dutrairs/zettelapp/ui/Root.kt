package com.dutrairs.zettelapp.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Looper
import com.dutrairs.zettelapp.ui.settings.SyncOfferDialog
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.StickyNote2
import androidx.compose.material.icons.automirrored.outlined.StickyNote2
import androidx.compose.material.icons.filled.Hub
import androidx.compose.material.icons.filled.Insights
import androidx.compose.material.icons.filled.Style
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Hub
import androidx.compose.material.icons.outlined.Insights
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Style
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfo
import androidx.compose.material3.adaptive.navigationsuite.NavigationSuiteScaffold
import androidx.compose.material3.adaptive.navigationsuite.NavigationSuiteScaffoldDefaults
import androidx.compose.material3.adaptive.navigationsuite.NavigationSuiteType
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.window.core.layout.WindowWidthSizeClass
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.ask.AskScreen
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.LocalSnackbar
import com.dutrairs.zettelapp.ui.graph.GraphScreen
import com.dutrairs.zettelapp.ui.insights.InsightsScreen
import com.dutrairs.zettelapp.ui.notes.ActivityScreen
import com.dutrairs.zettelapp.ui.notes.MindMapScreen
import com.dutrairs.zettelapp.ui.notes.NoteHistoryScreen
import com.dutrairs.zettelapp.ui.notes.NoteListScreen
import com.dutrairs.zettelapp.ui.notes.NoteScreen
import com.dutrairs.zettelapp.ui.notes.warmUpWebView
import com.dutrairs.zettelapp.ui.review.QuizScreen
import com.dutrairs.zettelapp.ui.review.ReviewScreen
import com.dutrairs.zettelapp.ui.settings.AboutScreen
import com.dutrairs.zettelapp.ui.settings.LinkTypesScreen
import com.dutrairs.zettelapp.ui.settings.SettingsScreen
import com.dutrairs.zettelapp.ui.settings.TagsScreen
import com.dutrairs.zettelapp.ui.settings.TrashScreen
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private class TabItem(val tab: Tab, val label: () -> String, val icon: ImageVector, val selectedIcon: ImageVector)

private val TABS = listOf(
    TabItem(Tab.NOTES, { tr("Notes") }, Icons.AutoMirrored.Outlined.StickyNote2, Icons.AutoMirrored.Filled.StickyNote2),
    TabItem(Tab.GRAPH, { tr("Graph") }, Icons.Outlined.Hub, Icons.Filled.Hub),
    TabItem(Tab.REVIEW, { tr("Review") }, Icons.Outlined.Style, Icons.Filled.Style),
    TabItem(Tab.INSIGHTS, { tr("Insights") }, Icons.Outlined.Insights, Icons.Filled.Insights),
)

/** What is on screen: a route over the tabs (null for the tabs) and how deep it is. */
private data class Screen(val depth: Int, val route: Route?)

/** M3's emphasized easing, for screens coming in and going out. */
private val Emphasized = CubicBezierEasing(0.2f, 0f, 0f, 1f)

@Composable
fun Root(vm: AppViewModel) {
    val error = vm.startError
    when {
        error != null -> StartFailed(error)
        vm.info == null -> Box(Modifier.fillMaxSize()) // the splash screen stays up meanwhile
        else -> key(vm.languageVersion) {
            val direction = if (Tr.rightToLeft) LayoutDirection.Rtl else LayoutDirection.Ltr
            CompositionLocalProvider(LocalLayoutDirection provides direction) { App(vm) }
        }
    }
}

@Composable
private fun App(vm: AppViewModel) {
    val adaptive = currentWindowAdaptiveInfo()
    val twoPane = adaptive.windowSizeClass.windowWidthSizeClass == WindowWidthSizeClass.EXPANDED
    LaunchedEffect(twoPane) { vm.adaptTo(twoPane) }

    val context = LocalContext.current
    LaunchedEffect(Unit) {
        delay(1200)
        Looper.myQueue().addIdleHandler { warmUpWebView(context); false }
    }

    val snackbar = remember { SnackbarHostState() }
    LaunchedEffect(snackbar) {
        vm.messages.collect { message ->
            if (message.isBlank()) return@collect
            snackbar.currentSnackbarData?.dismiss()
            launch { snackbar.showSnackbar(message, withDismissAction = message.length > 60) }
        }
    }

    val top = vm.stack.lastOrNull()
    BackHandler(enabled = top != null || vm.tab != Tab.NOTES) {
        if (!vm.back()) vm.selectTab(Tab.NOTES)
    }

    val layout = if (top != null) NavigationSuiteType.None
    else NavigationSuiteScaffoldDefaults.calculateFromAdaptiveInfo(adaptive)
    CompositionLocalProvider(LocalSnackbar provides snackbar) {
        NavigationSuiteScaffold(
            layoutType = layout,
            navigationSuiteItems = {
                TABS.forEach { item ->
                    val selected = vm.tab == item.tab
                    item(
                        selected = selected,
                        onClick = { if (selected) vm.reselectTab() else vm.selectTab(item.tab) },
                        icon = { Icon(if (selected) item.selectedIcon else item.icon, null) },
                        label = { Text(item.label()) },
                    )
                }
            },
        ) {
            Screens(vm, Screen(vm.stack.size, top), twoPane)
        }
    }
    vm.syncOffer?.let { offer -> SyncOfferDialog(offer, vm::answerSyncOffer) }
}

@Composable
private fun Screens(vm: AppViewModel, screen: Screen, twoPane: Boolean) {
    val distance = with(LocalDensity.current) { 64.dp.roundToPx() }
    val sign = if (LocalLayoutDirection.current == LayoutDirection.Rtl) -1 else 1
    AnimatedContent(
        targetState = screen,
        contentKey = { it.depth to it.route },
        transitionSpec = {
            val forward = targetState.depth >= initialState.depth
            val step = if (forward) distance * sign else -distance * sign
            (slideInHorizontally(tween(350, easing = Emphasized)) { step } + fadeIn(tween(200, delayMillis = 60)))
                .togetherWith(slideOutHorizontally(tween(350, easing = Emphasized)) { -step } + fadeOut(tween(120)))
        },
        label = "screens",
    ) { shown ->
        val route = shown.route
        if (route == null) Tabs(vm, twoPane) else RouteScreen(vm, route, twoPane)
    }
}

@Composable
private fun Tabs(vm: AppViewModel, twoPane: Boolean) {
    Crossfade(vm.tab, animationSpec = tween(220), label = "tabs") { tab ->
        when (tab) {
            Tab.NOTES -> if (twoPane) NotesTwoPane(vm) else NoteListScreen(vm, twoPane = false)
            Tab.GRAPH -> GraphScreen(vm, twoPane)
            Tab.REVIEW -> ReviewScreen(vm)
            Tab.INSIGHTS -> InsightsScreen(vm, twoPane)
        }
    }
}

@Composable
private fun RouteScreen(vm: AppViewModel, route: Route, twoPane: Boolean) {
    val back: () -> Unit = { vm.back() }
    when (route) {
        is Route.Note -> {
            // Kept for the screen's whole life, so a note sliding away doesn't open it again.
            val editor = remember(route.id) { vm.editor(route.id) }
            NoteScreen(vm, editor, twoPane, onBack = back)
        }
        Route.Settings -> SettingsScreen(vm, back)
        Route.Trash -> TrashScreen(vm, back)
        Route.LinkTypes -> LinkTypesScreen(vm, back)
        Route.Tags -> TagsScreen(vm, back)
        Route.About -> AboutScreen(vm, back)
        is Route.Quiz -> QuizScreen(vm, route, onClose = back)
        is Route.MindMap -> MindMapScreen(vm, route.id, twoPane, onBack = back)
        is Route.History -> NoteHistoryScreen(vm, route.id, onBack = back)
        Route.Activity -> ActivityScreen(vm, twoPane, onBack = back)
        Route.Ask -> AskScreen(vm, twoPane, onBack = back)
    }
}

/** The list and the open note side by side, on a wide screen. */
@Composable
private fun NotesTwoPane(vm: AppViewModel) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val listWidth = (maxWidth * 0.38f).coerceIn(320.dp, 440.dp)
        Row(Modifier.fillMaxSize()) {
            NoteListScreen(vm, twoPane = true, modifier = Modifier.width(listWidth).fillMaxHeight())
            VerticalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Box(Modifier.weight(1f).fillMaxHeight()) {
                val id = vm.selectedNote
                if (id == null) {
                    EmptyState(
                        Icons.Outlined.Description,
                        tr("No note open"),
                        tr("Choose a note from the list, or write a new one."),
                    )
                } else {
                    key(id) {
                        val editor = remember { vm.editor(id) }
                        // The list pane shows the messages, next to its button.
                        CompositionLocalProvider(LocalSnackbar provides null) {
                            NoteScreen(vm, editor, twoPane = true, onBack = null)
                        }
                    }
                }
            }
        }
    }
}

/** Python or the vault failed to start: say so, with the details to report. */
@Composable
private fun StartFailed(error: String) {
    val context = LocalContext.current
    Surface(Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp).verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        ) {
            Icon(Icons.Outlined.ErrorOutline, null, Modifier.size(48.dp), tint = MaterialTheme.colorScheme.error)
            Text(
                tr("ZettelApp could not start"),
                style = MaterialTheme.typography.headlineSmall,
                textAlign = TextAlign.Center,
            )
            Text(
                tr("Your notes are safe. Please report this, with the details below."),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                SelectionContainer {
                    Text(
                        error,
                        style = MaterialTheme.typography.bodySmall.copy(fontFamily = FontFamily.Monospace),
                        modifier = Modifier.padding(16.dp),
                    )
                }
            }
            FilledTonalButton(onClick = {
                val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                clipboard.setPrimaryClip(ClipData.newPlainText("ZettelApp", error))
            }) {
                Icon(Icons.Outlined.ContentCopy, null, Modifier.size(18.dp))
                Text(tr("Copy the details"), Modifier.padding(start = 8.dp))
            }
        }
    }
}
