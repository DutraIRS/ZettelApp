package com.dutrairs.zettelapp.ui

import android.graphics.BitmapFactory
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.QuestChecked
import com.dutrairs.zettelapp.core.QuestInfo
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.delay
import kotlinx.serialization.json.JsonObject

/** What the adventure's card shows. */
sealed interface QuestCard {
    data object Offer : QuestCard
    data class Chapter(val index: Int) : QuestCard
    data class Clue(val index: Int) : QuestCard
    data object Finale : QuestCard
}

/**
 * The desktop's adventure (zettelapp/ui/quest.py) on a phone: the same story, chapters and
 * settings; the core notices what the reader did (quest_check), the app which page is open.
 */
class QuestRunner(private val vm: AppViewModel) {
    var info by mutableStateOf<QuestInfo?>(null)
        private set
    var card by mutableStateOf<QuestCard?>(null)
        private set
    private var state by mutableStateOf("")
    private var clues by mutableStateOf(listOf<String>())

    private val chapters get() = info?.chapters.orEmpty()

    private suspend fun load(): QuestInfo {
        val told: QuestInfo = Core.call("quest")
        info = told
        state = told.state
        clues = told.clues
        return told
    }

    /** The vault is open: offer the adventure once, or bring back one that was being played. */
    suspend fun startUp() {
        card = null
        try {
            val told = load()
            when (state) {
                "" -> {
                    delay(OFFER_DELAY_MS)
                    card = QuestCard.Offer
                }
                "active" -> begin(currentIndex(told.chapter))
            }
        } catch (e: CoreException) {
            // the adventure must never stop the app
        }
    }

    /** The interface language changed: the story in the new one, the card where it was. */
    suspend fun reloadTexts() {
        if (info == null) return
        try {
            info = Core.call("quest")
        } catch (e: CoreException) {
            // the card keeps the old language
        }
    }

    private fun currentIndex(key: String) = chapters.indexOfFirst { it.key == key }.coerceAtLeast(0)

    private suspend fun put(key: String, value: Any) {
        Core.call<Ok>("put_setting", "key" to key, "value" to value)
    }

    private suspend fun setState(value: String) {
        state = value
        put(QUEST_STATE, value)
    }

    /** About ▸ the adventure: resume one being played, else the prologue. */
    fun playFromMenu() = vm.launchCore {
        val told = load()
        if (state == "active" || state == "paused") {
            setState("active")
            begin(currentIndex(told.chapter))
        } else {
            card = QuestCard.Offer
        }
    }

    fun restart() = vm.launchCore {
        if (info == null) load()
        clues = emptyList()
        put(QUEST_CLUES, clues)
        put(QUEST_CHAPTER, chapters.first().key)
        card = QuestCard.Offer
    }

    val playing get() = state == "active" || state == "paused"
    val canRestart get() = playing || state == "finished"

    fun beginAdventure() = vm.launchCore {
        clues = emptyList()
        put(QUEST_CLUES, clues)
        put(QUEST_CHAPTER, chapters.first().key)
        setState("active")
        begin(0)
    }

    fun decline() = vm.launchCore {
        if (state.isEmpty()) setState("declined")
        card = null
        vm.say(tr("You can start the adventure any time from ⋮ ▸ About ZettelApp."))
    }

    /** ✕ on a chapter or a clue: the card goes, the progress stays. */
    fun pause() = vm.launchCore {
        setState("paused")
        card = null
        vm.say(tr("The adventure is paused. Resume it any time from ⋮ ▸ About ZettelApp."))
    }

    fun close() {
        card = null
    }

    private suspend fun begin(index: Int) {
        val chapter = chapters.getOrNull(index) ?: return
        Core.call<JsonObject>("quest_begin", "key" to chapter.key)
        card = QuestCard.Chapter(index)
    }

    fun skip() = vm.launchCore {
        (card as? QuestCard.Chapter)?.let { advance(it.index, solved = false) }
    }

    /** The clue was read: the next chapter, whose probe was taken when the clue showed. */
    fun followClue() {
        val clue = card as? QuestCard.Clue ?: return
        card = QuestCard.Chapter(clue.index + 1)
    }

    /** Has the reader done what the chapter on the card asks? */
    suspend fun check() {
        val playing = card as? QuestCard.Chapter ?: return
        val chapter = chapters.getOrNull(playing.index) ?: return
        try {
            val solved = when (chapter.page) {
                "graph" -> vm.tab == Tab.GRAPH && vm.stack.isEmpty()
                "insights" -> vm.tab == Tab.INSIGHTS && vm.stack.isEmpty()
                else -> Core.call<QuestChecked>("quest_check", "key" to chapter.key).solved
            }
            if (solved && card == playing) advance(playing.index, solved = true)
        } catch (e: CoreException) {
            // the adventure must never stop the app: the next look may work
        }
    }

    private suspend fun advance(index: Int, solved: Boolean) {
        val chapter = chapters[index]
        if (solved) {
            clues = clues + chapter.key
            put(QUEST_CLUES, clues)
        }
        if (index + 1 >= chapters.size) {
            setState("finished")
            card = QuestCard.Finale
            return
        }
        val next = chapters[index + 1]
        put(QUEST_CHAPTER, next.key)
        if (!solved) {
            begin(index + 1)
            return
        }
        // The next chapter starts counting now, so what the reader does while reading counts.
        Core.call<JsonObject>("quest_begin", "key" to next.key)
        card = QuestCard.Clue(index)
    }

    /** A state per chapter for the dots: found, current, skipped or todo. */
    fun progress(current: Int): List<String> = chapters.mapIndexed { i, c ->
        when {
            c.key in clues -> "found"
            i == current -> "current"
            i < current -> "skipped"
            else -> "todo"
        }
    }

    val found get() = clues.size

    companion object {
        private const val OFFER_DELAY_MS = 900L
        const val QUEST_STATE = "quest/state"
        const val QUEST_CHAPTER = "quest/chapter"
        const val QUEST_CLUES = "quest/clues"
    }
}

/**
 * The adventure's card, above the bar; small while the keyboard is up, and once the reader goes
 * to another screen to do the task. [onHeight] tells its height, so the screens can leave it
 * room: nothing they hold (a button at the bottom, the editor's toolbar) sits under the card.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun QuestOverlay(vm: AppViewModel, modifier: Modifier = Modifier, onHeight: (Int) -> Unit = {}) {
    val quest = vm.quest
    val card = quest.card ?: return
    val info = quest.info ?: return
    var collapsed by remember(card) { mutableStateOf(false) }
    val place = vm.tab to vm.stack.size
    val shownAt = remember(card) { place }
    LaunchedEffect(place) { if (place != shownAt) collapsed = true }
    val small = collapsed || WindowInsets.isImeVisible
    // Look again whenever the page changes, and every little while (an edit, a review…), only
    // while the app is on screen.
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(card, vm.tab, vm.stack.size) {
        lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            while (true) {
                quest.check()
                delay(CHECK_MS)
            }
        }
    }
    val total = info.chapters.size
    val content: QuestContent = when (card) {
        QuestCard.Offer -> QuestContent(
            image = info.prologueImage,
            kicker = tr("An optional adventure · about 10 minutes"),
            title = info.title,
            story = info.prologue,
            primary = tr("Begin the adventure") to quest::beginAdventure,
            secondary = tr("Not now") to quest::decline,
            onClose = quest::decline,
        )
        is QuestCard.Chapter -> {
            val c = info.chapters[card.index]
            QuestContent(
                image = c.image,
                kicker = tr("Chapter {n} of {total}", "n" to card.index + 1, "total" to total),
                title = c.title,
                story = c.story,
                task = c.task,
                hint = c.hint,
                progress = quest.progress(card.index),
                secondary = tr("Skip this step") to quest::skip,
                onClose = quest::pause,
            )
        }
        is QuestCard.Clue -> QuestContent(
            image = info.chapters[card.index].image,
            kicker = tr("Chapter {n} of {total}", "n" to card.index + 1, "total" to total),
            title = tr("Clue found!"),
            story = info.chapters[card.index].clue,
            progress = quest.progress(card.index),
            primary = tr("Follow the clue") to quest::followClue,
            onClose = quest::pause,
        )
        QuestCard.Finale -> QuestContent(
            image = info.finaleImage,
            kicker = trn("You found {n} clue of {total}", "You found {n} clues of {total}", quest.found, "total" to total),
            title = tr("The prince is free!"),
            story = info.finale,
            progress = quest.progress(total),
            primary = tr("The end") to quest::close,
            onClose = quest::close,
        )
    }
    ElevatedCard(
        shape = RoundedCornerShape(24.dp),
        modifier = modifier.widthIn(max = 560.dp).fillMaxWidth().padding(horizontal = 12.dp).animateContentSize()
            .onSizeChanged { onHeight(it.height) },
    ) {
        QuestCardBody(content, small, onToggle = { collapsed = !collapsed })
    }
}

private class QuestContent(
    val image: String,
    val kicker: String,
    val title: String,
    val story: String,
    val task: String = "",
    val hint: String = "",
    val progress: List<String> = emptyList(),
    val primary: Pair<String, () -> Any>? = null,
    val secondary: Pair<String, () -> Any>? = null,
    val onClose: () -> Any,
)

@Composable
private fun QuestCardBody(content: QuestContent, small: Boolean, onToggle: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    var hint by remember(content.title) { mutableStateOf(false) }
    Column(Modifier.padding(start = 20.dp, end = 8.dp, top = 8.dp, bottom = 12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(content.kicker, style = MaterialTheme.typography.labelMedium, color = colors.primary)
                Text(
                    content.title,
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.semantics {
                        heading()
                        liveRegion = LiveRegionMode.Polite
                    },
                )
            }
            IconButton(onClick = onToggle) {
                // Each label is a literal inside tr(), so the string extractor finds both.
                if (small) Icon(Icons.Filled.ExpandLess, tr("Expand")) else Icon(Icons.Filled.ExpandMore, tr("Collapse"))
            }
            IconButton(onClick = { content.onClose() }) { Icon(Icons.Filled.Close, tr("Close")) }
        }
        if (small) {
            if (content.task.isNotEmpty()) {
                Text(content.task, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, maxLines = 2, modifier = Modifier.padding(end = 12.dp))
            }
            return@Column
        }
        Column(Modifier.heightIn(max = 300.dp).verticalScroll(rememberScrollState()).padding(end = 12.dp)) {
            QuestPicture(content.image)
            Text(content.story, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 8.dp))
            if (content.task.isNotEmpty()) {
                Surface(color = colors.secondaryContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.padding(top = 12.dp).fillMaxWidth()) {
                    Text(content.task, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, modifier = Modifier.padding(12.dp))
                }
            }
            if (content.hint.isNotEmpty()) {
                if (hint) {
                    Text(content.hint, style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant, modifier = Modifier.padding(top = 8.dp))
                } else {
                    TextButton(onClick = { hint = true }) { Text(tr("Need a hint?")) }
                }
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 8.dp, end = 12.dp)) {
            ProgressDots(content.progress, Modifier.weight(1f))
            content.secondary?.let { (label, action) -> TextButton(onClick = { action() }) { Text(label) } }
            content.primary?.let { (label, action) -> Button(onClick = { action() }) { Text(label) } }
        }
    }
}

@Composable
private fun QuestPicture(path: String) {
    if (path.isEmpty()) return
    val bitmap = remember(path) { runCatching { BitmapFactory.decodeFile(path)?.asImageBitmap() }.getOrNull() } ?: return
    Image(
        bitmap,
        contentDescription = null, // an illustration of the story told below it
        contentScale = ContentScale.Crop,
        modifier = Modifier.fillMaxWidth().height(120.dp).clip(RoundedCornerShape(16.dp)),
    )
}

@Composable
private fun ProgressDots(states: List<String>, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Row(horizontalArrangement = Arrangement.spacedBy(5.dp), modifier = modifier) {
        states.forEach { state ->
            val dot = Modifier.size(8.dp).clip(CircleShape)
            Box(
                when (state) {
                    "found" -> dot.background(colors.primary)
                    "current" -> dot.border(2.dp, colors.primary, CircleShape)
                    "skipped" -> dot.background(colors.outline)
                    else -> dot.background(colors.surfaceVariant)
                },
            )
        }
        Spacer(Modifier.size(4.dp))
    }
}

private const val CHECK_MS = 1500L
