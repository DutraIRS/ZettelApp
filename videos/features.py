"""The feature tour: about five minutes, in nine chapters. Same format as storyboard.py
(read its docstring), plus `chapter` on the beat that opens each chapter: the number and
title fill the screen for a moment, then stay as a small tag in the corner.

A chapter's first two seconds are under its title card, so its opening beat has a longer
`lead` and starts its own actions after that (u >= ~0.25).

Frames can also be named by number ("semantic/#0") in shots with few marks.

    ZETTELAPP_VIDEO=features  videos/.venv/Scripts/python.exe -I videos/narrate.py
    ZETTELAPP_VIDEO=features  .venv/Scripts/python.exe videos/compose.py
"""

from __future__ import annotations

from dataclasses import dataclass, field

LOCALE = "en"
LANG = "en-us"
VOICE_TAG = ""

TITLE = "ZettelApp: the feature tour"
SUBTITLE = "The feature tour"
VOICE = "af_heart"
SPEED = 1.08
FPS = 30
SIZE = (1920, 1080)
SENTENCE_GAP = 0.22

# Spellings checked with kokoro.tokenizer.phonemize: "ZET-el-KAHS-ten", "zoh-TAIR-oh".
PRONOUNCE = {"ZettelApp": "Zettel App", "Zettelkasten": "Zettel-kahsten", "Zotero": "Zotairo"}

CHAPTER_LEAD = 2.0  # the title card's time on screen before the voice starts


@dataclass
class Beat:
    id: str
    say: str = ""
    kind: str = "app"  # "title", "app" or "end"
    show: list = field(default_factory=list)
    play: list = field(default_factory=list)
    cam: list = field(default_factory=list)
    spots: list = field(default_factory=list)
    cursor: list = field(default_factory=list)
    chips: list = field(default_factory=list)
    wipe: tuple | None = None
    lead: float = 0.2
    tail: float = 1.0
    chapter: str = ""


BEATS = [
    Beat(
        "intro",
        "Welcome to ZettelApp, the free app for building a web of linked notes. "
        "Here's a five-minute tour of everything it can do.",
        kind="title",
        lead=1.1,
        tail=0.6,
    ),
    # 01 ---------------------------------------------------------------------------------
    Beat(
        "w_new",
        "Click New, give your note a title, and write in Markdown. "
        "A live preview renders it beside you as you type.",
        chapter="Writing notes",
        lead=CHAPTER_LEAD,
        show=[(0.0, "write/list", 0)],
        cursor=[(0.12, "list", False), (0.27, "new_button", True)],
        play=[(0.3, 0.97, "write/new", "write/body")],
        cam=[(0.0, None, 1), (0.31, "editor", 1.25)],
        spots=[
            (0.24, "new_button", "New note"),
            (0.36, "body", "Markdown"),
            (0.66, "preview", "Live preview"),
        ],
    ),
    Beat(
        "w_fmt",
        "The toolbar does the formatting for you: headings, lists, checkboxes, code, "
        "and even math formulas, with a preview as you write them.",
        show=[(0.0, "fmt/split", 0.35), (0.57, "fmt/formula", 0.25)],
        cam=[(0.0, "editor", 1.15), (0.57, "dialog", 1.45)],
        spots=[
            (0.08, "fmt", "Formatting toolbar"),
            (0.3, "preview", "Tasks, code, math"),
            (0.62, "dialog", "Formula editor"),
        ],
    ),
    Beat(
        "w_modes",
        "Switch between writing, reading, or both side by side.",
        show=[(0.0, "modes/edit", 0.3), (0.38, "modes/split", 0.25), (0.68, "modes/reading", 0.25)],
        cursor=[(0.08, "modes", True), (0.36, "modes", True), (0.66, "modes", True)],
        cam=[(0.0, None, 1)],
        spots=[(0.05, "modes", "Edit · Split · Read")],
        tail=0.9,
    ),
    Beat(
        "w_tags",
        "Type a hashtag anywhere in the text, and the tag appears under the title.",
        play=[(0.08, 0.62, "tags/start", "tags/chip")],
        cam=[(0.0, "editor", 1.3)],
        spots=[(0.1, "body", "#hashtags"), (0.66, "tags", "Tagged")],
        tail=0.8,
    ),
    Beat(
        "w_history",
        "And nothing is ever lost. A note's history shows every version, what changed, "
        "and who changed it, and brings any version back.",
        show=[(0.0, "history/latest", 0.35), (0.56, "history/diff", 0.2)],
        cam=[(0.0, "dialog", 1.3)],
        spots=[
            (0.12, "hist_list", "Every version"),
            (0.38, "hist_view", "What changed"),
            (0.58, "hist_list", "And who"),
            (0.8, "restore", "Restore"),
        ],
        cursor=[(0.54, "hist_list", True), (0.78, "restore", False)],
    ),
    # 02 ---------------------------------------------------------------------------------
    Beat(
        "l_link",
        "Links are the heart of a Zettelkasten. Type two brackets, pick a note, "
        "and give the link a meaning, like supports or contradicts. It shows up on both notes.",
        chapter="Linking ideas",
        lead=CHAPTER_LEAD,
        show=[(0.0, "write/body", 0), (0.79, "write/linked", 0)],
        play=[(0.36, 0.66, "write/body", "write/popup")],
        cam=[(0.0, "caret_line", 1.45), (0.81, "links", 1.45)],
        spots=[
            (0.36, "caret_line", "A typed link"),
            (0.58, "popup", "Title completion"),
            (0.83, "links", "Links and backlinks"),
        ],
        cursor=[(0.75, "popup", True)],
    ),
    Beat(
        "l_types",
        "Create your own link types, each with its own colour, line and arrow, "
        "so the graph speaks your language.",
        show=[(0.0, "types/custom", 0.35)],
        cam=[(0.0, "dialog", 1.25)],
        spots=[(0.1, "types_list", "Your link types"), (0.45, "type_style", "Colour, line, arrow")],
        cursor=[(0.4, "type_style", False)],
    ),
    Beat(
        "l_suggest",
        "While you write, ZettelApp suggests notes worth linking, tells you why, "
        "and learns from every suggestion you accept or dismiss.",
        show=[
            (0.0, "suggest/before", 0.35),
            (0.34, "suggest/why", 0),
            (0.74, "suggest/after", 0.2),
        ],
        cam=[(0.0, "suggestions", 1.45)],
        spots=[
            (0.06, "suggestions", "Suggested links"),
            (0.36, "tooltip", "Why it was suggested"),
            (0.76, "links", "Linked, and it learns"),
        ],
        cursor=[(0.32, "sugg_title0", False), (0.68, "sugg_link0", True)],
    ),
    # 03 ---------------------------------------------------------------------------------
    Beat(
        "f_search",
        "Search looks through titles, text and tags as you type, and it forgives typos: "
        "pomodro still finds the Pomodoro technique.",
        chapter="Finding anything",
        lead=CHAPTER_LEAD,
        show=[(0.0, "search/empty", 0)],
        play=[(0.42, 0.68, "search/empty", "search/typo")],
        cursor=[(0.36, "search", True)],
        cam=[(0.0, None, 1), (0.26, "search", 1.5)],
        spots=[(0.3, "search", "Search"), (0.72, "list_view", "Found, typo and all")],
    ),
    Beat(
        "f_filter",
        "Filter by tag, or sort by date, by links, or by how close each note is in meaning "
        "to the one you're reading.",
        show=[(0.0, "search/tagfilter", 0.25), (0.42, "search/sort", 0)],
        cursor=[(0.03, "tag_filter", True), (0.4, "sort_button", True)],
        cam=[(0.0, "search", 1.5)],
        spots=[(0.06, "tag_filter", "Tag filter"), (0.45, "popup", "Sort order")],
    ),
    Beat(
        "f_ontology",
        "Teach it how your tags relate. Say memory is part of learning, "
        "and a search for learning finds your memory notes too.",
        show=[(0.0, "ontology/graph", 0.35), (0.6, "ontology/found", 0.3)],
        cam=[(0.0, "dialog", 1.15), (0.6, "search", 1.5)],
        spots=[
            (0.08, "dialog", "Tag ontology"),
            (0.64, "list_view", "Memory notes, found as learning"),
        ],
    ),
    Beat(
        "f_semantic",
        "Turn on semantic search, and it finds notes by what they mean, even when you ask "
        "in another language. The model runs on your own computer.",
        show=[(0.0, "semantic/#0", 0.25)],
        play=[(0.06, 0.4, "semantic/#0", "semantic/found")],
        cam=[(0.0, "search", 1.5)],
        spots=[(0.1, "search", "Asked in Spanish"), (0.46, "list_view", "≈ similar meaning")],
        tail=0.8,
    ),
    # 04 ---------------------------------------------------------------------------------
    Beat(
        "g_graph",
        "The graph shows your whole vault at once. Colour it by tag, "
        "or let ZettelApp find the topic clusters for you. "
        "Drag notes around, zoom in, and double-click one to open it.",
        chapter="The big picture",
        lead=CHAPTER_LEAD,
        show=[(0.0, "graph/tags", 0), (0.5, "graph/clusters", 0.45)],
        cursor=[(0.46, "color_by", True)],
        cam=[(0.0, None, 1), (0.52, "canvas", 1.08), (0.68, "canvas", 1.3)],
        spots=[
            (0.22, "legend", "Coloured by tag"),
            (0.44, "color_by", "Colour by meaning"),
            (0.56, "legend", "Topic clusters"),
            (0.66, None, ""),
        ],
    ),
    Beat(
        "g_3d",
        "Spin it around in 3D.",
        play=[(0.1, 1.0, "graph/spin0", "graph/spin1")],
        cursor=[(0.06, "dim3d", True)],
        cam=[(0.0, "canvas", 1.08)],
        spots=[(0.04, "dim3d", "3D view"), (0.4, None, "")],
        tail=1.8,
    ),
    Beat(
        "g_local",
        "Focus on one note and its neighbourhood, and choose which kinds of links to show.",
        show=[(0.0, "local/local", 0.35), (0.5, "local/types", 0)],
        cursor=[(0.08, "scope_ctl", True), (0.47, "types_button", True)],
        cam=[(0.0, None, 1)],
        spots=[(0.1, "scope_ctl", "Local graph"), (0.52, "popup", "Link types")],
    ),
    Beat(
        "g_diffuse",
        "Find any note, then watch an idea spread through its links, step by step.",
        show=[(0.0, "local/find", 0.3), (0.26, "local/select", 0.2)],
        play=[(0.45, 0.95, "local/diff0", "local/diff1")],
        cursor=[(0.04, "graph_search", True), (0.42, "diffuse", True)],
        cam=[(0.0, None, 1), (0.48, "canvas", 1.1)],
        spots=[
            (0.06, "graph_search", "Find in graph"),
            (0.44, "diffuse", "Diffusion"),
            (0.62, None, ""),
        ],
        tail=1.0,
    ),
    Beat(
        "g_insights",
        "Insights sums up your vault: notes, links and tags over time, "
        "and the hubs and bridges that hold your network together.",
        show=[(0.0, "insights/top", 0.3)],
        play=[(0.5, 0.7, "insights/top", "insights/network")],
        cursor=[(0.03, "nav_insights", True)],
        cam=[(0.0, None, 1)],
        spots=[
            (0.08, "tiles", "Your vault at a glance"),
            (0.28, "timeline", "Notes over time"),
            (0.76, "network", "Hubs and bridges"),
        ],
    ),
    # 05 ---------------------------------------------------------------------------------
    Beat(
        "m_map",
        "Every note also has a mind map, for sketching ideas around it. "
        "Add ideas, connect them, and export the map as an image.",
        chapter="Mind maps",
        lead=CHAPTER_LEAD,
        show=[(0.0, "mindmap/note", 0), (0.36, "mindmap/map", 0.3)],
        cursor=[(0.31, "mindmap_tab", True)],
        cam=[(0.0, None, 1), (0.42, "mindmap", 1.2)],
        spots=[(0.27, "mindmap_tab", "Mind map"), (0.62, "mindmap", "PNG · SVG · FreeMind")],
    ),
    Beat(
        "m_links",
        "Or grow one from the links a note already has, in a single click.",
        show=[(0.0, "mindlinks/map", 0.4)],
        cam=[(0.0, "mindmap", 1.25)],
        spots=[(0.3, "mindmap", "Built from its links")],
        tail=1.0,
    ),
    # 06 ---------------------------------------------------------------------------------
    Beat(
        "r_cards",
        "Write a question and an answer anywhere in a note, and it becomes a flashcard.",
        chapter="Learning",
        lead=CHAPTER_LEAD,
        show=[(0.0, "cards/qa", 0), (0.66, "cards/list", 0.25)],
        cam=[(0.0, None, 1), (0.3, "qa_lines", 1.6), (0.66, "editor", 1.25)],
        spots=[(0.32, "qa_lines", "Q: and A:"), (0.7, "cards", "A flashcard")],
    ),
    Beat(
        "r_cloze",
        "Or hide the key words with a cloze.",
        show=[(0.0, "cards/cloze", 0.3)],
        cam=[(0.0, "editor", 1.35)],
        spots=[(0.12, "body", "{{c1::cloze}}"), (0.5, "preview", "Hidden in review")],
        tail=1.0,
    ),
    Beat(
        "r_review",
        "Review your cards with spaced repetition: each one comes back right before "
        "you'd forget it. "
        "Grade each answer, and the schedule adapts to you.",
        show=[
            (0.0, "review/home", 0.3),
            (0.18, "review/question", 0.25),
            (0.4, "review/answer", 0.15),
        ],
        cursor=[
            (0.03, "nav_review", True),
            (0.16, "start_review", True),
            (0.38, "show_answer", True),
            (0.66, "grades", False),
        ],
        cam=[(0.0, None, 1), (0.18, "prompt", 1.3), (0.4, "grades", 1.25)],
        spots=[
            (0.05, "due", "Due today"),
            (0.42, "grades", "Spaced repetition"),
            (0.64, "grades", "Again · Hard · Good · Easy"),
        ],
    ),
    Beat(
        "r_quiz",
        "Or take a quiz: multiple choice, name that note from its text, "
        "or type the answer, with small typos forgiven.",
        show=[
            (0.0, "quiz/choice", 0.3),
            (0.16, "quiz/choice_ok", 0.15),
            (0.34, "quiz/notes", 0.25),
            (0.52, "quiz/notes_ok", 0.15),
            (0.68, "quiz/typed", 0.25),
            (0.84, "quiz/typed_ok", 0.15),
        ],
        cursor=[(0.14, "choices", True), (0.5, "choices", True)],
        cam=[(0.0, None, 1)],
        spots=[
            (0.04, "choices", "Multiple choice"),
            (0.36, "prompt", "Name that note"),
            (0.7, "typed", "Type the answer"),
        ],
    ),
    Beat(
        "r_anki",
        "Already use Anki? Sync your cards to it, or export them as a deck.",
        show=[(0.0, "review/home", 0.35)],
        cam=[(0.0, None, 1)],
        spots=[(0.2, "anki", "Anki")],
        cursor=[(0.18, "anki", False)],
        tail=0.9,
    ),
    # 07 ---------------------------------------------------------------------------------
    Beat(
        "a_zotero",
        "Using Zotero? Search your library from any note, insert a citation, "
        "or turn a source into a literature note.",
        chapter="Research and AI",
        lead=CHAPTER_LEAD,
        show=[(0.0, "zotero/dialog", 0), (0.66, "zotero/note", 0.3)],
        cam=[(0.0, None, 1), (0.24, "dialog", 1.35), (0.66, "editor", 1.2)],
        spots=[
            (0.34, "zot_results", "Your Zotero library"),
            (0.5, "zot_details", "Cite it"),
            (0.7, "body", "A literature note"),
        ],
    ),
    Beat(
        "a_ask",
        "Ask your notes a question, and an AI answers from them, citing the notes it used.",
        show=[(0.0, "ask/empty", 0.3)],
        play=[(0.04, 0.28, "ask/empty", "ask/typed"), (0.34, 0.8, "ask/sent", "ask/answered")],
        cursor=[(0.02, "nav_ask", True), (0.32, "ask_button", True)],
        cam=[(0.0, None, 1)],
        spots=[
            (0.06, "question", "Your question"),
            (0.42, "answer", "Answer with citations"),
            (0.74, "sources", "The notes it used"),
        ],
        tail=0.8,
    ),
    Beat(
        "a_providers",
        "Bring your own key for Claude, OpenAI or GLM, or keep it all local with Ollama. "
        "Only your question and the most relevant notes are sent.",
        show=[(0.0, "ai/options", 0.35), (0.3, "ai/providers", 0)],
        cursor=[(0.27, "provider", True)],
        cam=[(0.0, "dialog", 1.25)],
        spots=[
            (0.08, "provider", "AI provider"),
            (0.32, "popup", "Claude · OpenAI · GLM · Ollama"),
        ],
    ),
    Beat(
        "a_mcp",
        "Its built-in MCP server lets assistants like Claude Desktop read your notes, "
        "and change them only if you allow it.",
        show=[(0.0, "mcp/on", 0.3), (0.38, "mcp/options", 0.3)],
        cursor=[(0.06, "mcp", True)],
        cam=[
            (0.0, "mcp", 1.3),
            (0.38, "dialog", 1.2),
        ],  # the switch is in the status bar: lift it above the captions
        spots=[(0.1, "mcp", "MCP switch"), (0.44, "mcp_options", "Writes only if you allow")],
    ),
    Beat(
        "a_approve",
        "Their changes can wait for your approval, and the activity log shows "
        "everything an assistant has done.",
        show=[(0.0, "mcp/approve", 0.35), (0.6, "mcp/history", 0.3)],
        cursor=[(0.4, "approve", False)],
        cam=[(0.0, None, 1), (0.3, "approve", 1.15), (0.6, None, 1)],
        spots=[
            (0.08, "pending", "Waiting for you"),
            (0.36, "approve", "Approve or reject"),
            (0.66, "history_tree", "Everything it did"),
        ],
    ),
    # 08 ---------------------------------------------------------------------------------
    Beat(
        "d_export",
        "Export the whole vault, a tag, or one note's neighbourhood, as Markdown, a website, "
        "JSON, graph files, or an Anki deck.",
        chapter="Your data, your way",
        lead=CHAPTER_LEAD,
        show=[(0.0, "export/menu", 0), (0.31, "export/dialog", 0.25)],
        cam=[(0.0, None, 1), (0.33, "dialog", 1.35)],
        spots=[
            (0.21, "popup", "File ▸ Export"),
            (0.36, "export_scope", "What to export"),
            (0.56, "formats", "Seven formats"),
        ],
        cursor=[(0.27, "popup", True)],
    ),
    Beat(
        "d_import",
        "Bring your notes in from Obsidian, Notion, Evernote, or any folder of Markdown "
        "files, links included.",
        show=[(0.0, "export/imported", 0.35)],
        cam=[(0.0, None, 1)],
        spots=[(0.14, "info", "Imported, with its links")],
    ),
    Beat(
        "d_safe",
        "Daily backups and a full version history keep your work safe. "
        "Your vault is simply a folder, so it can live wherever you like.",
        show=[(0.0, "data/backups", 0.35)],
        cam=[(0.0, "dialog", 1.25)],
        spots=[(0.12, "dialog", "Backups and history")],
        tail=0.9,
    ),
    Beat(
        "d_themes",
        "Pick light, dark, or pitch black, with any accent colour you like.",
        show=[
            (0.0, "themes/light", 0.35),
            (0.3, "themes/dark", 0.5),
            (0.52, "themes/black", 0.5),
            (0.74, "themes/custom", 0.5),
        ],
        cam=[(0.0, None, 0.96)],
        tail=1.0,
    ),
    Beat(
        "d_private",
        "No account, no ads, no tracking. It works offline, and nothing leaves your "
        "computer unless you ask.",
        show=[(0.0, "theme/light", 0.5)],
        cam=[(0.0, None, 0.96)],
        chips=[(0.5, "No account"), (0.62, "Works offline"), (0.74, "Private by design")],
        tail=0.8,
    ),
    # 09 ---------------------------------------------------------------------------------
    Beat(
        "s_quest",
        "New to all this? An optional ten-minute adventure teaches the basics "
        "through real actions, one small quest at a time. "
        "And the full documentation is one click away, in the Help menu.",
        chapter="Getting started",
        lead=CHAPTER_LEAD,
        show=[(0.0, "quest/offer", 0), (0.48, "quest/chapter", 0.3)],
        cam=[(0.0, None, 1), (0.2, "quest_card", 1.5), (0.7, None, 1)],
        spots=[
            (0.24, "quest_card", "An optional adventure"),
            (0.5, "quest_card", "Learn by doing"),
            (0.68, None, ""),
        ],
        tail=0.8,
    ),
    Beat(
        "outro",
        "ZettelApp is free and open source, for Windows and Linux. "
        "Download it today, and start connecting your ideas!",
        kind="end",
        lead=0.5,
        tail=3.4,
    ),
]

END_CARD = {
    "title": "ZettelApp",
    "tagline": "Free and open source  ·  Windows and Linux",
    "url": "dutrairs.github.io/ZettelApp",
    "stores": "Microsoft Store  ·  Snap Store  ·  GitHub",
}
