"""Linux, by the freedesktop conventions, which the base Platform already follows for files:

- notes live in ~/Documents (or xdg-user-dir DOCUMENTS, which follows the desktop's
  localisation and redirections);
- logs, backups and the semantic search model live under $XDG_DATA_HOME/ZettelApp (default
  ~/.local/share/ZettelApp);
- the small UI cache lives under $XDG_CACHE_HOME/ZettelApp (default ~/.cache/ZettelApp);
- preferences are stored by QSettings as ~/.config/ZettelApp/ZettelApp.conf;
- the single-instance socket and the MCP switch's lock live in the private
  $XDG_RUNTIME_DIR/ZettelApp, which ends with the user's session.
"""

from __future__ import annotations

from zettelapp.platforms import Platform


class Linux(Platform):
    """A Linux desktop: GNOME, KDE Plasma, Xfce and the others."""
