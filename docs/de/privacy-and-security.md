# Datenschutz und Sicherheit

## Was Ihren Computer verlässt

**Nichts – außer wenn Sie es anfordern; ausgenommen ist eine kleine Update-Prüfung.** ZettelApp
hat keine Konten, Telemetrie oder Werbung und lädt während Ihrer Arbeit nichts aus dem Internet. Folgende
Netzwerkanfragen kann die App stellen:

| Wann… | ZettelApp kontaktiert | Gesendete Daten |
|---|---|---|
| Etwa 4 Sekunden nach dem Start von ZettelApp (kann deaktiviert werden) | `https://dutrairs.github.io/ZettelApp/version.json` | Eine HTTPS-Anfrage für diese Datei mit dem Header `User-Agent: ZettelApp/<version>`. Sonst nichts: keine Notizen, Einstellungen oder Kennungen. Fehler bleiben unsichtbar. Siehe [Updates](getting-started.md#updates). |
| Sie eine Frage auf der Seite **Fragen** stellen | Den von Ihnen eingerichteten KI-Anbieter (Anthropic, OpenAI, Z.ai oder Ihren eigenen Endpunkt); mit Ollama auf diesem Computer verlässt nichts den Computer | Ihre Frage und die Notizen in der Liste *Gesendete Quellen* |
| Sie die KI-Verbindung testen oder die Modellliste aktualisieren | Denselben Anbieter | Ihren API-Schlüssel zur Authentifizierung |
| Sie unter *Extras ▸ Optionen ▸ Suche* auf **Modell herunterladen** klicken und bestätigen (oder im Installationsprogramm *Semantische Suche einrichten* aktiviert haben: dann beim ersten Start) | `huggingface.co`, das auf seine Download-Server weiterleiten kann | Eine HTTPS-Anfrage pro Datei des Modells für die semantische Suche, mit dem Header `User-Agent: ZettelApp/<version>`. Nichts über Ihre Notizen. Jede Datei wird vor der Verwendung anhand eines festen SHA-256 geprüft. Siehe [Notizen und Links](notes-and-links.md#semantische-suche). |
| Sie **Extras ▸ Über WLAN synchronisieren** einschalten | Ihre anderen Geräte in **Ihrem lokalen Netzwerk** | Ankündigungen mit einem Hash der Tresor-ID, einer Zufallszahl für dieses Gerät und seiner Adresse; und nur an die gekoppelten Geräte die Änderungen des Tresors, über eine verschlüsselte Verbindung (TLS 1.3). Siehe [Über WLAN synchronisieren](export-import.md#über-wlan-synchronisieren). |
| Sie **Mit Anki synchronisieren** verwenden | AnkiConnect auf **diesem Computer** (`127.0.0.1`) | Die Lernkarten im ausgewählten Bereich |
| Sie **Einfügen ▸ Zotero-Referenz** oder *Verbindung testen* in den Zotero-Optionen verwenden | Zotero auf **diesem Computer** (`127.0.0.1`) | Ihre Suchbegriffe (nur lesender Zugriff) |
| Sie auf einen Weblink klicken oder *Hilfe ▸ Website / Dokumentation / Nach Updates suchen* oder auf **Herunterladen** im Update-Hinweis klicken | Ihr Webbrowser öffnet die Seite | Nichts von ZettelApp |

Um die Update-Prüfung abzuschalten, deaktivieren Sie *Extras ▸ Optionen ▸ Allgemein ▸ Beim Start
von ZettelApp nach Updates suchen*. ZettelApp stellt danach keine Anfrage, bis Sie eine Frage
stellen oder eine der anderen oben genannten Funktionen nutzen.

Lokale Verbindungen zu Anki und Zotero verwenden nie einen Proxy und können daher nicht von Ihrem Computer
weggeleitet werden. Der MCP-Server stellt überhaupt keine Netzwerkanfragen.

## Wo Ihre Daten liegen

| Daten | Speicherort |
|---|---|
| Notizen, Links, Lernkarten, Wiederholungsverlauf | Ihr Tresorordner: `zettel.db` (SQLite). Standardmäßig **Documents\ZettelApp**. |
| Bilder | Der Ordner `assets` im Tresor. |
| Einstellungen | Die Registrierung unter `HKEY_CURRENT_USER\Software\ZettelApp\ZettelApp`. |
| API-Schlüssel | **Der Schlüsselbund des Systems** — die Windows-Anmeldeinformationsverwaltung (`ZettelApp/llm/…`) unter Windows, der Secret Service (GNOME Keyring oder KWallet) unter Linux, unter Android verschlüsselt mit einem Schlüssel im Android Keystore —, nie in Dateien oder der Registrierung. |
| Protokolle | `%LOCALAPPDATA%\ZettelApp\Logs` (rotierte Protokolle, höchstens einige MB). Sie enthalten Fehler, aber keine Notizen und niemals API-Schlüssel. |
| Automatische Sicherungen | `%LOCALAPPDATA%\ZettelApp\Backups` |
| Kleiner UI-Cache | `%LOCALAPPDATA%\ZettelApp\Cache` |
| Modell und Index der semantischen Suche, falls Sie sie einrichten | `%LOCALAPPDATA%\ZettelApp\Search`. Der Index wird aus Ihren Notizen abgeleitet und liegt nie im Tresor, wird also nicht mit ihm synchronisiert. *Modell und Index entfernen* unter *Extras ▸ Optionen ▸ Suche* löscht ihn. |

Unter Linux liegen dieselben Elemente in den XDG-Ordnern: Notizen standardmäßig in **Dokumente/ZettelApp**,
Einstellungen in `~/.config/ZettelApp/ZettelApp.conf`, Protokolle, Sicherungen und das Suchmodell unter
`~/.local/share/ZettelApp`, der kleine UI-Cache in `~/.cache/ZettelApp`.

Der Tresor ist ein gewöhnlicher Ordner: Sie können ihn kopieren, sichern oder in OneDrive aufbewahren.
ZettelApp schreibt die Datenbank mit vollständiger Synchronisierung, einer Einstellung für synchronisierte
Ordner. Vermeiden Sie es, denselben Tresor gleichzeitig auf zwei Computern zu öffnen. Um dieselben Notizen auf
mehreren Computern zu verwenden, [synchronisieren Sie sie stattdessen über einen synchronisierten
Ordner](export-import.md#synchronisation): ZettelApp schreibt die Änderungen jedes Geräts dort als
gewöhnliche Dateien, mit unverschlüsseltem Notiztext wie im Tresor selbst, und Ihr Synchronisierungsdienst
überträgt sie. Nichts läuft über einen Server von ZettelApp.

## Sicherungen und Rückgängig machen

- **Tägliche Sicherungen:** Beim ersten Öffnen eines Tresors pro Tag wird eine konsistente Kopie der Datenbank gespeichert. Die 10 neuesten Sicherungen bleiben erhalten (*Optionen ▸ Sicherungen*). Über *Datei ▸ Tresor jetzt sichern* erstellen Sie jederzeit eine Sicherung. Bilder werden nach ihrem Inhalt gespeichert und nie automatisch gelöscht.
- **Papierkorb:** Gelöschte Notizen landen zunächst im Papierkorb und können bis zu dessen Leerung wiederhergestellt werden.
- **Automatisches Speichern:** Notizen werden während des Tippens gespeichert. Ein Absturzdialog meldet unerwartete Fehler und schreibt Details in das Protokoll.

## Wie ZettelApp Sie schützt

Notizen können aus Importen, dem Web oder KI-Antworten stammen. ZettelApp behandelt ihren Inhalt daher als
nicht vertrauenswürdig:

- **Keine aktiven Inhalte.** Rohes HTML in Notizen wird als Text angezeigt und nie dargestellt; in einer Notiz können keine Skripte ausgeführt werden. Die Notizvorschau lädt Bilder **nur aus dem Ordner `assets` des Tresors**, niemals aus dem Web oder anderen Orten auf der Festplatte.
- **Zulässige Links.** Beim Anklicken werden nur Webseiten (`http`/`https`), E-Mail (`mailto`), Notizen, Zotero-Links zum *Auswählen eines Eintrags* oder *Öffnen eines PDFs* sowie Links zu lokalen Dateien (siehe unten) geöffnet. `javascript:` und andere Schemas werden abgelehnt.
- **Links zu lokalen Dateien zeigen die Datei nur an.** Ein Link `file:///` öffnet **Ihren Dateimanager mit ausgewählter Datei**; die Datei selbst wird weder geöffnet noch ausgeführt. Erlaubt sind nur Pfade auf lokalen Laufwerken. Netzwerkpfade (UNC) wie `\\server\share` werden abgelehnt, weil eine Abfrage Ihre Netzwerk-Anmeldedaten an den Server senden könnte.
- **Bilder werden anhand ihres Inhalts geprüft**, nicht anhand des Dateinamens. Erlaubt sind PNG, JPEG, GIF, WebP und BMP bis 25 MB; SVG wird abgelehnt, da es Skripte enthalten kann. Die Prüfung umfasst die Dateisignatur und komprimierte Größe; beim ersten Anzeigen werden außerdem die Pixelabmessungen überprüft.
- **Sichere Importe.** Archive werden auf Pfadmanipulationen („Zip Slip“) und Dekompressionsbomben geprüft. Jedes Feld wird validiert und in der Größe begrenzt; Markdown-Importe können nicht aus dem Importordner herausgreifen. Bei einem fehlgeschlagenen Import bleibt der Tresor unverändert: Der Import läuft in einer einzelnen Datenbanktransaktion, die bei jedem Fehler zurückgerollt wird.
- **Sichere Exporte.** Exportierte Websites enthalten keine Skripte und verwenden eine strikte Content-Security-Policy. Dateien werden atomar geschrieben.
- **Sicherheit der Datenbank.** Alle Datenbankabfragen verwenden gebundene Parameter; Suchtext wird nie als Abfragesyntax interpretiert.
- **`zettelapp://`-Links** (für Anki-Karten) können ausschließlich *eine Notiz anhand ihrer ID öffnen*. Alle anderen Anfragen werden ignoriert.
- **Nur eine Instanz pro Benutzer.** Ein zweiter Start übergibt seine Anfrage über eine Windows-Named-Pipe (unter Linux über einen lokalen Socket, auf den nur Ihr Benutzerkonto zugreift) an die bereits laufende App.
- **KI-Sicherheit.** Das KI-Modell erhält keine Tools. Versteckte Anweisungen in einer Notiz können es daher nicht zu Aktionen veranlassen; seine Antwort wird mit demselben sicheren Renderer angezeigt. API-Schlüssel bleiben im Schlüsselbund des Systems und werden aus Fehlermeldungen entfernt.
- **MCP-Server und Schalter.** Der MCP-Server von ZettelApp antwortet nur, wenn ZettelApp geöffnet **und** der MCP-Schalter in der Statusleiste eingeschaltet ist. Der Schalter ist Ihre Zustimmung, keine Sperre: Jedes Programm, das unter Ihrem Konto läuft, auch ein MCP-Client mit eigenen Dateiwerkzeugen, kann die Dateien des Tresors weiterhin direkt lesen. Bei jedem Start ist der Schalter aus und wird nie gespeichert. Standardmäßig ist der Server schreibgeschützt. Er läuft nur, wenn Ihr MCP-Client ihn startet, und verwendet Standardein- und -ausgabe ohne Netzwerkport. Siehe [MCP-Server](mcp-server.md).

## Deinstallieren

Deinstallieren Sie ZettelApp unter Windows über *Windows-Einstellungen ▸ Apps ▸ Installierte Apps ▸
ZettelApp ▸ Deinstallieren*. Das Deinstallationsprogramm bietet die standardmäßig deaktivierte Option **Auch meine
ZettelApp-Einstellungen und -Daten löschen**. Wenn Sie sie aktivieren, werden Ihre Einstellungen, die in der
Anmeldeinformationsverwaltung gespeicherten API-Schlüssel, Protokolle, der Cache, automatische Sicherungen sowie Modell und Index der semantischen Suche
(`%LOCALAPPDATA%\ZettelApp`) **sowie alle Ihre Notizen** (die Datenbank und Anhänge Ihrer Tresore) entfernt.
Wenn Sie die Option nicht aktivieren, bleiben Ihre Notizen an ihrem Speicherort. Unter Linux entfernen Sie das
Paket (`sudo apt remove zettelapp`, oder deinstallieren es in Ihrem Software-Center); Ihre Notizen und Ihre
Einstellungen in `~/.config/ZettelApp` bleiben erhalten, wenn Sie sie nicht selbst löschen.

Haben Sie ein Sicherheitsproblem gefunden? Melden Sie es bitte vertraulich; siehe
[SECURITY.md](https://github.com/DutraIRS/ZettelApp/blob/main/SECURITY.md).
