package com.dutrairs.zettelapp.ui

import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.WindowInsets
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Looper
import com.dutrairs.zettelapp.ui.settings.AnkiImportDialog
import com.dutrairs.zettelapp.ui.settings.SyncOfferDialog
import com.dutrairs.zettelapp.ui.settings.WifiJoinDialog
import com.dutrairs.zettelapp.ui.settings.WifiSyncScreen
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
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.StickyNote2
import androidx.compose.material.icons.automirrored.outlined.StickyNote2
import androidx.compose.material.icons.filled.Add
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
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarDefaults
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.SnackbarDuration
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
import androidx.compose.runtime.movableContentOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.window.core.layout.WindowHeightSizeClass
import androidx.window.core.layout.WindowWidthSizeClass
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.ask.AskScreen
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.LocalBottomBar
import com.dutrairs.zettelapp.ui.components.LocalDockedButton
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
import kotlin.math.atan2
import kotlin.math.sqrt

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

/** How much of the New note button (56 dp) rises above the phone's bottom bar. */
private val DockedButtonRise = 28.dp

/** The height of M3's NavigationBar, the phone's bottom bar. */
private val BarHeight = 80.dp

/**
 * The phone's bar with a cradle for the New note button: a notch [gap] wider than the button
 * all round, centred on the bar's top edge, its two corners rounded by [corner].
 */
private class CradleShape(val button: Dp, val gap: Dp, val corner: Dp) : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val notch = with(density) { (button / 2 + gap).toPx() }
        val r = with(density) { corner.toPx() }
        val cx = size.width / 2
        // A corner circle touches the top edge and the notch: its centre is notch + r from cx.
        val d = sqrt((notch + r) * (notch + r) - r * r)
        val toNotch = Math.toDegrees(atan2(r, d).toDouble()).toFloat() // a corner's angle down to the notch
        val path = Path().apply {
            moveTo(0f, 0f)
            lineTo(cx - d, 0f)
            arcTo(Rect(Offset(cx - d, r), r), -90f, 90f - toNotch, false)
            arcTo(Rect(Offset(cx, 0f), notch), 180f - toNotch, -(180f - 2 * toNotch), false)
            arcTo(Rect(Offset(cx + d, r), r), -180f + toNotch, 90f - toNotch, false)
            lineTo(size.width, 0f)
            lineTo(size.width, size.height)
            lineTo(0f, size.height)
            close()
        }
        return Outline.Generic(path)
    }
}

private val Cradle = CradleShape(button = 56.dp, gap = 6.dp, corner = 10.dp)

/** Half the cradle's width on the bar's top edge: where Ask your notes' corner button starts. */
val CradleHalfWidth: Dp = Cradle.run {
    val notch = button / 2 + gap
    sqrt((notch + corner).value * (notch + corner).value - corner.value * corner.value).dp
}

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
            if (message.text.isBlank()) return@collect
            snackbar.currentSnackbarData?.dismiss()
            launch {
                val result = snackbar.showSnackbar(
                    message.text,
                    actionLabel = message.action,
                    withDismissAction = message.text.length > 60,
                    duration = if (message.action != null) SnackbarDuration.Long else SnackbarDuration.Short,
                )
                if (result == SnackbarResult.ActionPerformed) message.onAction?.invoke()
            }
        }
    }

    val top = vm.stack.lastOrNull()
    BackHandler(enabled = top != null || vm.tab != Tab.NOTES || vm.selectedNote != null) {
        if (!vm.back()) vm.selectTab(Tab.NOTES)
    }

    // A phone's bar carries the New note button, half of it above the bar; other shapes keep M3's suite.
    // Whether the window is a phone's doesn't depend on what is open, so opening a screen never
    // moves the screens from one layout to the other: it only hides the bar.
    val sizes = adaptive.windowSizeClass
    // A short, wide window (a phone held sideways) gets a rail at its side: M3 gives it a bar,
    // which there takes a quarter of the height.
    val sideways = sizes.windowHeightSizeClass == WindowHeightSizeClass.COMPACT &&
        sizes.windowWidthSizeClass != WindowWidthSizeClass.COMPACT && !adaptive.windowPosture.isTabletop
    val suite = if (sideways) NavigationSuiteType.NavigationRail else NavigationSuiteScaffoldDefaults.calculateFromAdaptiveInfo(adaptive)
    val docked = suite == NavigationSuiteType.NavigationBar && !adaptive.windowPosture.isTabletop && !twoPane
    val nav = when {
        docked -> Nav.BAR
        suite == NavigationSuiteType.NavigationRail -> Nav.RAIL
        else -> Nav.OTHER
    }
    val layout = if (top != null) NavigationSuiteType.None else suite
    // One call site for the screens under either bar, so nothing they keep is lost when the window changes shape.
    val screens = remember(vm) { movableContentOf { wide: Boolean, at: Nav -> Screens(vm, Screen(vm.stack.size, vm.top), wide, at) } }
    // The adventure's card takes room from the screens rather than covering what they hold.
    var cardHeight by remember { mutableIntStateOf(0) }
    val density = LocalDensity.current
    val navBar = with(density) { WindowInsets.navigationBars.getBottom(this).toDp() }
    val cardRoom = if (vm.quest.card == null || cardHeight == 0) 0.dp
    else with(density) { cardHeight.toDp() } + 20.dp + if (docked && top == null) DockedButtonRise else navBar
    CompositionLocalProvider(LocalSnackbar provides snackbar) {
        Box(Modifier.fillMaxSize()) {
            if (nav == Nav.BAR) {
                DockedBar(vm, showBar = top == null, cardRoom) { screens(twoPane, Nav.BAR) }
            } else if (nav == Nav.RAIL) {
                SideRail(vm, showRail = top == null, twoPane) { Box(Modifier.padding(bottom = cardRoom)) { screens(twoPane, Nav.RAIL) } }
            } else {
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
                ) { Box(Modifier.padding(bottom = cardRoom)) { screens(twoPane, Nav.OTHER) } }
            }
            // The adventure's card stays over whatever is open, above the phone's bar and the keyboard.
            QuestOverlay(
                vm,
                Modifier
                    .align(Alignment.BottomCenter)
                    .windowInsetsPadding(WindowInsets.navigationBars.union(WindowInsets.ime))
                    // Clear of the bar and of the New note button that rises above it.
                    .padding(bottom = if (docked && top == null) BarHeight + DockedButtonRise + 12.dp else 12.dp),
                onHeight = { cardHeight = it },
            )
        }
    }
    vm.syncOffer?.let { offer -> SyncOfferDialog(offer, vm::answerSyncOffer) }
    vm.wifi.offer?.let { offer -> WifiJoinDialog(offer, vm.wifi::answerOffer) }
    vm.ankiImport?.let { job -> AnkiImportDialog(vm, job) }
}

/**
 * A phone's bar: two tabs, the New note button, two tabs. The button's top half rises above the
 * bar. The tabs run on behind the bar, so its cradle shows them; [cardRoom] is the room the
 * adventure's card takes above it.
 */
@Composable
private fun DockedBar(vm: AppViewModel, showBar: Boolean, cardRoom: Dp, content: @Composable () -> Unit) {
    val barRoom = BarHeight + with(LocalDensity.current) { NavigationBarDefaults.windowInsets.getBottom(this).toDp() }
    CompositionLocalProvider(
        LocalDockedButton provides if (showBar) DockedButtonRise else 0.dp,
        LocalBottomBar provides if (showBar) barRoom + cardRoom else 0.dp,
    ) {
        Layout(
            modifier = Modifier.background(MaterialTheme.colorScheme.background),
            content = {
                // One child, whatever the screens hold. A note, Ask or any other screen opened
                // over the tabs has the whole window.
                Box(Modifier.padding(bottom = if (showBar) 0.dp else cardRoom)) { content() }
                if (showBar) {
                    // While notes are picked New note steps aside, and its cradle closes over.
                    NavigationBar(Modifier.clip(if (vm.picking) RectangleShape else Cradle)) {
                        TABS.take(2).forEach { Tab(vm, it) }
                        Spacer(Modifier.weight(1f))
                        TABS.drop(2).forEach { Tab(vm, it) }
                    }
                    if (!vm.picking) {
                        FloatingActionButton(onClick = { vm.createNote(twoPane = false) }, shape = CircleShape) {
                            Icon(Icons.Filled.Add, tr("New note"))
                        }
                    }
                }
            },
        ) { measurables, constraints ->
            val width = constraints.maxWidth
            val height = constraints.maxHeight
            val bar = measurables.getOrNull(1)?.measure(Constraints(maxWidth = width, maxHeight = height))
            val barHeight = bar?.height ?: 0
            // The whole window: the screen keeps its bottom clear of the bar (LocalBottomBar).
            val screen = measurables[0].measure(Constraints(minWidth = width, maxWidth = width, maxHeight = height))
            val button = measurables.getOrNull(2)?.measure(Constraints())
            layout(width, height) {
                screen.place(0, 0)
                bar?.place(0, height - barHeight)
                button?.place((width - button.width) / 2, height - barHeight - button.height / 2)
            }
        }
    }
}

/** Where the tabs' buttons and New note are: a phone's bar, a rail at the side, or M3's suite. */
private enum class Nav { BAR, RAIL, OTHER }

/** A rail at the window's side, New note at its top, for a phone held sideways and for tablets. */
@Composable
private fun SideRail(vm: AppViewModel, showRail: Boolean, twoPane: Boolean, content: @Composable () -> Unit) {
    Row(Modifier.fillMaxSize()) {
        // A note, Ask or any other screen opened over the tabs has the whole window.
        if (showRail) {
            NavigationRail(header = { if (!vm.picking) NewNoteButton(vm, twoPane) }) {
                Spacer(Modifier.weight(1f))
                TABS.forEach { item ->
                    val selected = vm.tab == item.tab
                    NavigationRailItem(
                        selected = selected,
                        onClick = { if (selected) vm.reselectTab() else vm.selectTab(item.tab) },
                        icon = { Icon(if (selected) item.selectedIcon else item.icon, null) },
                        label = { Text(item.label()) },
                    )
                }
                Spacer(Modifier.weight(1f))
            }
        }
        Box(Modifier.weight(1f).fillMaxHeight()) { content() }
    }
}

/** One tab of the phone's bar. */
@Composable
private fun RowScope.Tab(vm: AppViewModel, item: TabItem) {
    val selected = vm.tab == item.tab
    NavigationBarItem(
        selected = selected,
        onClick = { if (selected) vm.reselectTab() else vm.selectTab(item.tab) },
        icon = { Icon(if (selected) item.selectedIcon else item.icon, null) },
        label = { Text(item.label()) },
    )
}

/** New note: a plus in a circle, on every screen size. In a phone's bar, or in a list's corner. */
@Composable
fun NewNoteButton(vm: AppViewModel, twoPane: Boolean) {
    FloatingActionButton(onClick = { vm.createNote(twoPane) }, shape = CircleShape) {
        Icon(Icons.Filled.Add, tr("New note"))
    }
}

@Composable
private fun Screens(vm: AppViewModel, screen: Screen, twoPane: Boolean, nav: Nav) {
    val distance = with(LocalDensity.current) { 64.dp.roundToPx() }
    val sign = if (LocalLayoutDirection.current == LayoutDirection.Rtl) -1 else 1
    AnimatedContent(
        targetState = screen,
        // The route alone: a rotation that drops the notes under a mind map changes the depth,
        // and must not open the mind map again (losing its undo and selection).
        contentKey = { it.route },
        transitionSpec = {
            val forward = targetState.depth >= initialState.depth
            val step = if (forward) distance * sign else -distance * sign
            (slideInHorizontally(tween(350, easing = Emphasized)) { step } + fadeIn(tween(200, delayMillis = 60)))
                .togetherWith(slideOutHorizontally(tween(350, easing = Emphasized)) { -step } + fadeOut(tween(120)))
        },
        label = "screens",
    ) { shown ->
        val route = shown.route
        if (route == null) Tabs(vm, twoPane, nav) else RouteScreen(vm, route, twoPane)
    }
}

@Composable
private fun Tabs(vm: AppViewModel, twoPane: Boolean, nav: Nav) {
    // New note is in the phone's bar or the rail; elsewhere the list keeps it in its corner.
    val listButton = nav == Nav.OTHER
    Crossfade(vm.tab, animationSpec = tween(220), label = "tabs") { tab ->
        when (tab) {
            Tab.NOTES -> if (twoPane) {
                NotesTwoPane(vm, listButton)
            } else {
                NoteListScreen(vm, twoPane = false, docked = nav == Nav.BAR, newNoteButton = listButton)
            }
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
        Route.WifiSync -> WifiSyncScreen(vm, back)
    }
}

/** The list and the open note side by side, on a wide screen. */
@Composable
private fun NotesTwoPane(vm: AppViewModel, newNoteButton: Boolean) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val listWidth = (maxWidth * 0.38f).coerceIn(320.dp, 440.dp)
        Row(Modifier.fillMaxSize()) {
            NoteListScreen(vm, twoPane = true, newNoteButton = newNoteButton, modifier = Modifier.width(listWidth).fillMaxHeight())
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
