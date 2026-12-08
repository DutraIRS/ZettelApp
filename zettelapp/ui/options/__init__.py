"""Tools ▸ Options, one module per page."""

from zettelapp.i18n import N_

# Page names are also their keys (open_options("AI assistant")); they are translated where shown.
PAGES = [
    N_("General"),
    N_("Accessibility"),
    N_("Search"),
    N_("Link suggestions"),
    N_("Link types"),
    N_("Tag ontology"),
    N_("AI assistant"),
    N_("MCP server"),
    N_("Anki"),
    N_("Zotero"),
    N_("Desktop integration"),
    N_("Sync"),
    N_("Backups"),
]
PAGE_ICONS = {
    "General": "settings",
    "Accessibility": "view",
    "Search": "search",
    "Link suggestions": "lightbulb",
    "Link types": "relationship",
    "Tag ontology": "tag",
    "AI assistant": "chat",
    "MCP server": "server",
    "Anki": "cards",
    "Zotero": "library",
    "Desktop integration": "link",
    "Sync": "sync",
    "Backups": "history",
}
