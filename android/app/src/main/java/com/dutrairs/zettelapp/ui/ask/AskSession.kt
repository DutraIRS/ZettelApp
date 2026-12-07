package com.dutrairs.zettelapp.ui.ask

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.viewModelScope
import com.dutrairs.zettelapp.core.AskProgress
import com.dutrairs.zettelapp.core.AskSetup
import com.dutrairs.zettelapp.core.AskSource
import com.dutrairs.zettelapp.core.AskStarted
import com.dutrairs.zettelapp.core.AskTested
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.CoreException
import com.dutrairs.zettelapp.core.Created
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.Rendered
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Ask your notes: the question, the notes sent with it and the answer as it streams in.
 *
 * The core streams the answer in a thread of its own (mobile.py's ask_start); this reads it
 * every few hundred milliseconds and renders it as a note is rendered. Held by the view model,
 * so an answer still coming survives a rotation or a look at another screen.
 */
class AskSession(private val vm: AppViewModel) {
    var setup by mutableStateOf<AskSetup?>(null)
        private set
    var question by mutableStateOf("")

    /** The note the question is about, sent first; null to search the whole vault. */
    var about by mutableStateOf<AskSource?>(null)

    /** What the screen asks of the person before sending: none, the privacy notice or a review. */
    sealed interface Pending {
        data object Privacy : Pending
        data class Review(val notes: List<AskSource>) : Pending
        data object Settings : Pending
    }

    var pending by mutableStateOf<Pending?>(null)

    var state by mutableStateOf(IDLE)
        private set
    var answer by mutableStateOf("")
        private set
    var html by mutableStateOf("")
        private set
    var error by mutableStateOf("")
        private set
    var status by mutableStateOf("")
        private set
    var sources by mutableStateOf<List<AskSource>>(emptyList())
        private set
    var saved by mutableStateOf<String?>(null)
        private set

    private var job: String? = null
    private var polling: Job? = null

    val running: Boolean get() = state == RUNNING

    fun load() = vm.launchCore { setup = Core.call("ask_setup") }

    /**
     * Ask [provider] with [model] at [baseUrl] ("" for its own) from now on; [key], when given,
     * replaces its saved key ("" forgets it).
     */
    fun configure(provider: String, model: String, baseUrl: String, key: String?) = vm.launchCore {
        setup = Core.call("set_ask_provider", "provider" to provider, "model" to model, "base_url" to baseUrl)
        if (key != null) {
            setup = Core.call("set_api_key", "provider" to provider, "key" to key)
            vm.say(if (key.isBlank()) tr("API key removed.") else tr("API key saved."))
        }
    }

    /** Keep [key] as one of [provider]'s keys, named [label], and ask with it from now on. */
    fun addKey(provider: String, label: String, key: String) = vm.launchCore {
        setup = Core.call("add_api_key", "provider" to provider, "label" to label, "key" to key)
        vm.say(tr("API key saved."))
    }

    fun renameKey(provider: String, id: String, label: String) = vm.launchCore {
        setup = Core.call("rename_api_key", "provider" to provider, "key_id" to id, "label" to label)
    }

    fun useKey(provider: String, id: String) = vm.launchCore {
        setup = Core.call("use_api_key", "provider" to provider, "key_id" to id)
    }

    fun deleteKey(provider: String, id: String) = vm.launchCore {
        setup = Core.call("delete_api_key", "provider" to provider, "key_id" to id)
        vm.say(tr("API key removed."))
    }

    /** How much Claude thinks first, and how many notes go with a question at most. */
    fun setOptions(effort: String, limit: Int) = vm.launchCore {
        setup = Core.call("set_ask_options", "effort" to effort, "limit" to limit)
    }

    /** Reach [provider] with its key in use, as the desktop's Test connection: what it said. */
    suspend fun test(provider: String, model: String, baseUrl: String): String = try {
        Core.call<AskTested>("ask_test", "provider" to provider, "model" to model, "base_url" to baseUrl).text
    } catch (e: CoreException) {
        tr("Failed: {error}", "error" to (e.message ?: ""))
    }

    fun setReview(on: Boolean) = vm.launchCore {
        setup = Core.call("set_ask_options", "review" to on)
    }

    /**
     * Ask the question: first a key, then the privacy notice (until it is dismissed for good),
     * then the notes to send, reviewed by the person when they asked to review them.
     */
    fun ask(acknowledged: Boolean = false) {
        val text = question.trim()
        val current = setup ?: return
        if (text.isEmpty() || running) return
        val provider = current.current
        if (provider == null || (provider.requiresKey && !provider.hasKey)) {
            pending = Pending.Settings
            return
        }
        if (!current.privacyAcknowledged && !acknowledged) {
            pending = Pending.Privacy
            return
        }
        vm.launchCore {
            val notes: List<AskSource> = Core.call("ask_context", "question" to text, "note_id" to (about?.id ?: ""))
            if (current.review && notes.isNotEmpty()) pending = Pending.Review(notes) else start(text, notes)
        }
    }

    /** The privacy notice was accepted; [forGood] if it is not to be shown again. */
    fun acknowledge(forGood: Boolean) {
        pending = null
        if (forGood) {
            vm.launchCore {
                setup = Core.call("set_ask_options", "privacy_acknowledged" to true)
                ask(acknowledged = true)
            }
        } else {
            ask(acknowledged = true)
        }
    }

    /** The review was done: send [notes], those left ticked. */
    fun send(notes: List<AskSource>) {
        pending = null
        val text = question.trim()
        if (text.isNotEmpty()) vm.launchCore { start(text, notes) }
    }

    private suspend fun start(text: String, notes: List<AskSource>) {
        polling?.cancel()
        val started: AskStarted = Core.call("ask_start", "question" to text, "note_ids" to notes.map { it.id })
        job = started.job
        sources = notes.take(started.sent)
        answer = ""
        html = ""
        error = ""
        saved = null
        state = RUNNING
        status = tr("Asking {label} ({len} notes sent)…", "label" to started.provider, "len" to started.sent)
        polling = vm.viewModelScope.launch { poll(started.job) }
    }

    private suspend fun poll(id: String) {
        var shown = ""
        while (true) {
            delay(POLL_MS)
            val progress: AskProgress = try {
                Core.call("ask_poll", "job" to id)
            } catch (e: CoreException) {
                AskProgress(state = FAILED, error = e.message ?: "")
            }
            if (id != job) return
            if (progress.text != shown) {
                shown = progress.text
                answer = shown
                html = runCatching { Core.call<Rendered>("render", "text" to shown).html }.getOrDefault(html)
            }
            if (progress.state != RUNNING) {
                finish(progress)
                return
            }
        }
    }

    private fun finish(progress: AskProgress) {
        state = progress.state
        error = progress.error
        status = when (progress.state) {
            DONE -> tr("Answer complete.")
            STOPPED -> tr("Stopped.")
            else -> tr("Could not get an answer.")
        }
    }

    fun stop() {
        val id = job ?: return
        vm.launchCore { Core.call<Ok>("ask_stop", "job" to id) }
    }

    /** Keep the answer as a note tagged #ai-answer, its sources cited; opened afterwards. */
    fun save(open: (String) -> Unit) {
        val id = job ?: return
        saved?.let { open(it); return }
        vm.launchCore {
            val note: Created = Core.call("ask_save", "job" to id)
            saved = note.id
            vm.refreshAll()
            vm.say(tr("Saved as a note."))
            open(note.id)
        }
    }

    companion object {
        const val IDLE = "idle"
        const val RUNNING = "running"
        const val DONE = "done"
        const val STOPPED = "stopped"
        const val FAILED = "failed"
        private const val POLL_MS = 300L
    }
}
