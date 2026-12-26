# ZettelApp unter Android

ZettelApp für Android (8.0 oder höher) gibt es bei [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). Es ist dasselbe ZettelApp, mit
Bildschirmen für die Bedienung per Touch: dieselben Tresore, Startnotizen, Links, Graphen, Lernkarten und Sprachen
wie auf dem Desktop, und es synchronisiert sich mit Ihrem Computer über einen gemeinsamen Ordner oder per WLAN.

## Was die App kann

Das Smartphone hat die Funktionen des Desktops, für Touch formuliert und angeordnet. Was dem Desktop vorbehalten
bleibt, steht weiter unten.

**Notizen**

- Die **Notizliste** sucht nach Relevanz wie der Desktop: Volltext, tippfehlertolerante Titel und Tags, die
  Tag-Ontologie und Bedeutungsnähe. Sie filtert nach Tags und sortiert nach letzter Bearbeitung, Erstellung,
  Titel, meisten Links, Bedeutungsnähe oder den wenigsten Links Abstand zur zuletzt geöffneten Notiz. **Halten
  Sie** eine Notiz **gedrückt**, um mehrere auszuwählen, und duplizieren Sie sie dann oder verschieben Sie sie in
  den Papierkorb. Der Papierkorb stellt Notizen wieder her oder löscht sie endgültig, ebenfalls mehrere auf einmal.
- Der **Editor** färbt das Markdown beim Tippen ein: Überschriften, Listen und Checklisten, `[[Links]]`, Tags,
  Lernkartenzeilen und Lückentexte, Formeln, Code, Zitate, Fett- und Kursivschrift. Wenn Sie `[[` tippen, werden
  Titel zum Verknüpfen angeboten; `\` oder die Schaltfläche **Linktyp** listet die Linktypen auf, und ein Typ, den es
  nicht gibt, erscheint in Rot. Die Symbolleiste formatiert Text, rückt Listen ein und fügt Bilder, Zeichnungen, Weblinks und
  Formeln (mit Vorschau) ein. **Suchen und Ersetzen** funktioniert in der geöffneten Notiz. Eine Notiz hat außerdem
  einen Quelllink und ein Titelbild.
- Die **Leseansicht** stellt die Notiz wie der Desktop dar. Formeln (`$…$` und `$$…$$`) erscheinen als MathML,
  das die WebView bei weiterhin ausgeschaltetem JavaScript setzt. `zettelapp/core/mathml.py` liest das LaTeX, das
  der Desktop zeichnet, und die mitgelieferte Schrift Noto Sans Math (SIL OFL) lässt Klammern, Wurzeln und große
  Operatoren mitwachsen.
- **Links und Vorschläge** (die Schaltfläche oben in einer Notiz): Links und Rückverweise mit ihren Typen, die sich
  ändern oder umkehren lassen; vorgeschlagene Links zum Annehmen oder Verwerfen, die aus beiden Antworten lernen;
  und die Lernkarten der Notiz, die sich dort bearbeiten lassen.
- **Alarme**: *Alarm* im Menü einer Notiz legt Datum und Uhrzeit fest; Android zeigt dann eine Benachrichtigung an,
  auch bei geschlossener App, und ein Tippen darauf öffnet die Notiz.
- **Mindmaps**: *Mindmap* im Menü einer Notiz bearbeitet ihre Map als Gliederung oder als gezeichnete Map wie auf
  dem Desktop (zum Zoomen die Finger zusammenziehen, zum Verschieben ziehen, zum Auswählen einer Idee tippen). Ideen
  lassen sich hinzufügen, umbenennen, verschieben, einrücken, mit Notizen verknüpfen, rückgängig machen und
  wiederherstellen. *Aus Links* erstellt eine Map aus den Links der Notiz, *Ideen in Notizen umwandeln* legt für
  jede Idee eine verknüpfte Notiz an, und die Map lässt sich als PNG- oder SVG-Bild oder als FreeMind-Datei
  exportieren (FreeMind, Freeplane und XMind öffnen sie). Mit einer Tastatur funktionieren die Tasten der
  Desktop-Map: Tab fügt ein Kind hinzu, Eingabe ein Geschwister, F2 benennt um, Entf löscht, die Pfeiltasten wechseln
  zwischen Ideen.
- **Verlauf**: *Verlauf* im Menü einer Notiz listet ihre Versionen auf, jede Wort für Wort mit der vorherigen
  verglichen, und *Diese Version wiederherstellen* holt eine zurück. **Aktivität** (im Menü der Notizliste) ist der
  Verlauf des Tresors – von Ihnen, anderen Geräten oder Importen –, mit *Diesen Stapel rückgängig machen* und den
  zu klärenden Synchronisierungskonflikten.
- **Tags und Konzepte** zeigt die Tag-Ontologie als Graph und als bearbeitbare Liste; **Linktypen** legt für jeden
  Typ Farbe, Linienstil und Tooltip fest.

**Das Ganze sehen**

- Der **Graph** ordnet Notizen kräftebasiert in 2D oder 3D an, mit Gruppen und ihren Grenzen, Beschriftungen,
  Filtern, einem lokalen Graphen um eine Notiz in der gewählten Tiefe, Suche, Diffusion von einer Notiz aus und
  *Als Bild speichern*. Eine im Graphen ausgewählte Notiz wird geöffnet, zentriert den Graphen oder startet ein
  Quiz über ihre Nachbarschaft oder einen Export von ihr samt verknüpften Notizen.
- **Einblicke** zählt Notizen, Links, Tags, Wörter, Lernkarten und die fälligen Karten, zeigt Diagramme der Notizen
  pro Monat, der Tags und der Linktypen (jedes Diagramm auch als Tabelle), listet die durch Clustering gefundenen
  Themen und die Notizen, die auf einen Link warten, und beschreibt das Netzwerk: Komponenten, Clustering, die
  Gradverteilung und die Notizen, die Brücken schlagen oder es zusammenhalten.

**Behalten**

- **Lernen** der fälligen Lernkarten, Lückentextkarten eingeschlossen, und **Quizze**: Multiple Choice, getippte
  Antworten oder Notizen benennen, zur ganzen Sammlung, zu einem Tag oder zu einer Notiz und den Notizen um sie herum.
- **Lernkarten an AnkiDroid senden** fügt neue Karten zu AnkiDroid hinzu und aktualisiert die zuvor gesendeten.

**Fragen**

- **Ihre Notizen befragen** beantwortet Fragen anhand der Notizen mit einem KI-Anbieter Ihrer Wahl und nennt die
  verwendeten Notizen. Schlüssel werden verschlüsselt mit einem Schlüssel im Android Keystore gespeichert, außerhalb
  von Sicherungen. Eine Option setzt eine Schaltfläche „Fragen“ auf die Notizliste.

**Tresore, Synchronisierung und Dateien**

- **Mehrere Tresore**: *Einstellungen ▸ Tresor* listet die Tresore auf dem Smartphone auf, öffnet einen anderen
  oder legt einen neuen an. Ein neuer Tresor beginnt mit denselben elf **Startnotizen** wie auf dem Desktop, für
  Touch formuliert.
- **Synchronisierung mit dem Desktop** über einen Ordner, den beide synchron halten (Syncthing, Nextcloud,
  Drive …): Wählen Sie ihn unter *Einstellungen ▸ Synchronisierung* und auf dem Computer denselben Ordner unter
  *Extras ▸ Mit synchronisiertem Ordner abgleichen…*. Abgleiche laufen beim Start der App, beim Verlassen und über
  *Jetzt synchronisieren*; Bilder werden ebenfalls übertragen. Beim ersten Mal tritt das Smartphone dem Tresor des
  Desktops bei und fragt, was mit den bereits vorhandenen Notizen geschehen soll: zusammenführen oder ersetzen (eine
  Sicherungskopie bleibt auf dem Smartphone). Der synchronisierte Ordner gehört zu dem Tresor, in dem er gewählt wurde.
- **Über WLAN synchronisieren**, ganz ohne Ordner: Geben Sie unter *Einstellungen ▸ Über WLAN synchronisieren* den
  Code ein, den der Computer unter *Extras ▸ Über WLAN synchronisieren…* anzeigt (oder geben Sie dort den Code des
  Smartphones ein). Die beiden Geräte koppeln sich einmal und merken sich gegenseitig ihren Namen. Gekoppelte Geräte
  synchronisieren sich von selbst, sobald sie in Reichweite kommen und kurz nach einer Bearbeitung, und ein Tippen
  auf ein Gerät in der Liste synchronisiert sofort mit ihm. Bilder werden noch nicht per WLAN übertragen; das
  übernimmt der synchronisierte Ordner.
- **Importieren** Sie ZettelApp-Archive, JSON, Markdown-Dateien und ZIP-Archive davon, Evernote-Exporte und ganze
  **Markdown-Ordner** wie einen Obsidian-Tresor oder einen Notion-Export. **Exportieren** Sie als ZettelApp-Archiv,
  Markdown-Dateien, Website, JSON, GraphML, DOT oder Anki-Stapel – die ganze Sammlung, ein Tag oder eine Notiz mit
  ihren verknüpften Notizen. **Tägliche Sicherungen** behalten die gewählte Anzahl an Kopien, und *Jetzt sichern*
  erstellt sofort eine.
- **Deep Links**: `zettelapp://note/<id>` öffnet die passende Notiz, sodass Links auf Anki-Karten funktionieren.

**Der Rest**

- Die **Einstellungen** umfassen das Design (hell, dunkel, schwarz, hoher Kontrast, Hintergrundbildfarben, eigene
  Farben), Sprache, Textgröße und Zeilenabstand, wo Notizen geöffnet werden, die Verzögerung beim automatischen
  Speichern, gespiegelte Links, die Feinabstimmung der Vorschläge, das Suchranking, das aus Markierungen als
  *Relevantes Ergebnis* lernt, und mehr.
- **Der verlorene Prinz des Archivs**, das kurze Abenteuer des Desktops durch die Funktionen, wird bei einer
  Neuinstallation einmal angeboten und lässt sich unter *⋮ ▸ Über ZettelApp* erneut spielen. Es bemerkt, was Sie
  tun, daher gibt es nie eine Schaltfläche „Erledigt“.
- *⋮ ▸ Über ZettelApp* verlinkt außerdem auf die Dokumentation, Updates und den Issue-Tracker.
- **Speicher**: Tresore liegen im privaten Speicher der App. (Der bereichsbezogene Speicher bindet den gemeinsamen
  Ordner `Documents` ein, erlaubt SQLite dort aber nicht, eine Datenbank zu sperren, daher wird er nicht verwendet.)
  Protokolle, Sicherungen und die Einstellungen der App folgen derselben Struktur wie auf dem Desktop, in den
  privaten Verzeichnissen der App.

### Was dem Desktop vorbehalten bleibt

- Der **MCP-Server** und das Genehmigen der Änderungen, die KI-Agenten über ihn vornehmen.
- **Zotero**-Zitate. `zotero://`-Links öffnen die Zotero-App weiterhin über einen Android-Intent.
- Das **semantische Suchmodell** (onnxruntime). Auf dem Smartphone ergibt sich die Bedeutungsnähe stattdessen aus
  einer latenten semantischen Analyse (LSA) der Notizen.
