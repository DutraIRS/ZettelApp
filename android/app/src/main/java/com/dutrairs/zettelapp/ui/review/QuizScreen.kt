package com.dutrairs.zettelapp.ui.review

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.Celebration
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Cancel
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.fromHtml
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.ui.components.AppSnackbarHost
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Graded
import com.dutrairs.zettelapp.core.Question
import com.dutrairs.zettelapp.core.TypedVerdict
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.core.trn
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Route
import com.dutrairs.zettelapp.ui.components.EmptyState
import com.dutrairs.zettelapp.ui.components.Loading
import kotlinx.coroutines.launch

/** HTML from the core's renderer as styled text (cards and questions are short). */
fun html(text: String): AnnotatedString {
    // fromHtml ends a paragraph with a line break, which would leave an empty line on the card.
    val parsed = AnnotatedString.fromHtml(text.trim())
    return parsed.subSequence(0, parsed.text.trimEnd().length)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun QuizScreen(vm: AppViewModel, route: Route.Quiz, onClose: () -> Unit) {
    var questions by remember { mutableStateOf<List<Question>?>(null) }
    var index by remember { mutableIntStateOf(0) }
    var right by remember { mutableIntStateOf(0) }
    LaunchedEffect(route) {
        questions = try {
            Core.call(
                "start_quiz",
                "mode" to route.mode,
                "count" to route.count,
                "note_ids" to route.noteIds,
                "due_only" to route.dueOnly,
                "around" to route.around,
                "depth" to route.depth,
                "tag" to route.tag,
            )
        } catch (e: CoreException) {
            vm.say(e.message ?: ""); emptyList()
        }
    }
    val all = questions
    Scaffold(
        snackbarHost = { AppSnackbarHost() },
        contentWindowInsets = WindowInsets(0),
        topBar = {
            TopAppBar(
                navigationIcon = { IconButton(onClick = onClose) { Icon(Icons.Filled.Close, tr("End the session")) } },
                title = {
                    if (all != null && all.isNotEmpty() && index < all.size) {
                        Text("${index + 1} / ${all.size}", style = MaterialTheme.typography.titleMedium)
                    }
                },
            )
        },
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when {
                all == null -> Loading()
                all.isEmpty() -> EmptyState(
                    Icons.Outlined.Celebration,
                    tr("Nothing to review"),
                    tr("There are no questions to ask from these notes yet."),
                ) { TextButton(onClick = onClose) { Text(tr("Close")) } }
                index >= all.size -> Summary(all.size, right, all.first().kind == "flashcard", onClose)
                else -> Column(Modifier.fillMaxSize()) {
                    LinearProgressIndicator(
                        progress = { index.toFloat() / all.size },
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
                    )
                    QuestionView(vm, all[index], key = index) { correct ->
                        if (correct) right++
                        index++
                        if (index >= all.size) vm.refreshAll()
                    }
                }
            }
        }
    }
}

@Composable
private fun QuestionView(vm: AppViewModel, q: Question, key: Int, onNext: (Boolean) -> Unit) {
    var revealed by remember(key) { mutableStateOf(false) }
    var chosen by remember(key) { mutableStateOf<Int?>(null) }
    var typed by remember(key) { mutableStateOf("") }
    var verdict by remember(key) { mutableStateOf<TypedVerdict?>(null) }
    val scope = rememberCoroutineScope()

    Column(Modifier.fillMaxSize().imePadding()) {
        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                q.noteTitle,
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.widthIn(max = 640.dp).fillMaxWidth(),
            )
            Spacer(Modifier.height(12.dp))
            Card(
                shape = RoundedCornerShape(28.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerHigh),
                modifier = Modifier.widthIn(max = 640.dp).fillMaxWidth(),
            ) {
                Column(Modifier.padding(24.dp)) {
                    val showAnswerInPlace = revealed && q.inPlace
                    Text(
                        html(if (showAnswerInPlace) q.answer else q.prompt),
                        style = MaterialTheme.typography.titleLarge,
                    )
                    AnimatedVisibility(visible = revealed && !q.inPlace && q.kind == "flashcard") {
                        Column {
                            Spacer(Modifier.height(16.dp))
                            androidx.compose.material3.HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                            Spacer(Modifier.height(16.dp))
                            Text(html(q.answer), style = MaterialTheme.typography.bodyLarge)
                        }
                    }
                }
            }
            if (q.kind == "choice") {
                Spacer(Modifier.height(16.dp))
                Column(Modifier.widthIn(max = 640.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    q.choices.forEachIndexed { i, choice ->
                        val state = when {
                            chosen == null -> null
                            i == q.correct -> true
                            i == chosen -> false
                            else -> null
                        }
                        ChoiceButton(choice, state, enabled = chosen == null) { chosen = i }
                    }
                }
            }
            if (q.kind == "typed") {
                Spacer(Modifier.height(16.dp))
                OutlinedTextField(
                    value = typed,
                    onValueChange = { typed = it },
                    label = { Text(tr("Your answer")) },
                    enabled = verdict == null,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = {
                        scope.launch { verdict = runCatching { Core.call<TypedVerdict>("check_typed", "given" to typed, "expected" to q.answerText) }.getOrNull() }
                    }),
                    modifier = Modifier.widthIn(max = 640.dp).fillMaxWidth(),
                )
                verdict?.let { v ->
                    val good = v.score >= 0.8
                    Spacer(Modifier.height(12.dp))
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.widthIn(max = 640.dp).fillMaxWidth()) {
                        Icon(
                            if (good) Icons.Outlined.CheckCircle else Icons.Outlined.Cancel,
                            null,
                            tint = if (good) Color(0xFF1BAF7A) else MaterialTheme.colorScheme.error,
                        )
                        Spacer(Modifier.size(8.dp))
                        Column {
                            Text(v.verdict, style = MaterialTheme.typography.titleSmall)
                            Text(q.answerText, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
        // The answer buttons, at the bottom where the thumb is.
        Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.widthIn(max = 640.dp).fillMaxWidth()) {
                when {
                    q.kind == "flashcard" && !revealed -> Button(
                        onClick = { revealed = true },
                        modifier = Modifier.fillMaxWidth().height(56.dp),
                    ) { Text(tr("Show answer")) }
                    q.kind == "flashcard" -> GradeButtons(q.intervals) { grade ->
                        val card = q.cardId
                        if (card != null) vm.launchCore { Core.call<Graded>("grade_card", "card_id" to card, "grade" to grade) }
                        onNext(grade != "again")
                    }
                    q.kind == "choice" -> Button(
                        onClick = { onNext(chosen == q.correct) },
                        enabled = chosen != null,
                        modifier = Modifier.fillMaxWidth().height(56.dp),
                    ) { Text(tr("Next")) }
                    else -> if (verdict == null) Button(
                        onClick = {
                            scope.launch { verdict = runCatching { Core.call<TypedVerdict>("check_typed", "given" to typed, "expected" to q.answerText) }.getOrNull() }
                        },
                        enabled = typed.isNotBlank(),
                        modifier = Modifier.fillMaxWidth().height(56.dp),
                    ) { Text(tr("Check")) } else Button(
                        onClick = { onNext((verdict?.score ?: 0.0) >= 0.8) },
                        modifier = Modifier.fillMaxWidth().height(56.dp),
                    ) { Text(tr("Next")) }
                }
            }
        }
    }
}

@Composable
private fun ChoiceButton(text: String, state: Boolean?, enabled: Boolean, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val good = Color(0xFF1BAF7A)
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(
            if (state != null) 2.dp else 1.dp,
            when (state) { true -> good; false -> colors.error; null -> colors.outlineVariant },
        ),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = when (state) { true -> good.copy(alpha = 0.12f); false -> colors.errorContainer; null -> Color.Transparent },
            disabledContentColor = colors.onSurface,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text(text, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp))
    }
}

/** Again, Hard, Good and Easy, each saying when the card comes back (the desktop's SM-2). */
@Composable
private fun GradeButtons(intervals: Map<String, Int>, onGrade: (String) -> Unit) {
    val labels = listOf("again" to tr("Again"), "hard" to tr("Hard"), "good" to tr("Good"), "easy" to tr("Easy"))
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
        labels.forEach { (grade, label) ->
            val days = intervals[grade] ?: 0
            val content: @Composable () -> Unit = {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(label, maxLines = 1)
                    Text(trn("{n} day", "{n} days", days), style = MaterialTheme.typography.labelSmall, maxLines = 1)
                }
            }
            val mod = Modifier.weight(1f).height(64.dp)
            when (grade) {
                "good" -> Button(onClick = { onGrade(grade) }, modifier = mod, contentPadding = ButtonDefaults.TextButtonContentPadding) { content() }
                "again" -> OutlinedButton(onClick = { onGrade(grade) }, modifier = mod, contentPadding = ButtonDefaults.TextButtonContentPadding) { content() }
                else -> FilledTonalButton(onClick = { onGrade(grade) }, modifier = mod, contentPadding = ButtonDefaults.TextButtonContentPadding) { content() }
            }
        }
    }
}

@Composable
private fun Summary(total: Int, right: Int, spaced: Boolean, onClose: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(Icons.Outlined.Celebration, null, Modifier.size(64.dp), tint = MaterialTheme.colorScheme.primary)
        Spacer(Modifier.height(16.dp))
        Text(tr("Session complete"), style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(8.dp))
        Text(
            if (spaced) trn("{n} card reviewed", "{n} cards reviewed", total)
            else tr("{right} of {total} right", "right" to right, "total" to total),
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(24.dp))
        Button(onClick = onClose) { Text(tr("Done")) }
    }
}
