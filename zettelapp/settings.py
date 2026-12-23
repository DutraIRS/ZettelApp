"""User preferences, stored by QSettings: in HKCU\\Software\\ZettelApp\\ZettelApp on
Windows, in ~/.config/ZettelApp/ZettelApp.conf ($XDG_CONFIG_HOME) on Linux.

Only QtCore is used here, so the MCP server (which has no GUI) can read the
same preferences as the desktop app. Where Qt is absent (the Android app runs the
core without it) the same keys live in a JSON file in the app's private data folder.
Secrets such as API keys never go here: they live in Windows Credential Manager,
the Secret Service or the Android Keystore (see zettelapp.core.secrets).
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

try:
    from PySide6.QtCore import QSettings
except ImportError:  # Android: the core runs without Qt
    QSettings = None

from zettelapp import APP_NAME, ORG_NAME

# Keys -----------------------------------------------------------------------
LAST_VAULT = "vault/last"
RECENT_VAULTS = "vault/recent"
THEME = "ui/theme"  # system | light | dark | black
THEME_COLOUR = "ui/colour/"  # + a name from THEME_COLOURS: "#rrggbb", or "" for the theme's
THEME_COLOURS = ("primary", "secondary", "highlight", "text")
UI_LANGUAGE = "ui/language"  # system, a code from i18n.LANGUAGES, or the installer's choice
UI_SCALE = "ui/scale"  # 0 follows the system's text size, else a percentage
EDITOR_FONT_SIZE = "editor/fontSize"
EDITOR_FONT_FAMILY = "editor/fontFamily"  # "" follows the theme
TAB_MOVES_FOCUS = "ui/tabMovesFocus"  # also out of the note text and the mind map
AUTOSAVE_MS = "editor/autosaveMs"
SUGGEST_ENABLED = "suggest/enabled"
SUGGEST_FEATURES = "suggest/features"
SUGGEST_LIMIT = "suggest/limit"
SUGGEST_MIN_PROB = "suggest/minProbability"
SUGGEST_PRIOR = "suggest/priorStrength"
ANKI_PORT = "anki/port"
ANKI_DECK = "anki/deck"
ZOTERO_PORT = "zotero/port"
BACKUP_ENABLED = "backup/enabled"
BACKUP_KEEP = "backup/keep"
LLM_PROVIDER = "llm/provider"
LLM_MODEL = "llm/model"
LLM_BASE_URL = "llm/baseUrl"
LLM_EFFORT = "llm/effort"
LLM_CONTEXT_NOTES = "llm/contextNotes"
LLM_CONTEXT_MODE = "llm/contextMode"  # relevant (the best matches) | all (every note in scope)
LLM_REVIEW_CONTEXT = "llm/reviewContext"  # show the notes to send, to untick any first
LLM_PRIVACY_ACK = "llm/privacyAcknowledged"
MCP_ALLOW_WRITES = "mcp/allowWrites"
MCP_REVIEW_WRITES = "mcp/reviewWrites"  # hold MCP clients' changes for the user's approval
UPDATE_CHECK = "updates/checkAtStart"
UPDATE_NOTIFIED = "updates/notifiedVersion"  # the newest version already announced
QUEST_STATE = "quest/state"  # "" (never offered) | declined | active | paused | finished
QUEST_CHAPTER = "quest/chapter"  # key of the adventure's current chapter
QUEST_CLUES = "quest/clues"  # chapters solved by doing them (not skipped)
NOTES_SORT = "notes/sort"  # modified | created | title | links | meaning | distance
LINK_MIRROR = "links/mirror"  # "" | top | bottom: also write a new [[link]] in the other note
LINKS_ALLOW_DUPLICATE = "links/allowDuplicate"  # re-adding the same link creates a second one
GRAPH_TAGS_HIDE_ANY = "graph/hideAnyTag"  # unticking one tag hides notes with other tags too
SYNC_DEVICE = "sync/device"  # this machine's identity in the sync logs (a uuid)
SYNC_CLAIMS = "sync/claims"  # JSON: sync vault id -> the local folder that uses SYNC_DEVICE
SYNC_FOLDER_DEVICES = "sync/folderDevices"  # JSON: local folder -> its own device id
WIFI_SYNC_ENABLED = (
    "sync/wifi"  # announce the vault on the local network and round with paired devices
)
SYNC_FOLDER = "sync/folder"  # the synced folder chosen last (Tools ▸ Sync with a folder)
WIFI_PEERS = "sync/wifiPeers"  # paired devices: device id -> key (hex), name, last address
GRAPH_HIDDEN_TYPES = "graph/hiddenTypes"  # link types left out of the graph
GRAPH_IMPLIED = "graph/implied"  # draw the links that follow from those of a transitive type
GRAPH_HIDDEN_TAGS = "graph/hiddenTags"  # notes with these tags are left out of the graph
GRAPH_UNGROUPED_TAGS = "graph/ungroupedTags"  # tags that don't form groups or clusters
NOTE_LIST_HIDDEN = "layout/noteListHidden"  # the note list is folded away
LINKS_PANEL_HIDDEN = "layout/linksPanelHidden"  # the links and suggestions panel is folded away
PREVIEW_LINE_BREAKS = "preview/lineBreaks"  # a single line break starts a new line
PREVIEW_ALIGN = "preview/align"  # start | justify
PREVIEW_LINE_SPACING = "preview/lineSpacing"  # percent of the text size
PREVIEW_PARAGRAPH_SPACING = (
    "preview/paragraphSpacing"  # space under a block, percent of the text size
)
EDITOR_VIEW_MODE = "layout/editorViewMode"  # 0 the text, 1 text and preview, 2 reading
OPTIONS_GEOMETRY = "layout/optionsGeometry"  # where the Options window was left

# Search ---------------------------------------------------------------------
SEARCH_FUZZY_WEIGHT = "search/fuzzyWeight"
SEARCH_LEXICAL_WEIGHT = "search/lexicalWeight"
SEARCH_SEMANTIC_WEIGHT = "search/semanticWeight"
SEARCH_ONTOLOGY_WEIGHT = "search/ontologyWeight"
SEARCH_SEMANTIC_ENABLED = "search/semanticEnabled"
SEARCH_SEMANTIC_SET_UP = (
    "search/setUpSemantic"  # asked for in the installer: download, then turn on
)
SEARCH_SEMANTIC_THREADS = "search/semanticThreads"
SEARCH_SEMANTIC_INDEXING = "search/semanticIndexing"
SEARCH_ADAPTIVE_ENABLED = "search/adaptiveEnabled"
SEARCH_ADAPTIVE_STATE = "search/adaptiveState"

DEFAULTS: dict[str, Any] = {
    PREVIEW_LINE_BREAKS: True,
    LLM_CONTEXT_MODE: "relevant",
    LLM_REVIEW_CONTEXT: False,
    PREVIEW_ALIGN: "start",
    PREVIEW_LINE_SPACING: 125,
    PREVIEW_PARAGRAPH_SPACING: 75,
    NOTE_LIST_HIDDEN: False,
    LINKS_PANEL_HIDDEN: False,
    EDITOR_VIEW_MODE: 1,
    THEME: "system",
    UI_LANGUAGE: "system",
    UI_SCALE: 0,
    TAB_MOVES_FOCUS: False,
    EDITOR_FONT_SIZE: 11,
    EDITOR_FONT_FAMILY: "",
    AUTOSAVE_MS: 800,
    SUGGEST_ENABLED: True,
    SUGGEST_LIMIT: 8,
    SUGGEST_MIN_PROB: 0.10,
    SUGGEST_PRIOR: 10.0,
    ANKI_PORT: 8765,
    ANKI_DECK: "ZettelApp",
    ZOTERO_PORT: 23119,
    BACKUP_ENABLED: True,
    BACKUP_KEEP: 10,
    LLM_PROVIDER: "anthropic",
    LLM_EFFORT: "medium",
    LLM_CONTEXT_NOTES: 8,
    LLM_PRIVACY_ACK: False,
    MCP_ALLOW_WRITES: False,
    MCP_REVIEW_WRITES: True,
    UPDATE_CHECK: True,
    UPDATE_NOTIFIED: "",
    QUEST_STATE: "",
    QUEST_CHAPTER: "",
    LINK_MIRROR: "",
    NOTES_SORT: "meaning",
    SEARCH_FUZZY_WEIGHT: 0.25,
    SEARCH_LEXICAL_WEIGHT: 0.45,
    SEARCH_SEMANTIC_WEIGHT: 0.20,
    SEARCH_ONTOLOGY_WEIGHT: 0.10,
    SEARCH_SEMANTIC_ENABLED: False,
    SEARCH_SEMANTIC_SET_UP: False,
    SEARCH_SEMANTIC_THREADS: 2,
    SEARCH_SEMANTIC_INDEXING: True,
    SEARCH_ADAPTIVE_ENABLED: False,
    SEARCH_ADAPTIVE_STATE: "",
}


class JsonSettings:
    """The part of QSettings the app uses, kept in a JSON file (for a core without Qt).

    Every write replaces the file whole (a temporary file, then a rename), so a crash or
    a killed app leaves the old preferences or the new ones, never half of each.
    """

    _lock = threading.Lock()

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def value(self, key: str, default: Any = None) -> Any:
        return self._read().get(key, default)

    def contains(self, key: str) -> bool:
        return key in self._read()

    def setValue(self, key: str, value: Any) -> None:  # noqa: N802 - QSettings' name
        self._change(lambda data: data.__setitem__(key, value))

    def remove(self, key: str) -> None:
        self._change(lambda data: data.pop(key, None))

    def sync(self) -> None:
        pass  # every change is already on disk

    def _change(self, edit) -> None:
        with self._lock:
            data = self._read()
            edit(data)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)


def store() -> QSettings | JsonSettings:
    override = os.environ.get("ZETTELAPP_SETTINGS_FILE")  # used by tests and screenshot tooling
    if QSettings is None:
        if override:
            return JsonSettings(Path(override).with_suffix(".json"))
        from zettelapp.paths import local_data_dir

        return JsonSettings(local_data_dir() / "settings.json")
    if override:
        return QSettings(override, QSettings.Format.IniFormat)
    return QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, ORG_NAME, APP_NAME)


def get(key: str, default: Any = None) -> Any:
    fallback = DEFAULTS.get(key) if default is None else default
    value = store().value(key, fallback)
    # The registry and INI files return strings for some types; coerce to the default's type.
    if isinstance(fallback, bool):
        return value in (True, "true", "True", "1", 1)
    if isinstance(fallback, int) and not isinstance(fallback, bool):
        try:
            return int(value)
        except (TypeError, ValueError):
            return fallback
    if isinstance(fallback, float):
        try:
            return float(value)
        except (TypeError, ValueError):
            return fallback
    return value


def put(key: str, value: Any) -> None:
    s = store()
    s.setValue(key, value)
    s.sync()


def theme_colours() -> dict[str, str]:
    """The colours the user chose over the theme, by name (THEME_COLOURS); unset ones left out."""
    chosen = {name: str(get(THEME_COLOUR + name, "") or "") for name in THEME_COLOURS}
    return {name: value for name, value in chosen.items() if value}


def search_weights() -> dict[str, float]:
    """What each search signal counts for; only their proportions matter."""
    return {
        "fuzzy": get(SEARCH_FUZZY_WEIGHT),
        "lexical": get(SEARCH_LEXICAL_WEIGHT),
        "semantic": get(SEARCH_SEMANTIC_WEIGHT),
        "ontology": get(SEARCH_ONTOLOGY_WEIGHT),
    }


def get_list(key: str) -> list[str]:
    value = store().value(key, [])
    if isinstance(value, str):
        return [value] if value else []
    return [str(v) for v in (value or [])]
