package com.dutrairs.zettelapp.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Mirrors of the JSON zettelapp/mobile.py returns. Field names follow Python's.

@Serializable
data class StartInfo(
    val app: String,
    val version: String,
    val language: String,
    val rtl: Boolean = false,
    val vault: String,
    @SerialName("vault_name") val vaultName: String = "",
    val assets: String,
    val notes: Int = 0,
)

/** The adventure (core/quest.py), told for a phone, and where the reader is in it. */
@Serializable
data class QuestInfo(
    val title: String,
    val prologue: String,
    @SerialName("prologue_image") val prologueImage: String = "",
    val finale: String,
    @SerialName("finale_image") val finaleImage: String = "",
    val chapters: List<QuestChapter>,
    val state: String = "",
    val chapter: String = "",
    val clues: List<String> = emptyList(),
)

@Serializable
data class QuestChapter(
    val key: String,
    val title: String,
    val story: String,
    val task: String,
    val hint: String,
    val clue: String,
    val page: String = "",
    val image: String = "",
)

@Serializable
data class QuestChecked(val solved: Boolean = false)

/** One of the vaults on this phone. */
@Serializable
data class VaultEntry(val name: String, val path: String, val current: Boolean = false)

@Serializable
data class VaultOpened(val vault: String, @SerialName("vault_name") val vaultName: String = "")

@Serializable
data class NoteRow(
    val id: String,
    val title: String,
    val snippet: String = "",
    val tags: List<String> = emptyList(),
    val created: String = "",
    val modified: String = "",
    val links: Int = 0,
    val cards: Int = 0,
    val image: String = "",
    /** It has an alarm still to go off, or one gone off. */
    val alarm: Boolean = false,
    /** A search found it by its meaning alone. */
    val meaning: Boolean = false,
)

@Serializable
data class NoteDoc(
    val id: String,
    val title: String,
    val body: String,
    val tags: List<String> = emptyList(),
    @SerialName("manual_tags") val manualTags: List<String> = emptyList(),
    val url: String = "",
    val image: String = "",
    val created: String = "",
    val modified: String = "",
    val deleted: Boolean = false,
    @SerialName("has_mindmap") val hasMindmap: Boolean = false,
    /** When it reminds the user of it (UTC ISO), or "". */
    val alarm: String = "",
)

@Serializable
data class Rendered(
    val html: String,
    val mindmap: String = "",
    val image: String = "",
    val justify: Boolean = false,
    @SerialName("line_spacing") val lineSpacing: Int = 160,
    @SerialName("paragraph_spacing") val paragraphSpacing: Int = 80,
)

@Serializable
data class LinkedNote(
    val id: String,
    val title: String,
    val type: String,
    val label: String,
    val color: String,
    @SerialName("from_text") val fromText: Boolean = false,
    val outgoing: Boolean = true,
    val via: String = "", // the notes in between, for a link that follows from others
    val unknown: String = "", // the name it was written with, when no link type has it
)

@Serializable
data class Card(
    val id: Int? = null,
    val front: String,
    val back: String = "",
    val kind: String = "basic",
    @SerialName("from_text") val fromText: Boolean = false,
    @SerialName("text_front") val textFront: String = front, // as written: a cloze keeps its {{c1::…}}
    @SerialName("text_back") val textBack: String = back,
)

@Serializable
data class NoteDetails(
    val links: List<LinkedNote> = emptyList(),
    val backlinks: List<LinkedNote> = emptyList(),
    val implied: List<LinkedNote> = emptyList(), // what the links of transitive types imply
    @SerialName("implied_cut") val impliedCut: Boolean = false, // there are more than these
    val cards: List<Card> = emptyList(),
)

@Serializable
data class Suggestion(
    val id: String,
    val title: String,
    val probability: Double,
    val reasons: List<String> = emptyList(),
)

@Serializable
data class LinkType(
    val id: String,
    val label: String,
    @SerialName("inverse_label") val inverseLabel: String = "",
    val color: String = "#898781",
    val directed: Boolean = true,
    val builtin: Boolean = false,
    @SerialName("line_style") val lineStyle: String = "solid",
    val arrow: String = "triangle",
    @SerialName("start_arrow") val startArrow: String = "none",
    val transitive: Boolean = false, // A to B and B to C also mean A to C
    val count: Int = 0,
)

/** A link type the text can name: what to write for it, and its [type]'s id. */
@Serializable
data class TypeChoice(val insert: String, val label: String, val type: String)

/** What the editor offers at the cursor for link types (mobile.py, link_type_help). */
@Serializable
data class TypeHelp(
    val choices: List<TypeChoice> = emptyList(),
    val create: String = "",
    @SerialName("create_label") val createLabel: String = "",
    @SerialName("create_tail") val createTail: String = "",
    val back: Int = 0,
    val ahead: Int = 0,
)

@Serializable
data class TagCount(val tag: String, val count: Int)

@Serializable
data class TagRelation(val source: String, val target: String, val type: String)

@Serializable
data class TitleMatch(val id: String, val title: String, val link: String = title)

@Serializable
data class ResolvedLink(val id: String = "", @SerialName("new_title") val newTitle: String = "")

@Serializable
data class GraphNode(
    val id: String,
    val title: String,
    val tags: List<String> = emptyList(),
    val x: Float,
    val y: Float,
    val z: Float = 0.5f, // in a 3D layout
    val degree: Int = 0,
    val group: Int? = null, // its colour: an index in GraphData.groups
    val extra: List<Int> = emptyList(), // further groups it belongs to (overlapping groups)
)

@Serializable
data class GraphEdge(val src: String, val dst: String, val type: String, val implied: Boolean = false)

@Serializable
data class GraphData(
    val nodes: List<GraphNode> = emptyList(),
    val edges: List<GraphEdge> = emptyList(),
    val types: List<LinkType> = emptyList(),
    val groups: List<String> = emptyList(), // the groups' names, in the palette's order
    val quality: String = "", // how the groups were made, and how well
    val dims: Int = 2,
) {
    /** The links the notes have, without those that only follow from them. */
    val ownEdges get() = edges.filterNot { it.implied }
}

@Serializable
data class QuizMode(val id: String, val label: String)

@Serializable
data class ReviewHome(val due: Int, val total: Int, val notes: Int, val modes: List<QuizMode>, val tags: List<TagCount> = emptyList())

@Serializable
data class Question(
    val kind: String,
    val prompt: String,
    val answer: String,
    @SerialName("answer_text") val answerText: String = "",
    @SerialName("note_id") val noteId: String,
    @SerialName("note_title") val noteTitle: String,
    @SerialName("card_id") val cardId: Int? = null,
    val choices: List<String> = emptyList(),
    val correct: Int = -1,
    @SerialName("in_place") val inPlace: Boolean = false,
    val intervals: Map<String, Int> = emptyMap(),
)

@Serializable
data class Graded(val interval: Int, val due: String)

@Serializable
data class TypedVerdict(val score: Double, val verdict: String)

@Serializable
data class MonthCount(val month: String, val count: Int)

@Serializable
data class TypeCount(val type: String, val label: String, val color: String, val count: Int)

@Serializable
data class NoteCount(val id: String, val title: String, val count: Int = 0)

@Serializable
data class Insights(
    val notes: Int,
    val links: Int,
    val tags: Int,
    val unlinked: Int,
    val cards: Int,
    val due: Int,
    val words: Int = 0,
    val months: List<MonthCount> = emptyList(),
    @SerialName("top_tags") val topTags: List<TagCount> = emptyList(),
    @SerialName("links_by_type") val linksByType: List<TypeCount> = emptyList(),
    val hubs: List<NoteCount> = emptyList(),
    val orphans: List<NoteCount> = emptyList(),
)

/** A topic of Insights: a cluster's number and keywords, and how many notes it holds. */
@Serializable
data class Topic(val label: String, val count: Int)

@Serializable
data class DegreeColumn(val label: String, val count: Int)

@Serializable
data class NoteShare(val id: String, val title: String, val share: Double)

@Serializable
data class PowerLaw(val alpha: Double, @SerialName("k_min") val kMin: Int, val ks: Double)

/** Insights' Network section, as the desktop's. */
@Serializable
data class NetworkInsights(
    val parts: Int = 0,
    val largest: Double = 0.0,
    val clustering: Double = 0.0,
    val transitivity: Double = 0.0,
    @SerialName("power_law") val powerLaw: PowerLaw? = null,
    val degrees: List<DegreeColumn> = emptyList(),
    val bridges: List<NoteShare> = emptyList(),
    val central: List<NoteShare> = emptyList(),
)

@Serializable
data class ImageAdded(val name: String, val markdown: String)

@Serializable
data class Ok(val ok: Boolean = true)

/** A typed tag as the vault will store it. */
@Serializable
data class TagName(val tag: String = "")

/** Whether finishing a rename rewrote any other note's [[link]]. */
@Serializable
data class Followed(val changed: Boolean = false)

@Serializable
data class Exported(val notes: Int = 0, val links: Int = 0, val cards: Int = 0, val images: Int = 0)

/** A desktop export format: its key, name, file extension and what it is for. */
@Serializable
data class ExportFormat(val key: String, val label: String, val extension: String, val description: String)

/** What to export: a format, and all notes, a tag's, or a note and those [depth] links [around] it. */
data class ExportRequest(
    val format: String,
    val extension: String,
    val around: String? = null,
    val depth: Int = 2,
    val tag: String? = null,
)

@Serializable
data class BackupInfo(val enabled: Boolean = true, val keep: Int = 10, val copies: Int = 0, val last: String = "", val name: String = "")

@Serializable
data class Imported(
    val notes: Int = 0,
    val links: Int = 0,
    val cards: Int = 0,
    val images: Int = 0,
    val skipped: Int = 0,
    val warnings: List<String> = emptyList(),
    val opened: String? = null,
)

/** What an Anki package holds (core/anki_import.py summarize), for its import screen. */
@Serializable
data class AnkiSummary(
    val name: String = "",
    val notes: Int = 0,
    val cards: Int = 0,
    val suspended: Int = 0,
    val scheduled: Int = 0,
    val decks: List<AnkiDeck> = emptyList(),
    val types: List<AnkiNoteType> = emptyList(),
)

@Serializable
data class AnkiDeck(val id: Long, val name: String, val notes: Int = 0)

/**
 * A note type: its fields and card templates, with the fields each template's question shows
 * and those its answer adds ([asks]), the cards made from each template, and the default choices.
 */
@Serializable
data class AnkiNoteType(
    val id: Long,
    val name: String,
    val cloze: Boolean = false,
    val fields: List<String> = emptyList(),
    val templates: List<String> = emptyList(),
    val asks: List<List<List<String>>> = emptyList(),
    val notes: Int = 0,
    val cards: List<Int> = emptyList(),
    val defaults: AnkiTypeChoice = AnkiTypeChoice(),
)

/** What a note of one type becomes: [title] is a field's number, or -1 for its first card's question. */
@Serializable
data class AnkiTypeChoice(
    val title: Int = 0,
    val body: List<Int> = emptyList(),
    val labels: Boolean = false,
    val cards: List<Int> = emptyList(),
)

/** One note as it will come in; [body] and the cards are HTML. */
@Serializable
data class AnkiPreview(
    val index: Int = 0,
    val count: Int = 0,
    val title: String = "",
    val body: String = "",
    val tags: List<String> = emptyList(),
    val cards: List<AnkiPreviewCard> = emptyList(),
)

@Serializable
data class AnkiPreviewCard(val front: String = "", val back: String = "")

/** One idea of a note's mind map; [note] is the note it is linked to, if any. */
@Serializable
data class MindNode(
    val id: String,
    val text: String = "",
    val children: List<MindNode> = emptyList(),
    val note: String? = null,
)

@Serializable
data class MindMapInfo(
    val root: MindNode? = null,
    @SerialName("max_nodes") val maxNodes: Int = 2000,
    @SerialName("max_depth") val maxDepth: Int = 40,
)

@Serializable
data class MindMapSaved(val root: MindNode? = null)

/** A map built from a note's links, not saved yet; [leftOut] links found no room in it. */
@Serializable
data class MindMapFromLinks(
    val root: MindNode,
    @SerialName("left_out") val leftOut: Int = 0,
    val limit: Int = 2000,
)

@Serializable
data class FreeMindText(val text: String)

@Serializable
data class MindMapNotes(val created: List<String> = emptyList(), val root: MindNode? = null)

/** One version of a note in its history, newest first. */
@Serializable
data class NoteVersion(
    val id: Long,
    val at: String,
    val who: String,
    val what: String,
    val current: Boolean = false,
    val restorable: Boolean = false,
)

/** What one change did: a summary, and the text as runs of "=" kept, "-" removed, "+" added. */
@Serializable
data class VersionDetail(
    val title: String = "",
    val summary: List<String> = emptyList(),
    val runs: List<List<String>> = emptyList(),
)

@Serializable
data class ActivityRow(
    val id: Long,
    val at: String,
    val who: String,
    val what: String,
    val undone: Boolean = false,
    val conflict: Boolean = false,
    val batch: String = "",
    @SerialName("can_undo") val canUndo: Boolean = false,
    val note: String = "",
)

@Serializable
data class ActivityLog(val rows: List<ActivityRow> = emptyList(), val conflicts: Int = 0)

/** A synced edit that replaced one made here; [runs] go from yours to theirs. */
@Serializable
data class SyncConflict(
    val id: Long,
    val at: String,
    val note: String,
    val title: String,
    val runs: List<List<String>> = emptyList(),
)

@Serializable
data class Count(val count: Int = 0)

@Serializable
data class AskProvider(
    val id: String,
    val label: String,
    @SerialName("has_key") val hasKey: Boolean = false,
    @SerialName("default_model") val defaultModel: String = "",
    val models: List<String> = emptyList(),
    @SerialName("key_url") val keyUrl: String = "",
    /** False for a local model (Ollama), which takes an address instead. */
    @SerialName("requires_key") val requiresKey: Boolean = true,
    @SerialName("base_url") val baseUrl: String = "",
    /** The keys saved for it, by name; the one in use is [ApiKey.active]. */
    val keys: List<ApiKey> = emptyList(),
)

@Serializable
data class ApiKey(val id: String, val label: String, val active: Boolean = false)

/** How much Claude thinks before answering, as the desktop names it. */
@Serializable
data class Effort(val id: String, val label: String)

@Serializable
data class AskTested(val text: String = "")

@Serializable
data class AskSetup(
    val provider: String,
    val model: String = "",
    /** The chosen provider's address when not its own ("" for the default). */
    @SerialName("base_url") val baseUrl: String = "",
    val providers: List<AskProvider> = emptyList(),
    @SerialName("keys_persist") val keysPersist: Boolean = false,
    @SerialName("privacy_acknowledged") val privacyAcknowledged: Boolean = false,
    val review: Boolean = false,
    val limit: Int = 8,
    val effort: String = "medium",
    val efforts: List<Effort> = emptyList(),
) {
    val current: AskProvider? get() = providers.firstOrNull { it.id == provider }
}

@Serializable
data class AskSource(val id: String, val title: String)

@Serializable
data class AskStarted(val job: String, val provider: String = "", val sent: Int = 0)

@Serializable
data class AskProgress(val text: String = "", val state: String = "stopped", val error: String = "")

@Serializable
data class Created(val id: String)

@Serializable
data class AnkiSent(val added: Int = 0, val updated: Int = 0, val failed: Int = 0, val errors: List<String> = emptyList())

@Serializable
data class SyncVault(val id: String, val devices: Int = 0, val notes: Int = 0)

@Serializable
data class SyncCheck(
    val joined: Boolean = false,
    val others: List<SyncVault> = emptyList(),
    @SerialName("own_notes") val ownNotes: Int = 0,
)

@Serializable
data class SyncJoined(val removed: Int = 0, val renumbered: Int = 0, val backup: String = "")

@Serializable
data class SyncRound(
    val exported: Int = 0,
    val imported: Int = 0,
    val conflicts: Int = 0,
    val peers: Int = 0,
    @SerialName("own_log") val ownLog: String = "",
    val have: List<String> = emptyList(),
    val need: List<String> = emptyList(),
    val assets: String = "",
)

/** How many of the staged pictures were what their names say, and are in the vault now. */
@Serializable
data class SyncPictures(val received: Int = 0)

/** A source link as the core would save it, or why it can't be one. */
@Serializable
data class SourceCheck(val url: String? = null, val error: String = "")

// --- sync over Wi-Fi ---------------------------------------------------------------

/** The core serves this vault's logs: what the app announces on the network. */
@Serializable
data class WifiStarted(val port: Int, val device: String, val ref: String)

/**
 * A paired device, and the address it was last reached at. [guessable]: an older version paired
 * them, with a key someone on the network could have worked out, so pairing again is offered.
 */
@Serializable
data class WifiPeer(
    val device: String,
    val name: String = "",
    val address: String = "",
    val port: Int = 0,
    val guessable: Boolean = false,
)

/**
 * A device that paired with this phone: it typed the code shown here, or this phone typed its.
 * When it keeps another vault, [offer] says whether this phone is the one asked to join it
 * (of two phones, only the one that typed the code is).
 */
@Serializable
data class WifiPaired(
    val device: String,
    val name: String = "",
    @SerialName("other_vault") val otherVault: Boolean = false,
    val offer: Boolean = true,
)

@Serializable
data class WifiStatus(
    val running: Boolean = false,
    val peers: List<WifiPeer> = emptyList(),
    val code: String = "",
    val paired: List<WifiPaired> = emptyList(),
)

@Serializable
data class WifiCode(val code: String = "")

/** What joining a paired device's vault would mean: its notes, and this phone's own. */
@Serializable
data class WifiOffer(val notes: Int = 0, @SerialName("own_notes") val ownNotes: Int = 0)

@Serializable
data class WifiRound(
    val exported: Int = 0,
    val imported: Int = 0,
    val conflicts: Int = 0,
    val name: String = "",
    // after joining a vault, the core serves the new one: announce it
    val port: Int = 0,
    val device: String = "",
    val ref: String = "",
)
