# Export und Import

## Exportieren

Mit *Datei ▸ Exportieren…* (Strg+Umschalt+E) exportieren Sie **die gesamte Sammlung oder einen beliebigen Teil davon**:

| Bereich | Exportierter Inhalt |
|---|---|
| **Gesamte Sammlung** | Jede Notiz (außer dem Papierkorb). |
| **Aktuelle Notiz und verknüpfte Notizen** | Die geöffnete Notiz und alle Notizen innerhalb von **Tiefe** Links, wobei Links in beide Richtungen verfolgt werden: ein *Teilgraph*. |
| **Notizen mit Tag** | Notizen mit dem angegebenen Tag, einschließlich verschachtelter Tags (`math` umfasst `math/algebra`). |

Der Dialog zeigt, wie viele Notizen, Links und Lernkarten der ausgewählte Bereich enthält. Sie können auch
über die Notizliste exportieren (Rechtsklick ▸ *Mit verknüpften Notizen exportieren…*), über das ⋯-Menü
einer Notiz, über den Graphen (die Export-Schaltfläche exportiert die sichtbaren Notizen) und über das Menü
eines Graphknotens.

### Formate

| Format | Datei | Inhalt |
|---|---|---|
| **ZettelApp-Archiv** | `.zip` | Alles, einschließlich Bildern: Notizen, typisierte Links, Linktypen (mit Farben, Linienstilen und Pfeilspitzen), Lernkarten, Mindmaps und die Tag-Ontologie. Importieren Sie das Archiv auf einem beliebigen Computer wieder in ZettelApp. Am besten für Sicherungen und zum Verschieben von Tresoren. |
| **Markdown-Dateien** | `.zip` | Eine `.md`-Datei pro Notiz mit YAML-Frontmatter (ID, Titel, Tags, Quellenlink, Daten, typisierte Links, Mindmap) und `[[Wiki-Links]]` zwischen den Dateien. Links, die nicht im Text stehen, sind unter *Links* im Format `type:: [[Note]]` aufgeführt; manuelle Lernkarten unter *Lernkarten* im Format `Q:`/`A:`. Bilder liegen in `assets/`. Lässt sich in Obsidian und anderen Markdown-Editoren öffnen. |
| **Website** | `.zip` | Eine eigenständige statische Website: ein Index mit Graphübersicht, ein Tag-Index und eine Seite pro Notiz. Links sind in den Farben und Linienstilen ihrer Typen dargestellt; hinzu kommen Mindmaps und Lernkarten (Antworten werden per Klick eingeblendet). Keine Skripte; funktioniert offline, indem Sie `index.html` öffnen. Helle und dunkle Designs. |
| **JSON** | `.json` | Strukturierte Daten für Skripte und andere Tools (Bilder werden referenziert, aber nicht mitgeliefert). |
| **GraphML** | `.graphml` | Der Linkgraph für Gephi, yEd, Cytoscape oder NetworkX, mit Titeln, Tags und Daten auf den Knoten und Linktypen auf den Kanten (gerichtet oder ungerichtet), einschließlich Farbe, Linienstil und Pfeilspitze jedes Typs. |
| **Graphviz DOT** | `.dot` | Der Graph als Graphviz-Diagramm mit farblich gekennzeichneten, beschrifteten und gestalteten Linktypen: durchgezogene, gestrichelte oder gepunktete Linien (Graphviz stellt Strich-Punkt und lange Striche gestrichelt dar) und Pfeilspitzen je Typ; ungerichtete Typen haben keine Pfeile. |
| **Anki-Deck** | `.apkg` | Die Lernkarten der exportierten Notizen. Siehe [Anki](review-and-anki.md#anki). |

Exporte werden in eine temporäre Datei geschrieben und erst nach vollständiger Erstellung an den
Zielspeicherort verschoben. Ein abgebrochener Export hinterlässt daher nie eine unvollständige Datei. Der
Export läuft im Hintergrund; **Im Ordner zeigen** öffnet das Ergebnis im Dateimanager.

Mindmaps können außerdem in der Registerkarte **Mindmap** als PNG, SVG oder FreeMind-Datei (`.mm`)
exportiert werden. Der Graph lässt sich als PNG-Bild speichern.

## Importieren

*Datei ▸ Importieren…* akzeptiert:

- **ZettelApp-Archive** (`.zip`) und **JSON**-Exporte;
- **Markdown-Dateien** (`.md`) oder ein **`.zip`-Archiv mit Markdown-Dateien**;
- **Evernote-Exporte** (`.enex`);
- **Anki-Decks und -Sammlungen** (`.apkg`, `.colpkg`) mit ihren Lernkarten: siehe [Aus Anki](#aus-anki);
- *Datei ▸ Markdown-Ordner importieren…* für einen Ordner mit Markdown-Dateien, zum Beispiel einen **Obsidian-Tresor**.
- Andere Apps, die Markdown exportieren, etwa **Notion**, Joplin, Bear oder Logseq, werden genauso importiert.

Was erhalten bleibt:

- **Aus ZettelApp-Archiven und JSON**: Notizen behalten ihre IDs, typisierten Links, Lernkarten, Mindmaps und Bilder. Linktypen, die im Tresor noch nicht vorhanden sind, werden samt Farben und Stilen hinzugefügt; vorhandene Typen behalten ihre Einstellungen. Beim erneuten Import desselben Archivs werden unveränderte Notizen übersprungen. Wird eine ID bereits von einer anderen Notiz verwendet, erhält der Import eine neue ID und aktualisiert die Links entsprechend.
- **Aus Markdown**:
  - Der Titel stammt aus dem Frontmatter-Feld `title`, der ersten `# Überschrift` oder dem Dateinamen.
  - Tags stammen aus dem Frontmatter-Feld `tags` und Inline-`#hashtags`.
  - Der Quellenlink stammt aus `url` oder `source`, das Erstellungsdatum aus `created`.
  - `[[Wiki-Links]]` (einschließlich Obsidian-Links mit Dateinamen) und `type:: [[Links]]` werden zu Links.
  - Bilder, die mit `![](path)` oder Obsidian-`![[image.png]]` referenziert werden, werden in den Tresor kopiert.
  - Links auf andere Markdown-Dateien (`[Text](Notiz.md)`, wie Notion sie schreibt), Namen unter
    `aliases` im Frontmatter und eingebettete Notizen (`![[Notiz]]`) werden zu Links; die langen IDs
    von Notion landen nicht in den Titeln.
  - Versteckte Ordner wie `.obsidian` und `.trash` werden übersprungen.
  - ZettelApps eigener Markdown-Export wird mit typisierten Links, Lernkarten und Mindmaps wieder importiert.
- **Aus Evernote**: Jede Notiz behält Titel, Text (Überschriften, Listen, Checklisten, Fett, Kursiv,
  Links und Tabellen als Textzeilen), Tags, Quellenlink und Erstellungsdatum. Bilder werden in den Tresor
  kopiert; andere Anhänge nicht, ihre Dateinamen bleiben im Text. Verschlüsselter Text wird ausgelassen.

### Aus Anki

Wählen Sie ein Deck (`.apkg`) oder eine ganze Sammlung (`.colpkg`), exportiert aus Anki oder AnkiDroid.
Bevor etwas importiert wird, fragt ein Dialog, was daraus wird, und zeigt eine Notiz so, wie sie
ankommt (mit **Zurück** und **Weiter** blättern Sie durch die Notizen):

- **Decks**: Haken Sie die Decks ab, die draußen bleiben sollen. Ein Deck in einem anderen erscheint als *Eltern ▸ Kind*.
- **Jede Notiz**, für jeden Notiztyp eigens gewählt (*Basic*, *Basic (and reversed card)*, *Cloze*, Ihre eigenen):
  - **Titel**: ein beliebiges Feld oder **Die Frage der ersten Karte**. Vorgabe ist Ankis Sortierfeld
    (*Front* bei Basic). Ist das Feld leer, wird das erste Feld mit Text genommen.
  - **Text**: die Felder, die den Text der Notiz bilden, in Ihrer Reihenfolge (am Computer ziehen, unter
    Android mit den Pfeilen). **Jedes Feld unter seinem Namen als Überschrift** setzt jedes unter eine
    Überschrift `### Feldname`.
  - **Kartentypen**: welche Karten des Notiztyps zu Lernkarten werden, benannt nach dem, was sie fragen:
    *Card 1 · Front → Back*, *Card 2 · Back → Front*. Eine Notiz *Basic (and reversed card)* ergibt also
    zwei Lernkarten oder nur die, die Sie behalten.
- **Lernkarten**: Ohne **Lernkarten erstellen** kommen nur Notizen. **Ankis Zeitplan beibehalten**
  übernimmt Fälligkeit, Intervall, Leichtigkeit und Fehlschläge jeder Karte; **Als neue Karten beginnen**
  macht alle für eine erste Wiederholung fällig. Ausgesetzte Karten bleiben draußen, außer Sie wählen sie aus.
- **Tags**: Ankis Tags kommen mit (`lang::spanish` wird zu `lang/spanish`), und **Jede Notiz mit ihrem
  Deck taggen** fügt den Namen des Decks als Tag hinzu.

Jede Karte wird zu der Lernkarte, die Anki zeigt: Frage und Antwort aus der Vorlage der Karte, mit Fett,
Kursiv, Listen und Bildern. Eine **Lückentext**-Notiz ergibt eine Lernkarte pro Lücke, der verdeckte Teil
als **[…]** (oder **[Hinweis]**) auf der Frage und fett auf der Antwort; im Text der Notiz lesen sich die
Lücken als normaler Text. Karten mit Antworteingabe zeigen die erwartete Antwort. MathJax- und LaTeX-Formeln werden zu ZettelApp-Formeln.

Bilder werden in den Tresor kopiert. Töne werden ausgelassen, denn ein Tresor speichert Bilder, keine
Töne, ebenso Bildverdeckungskarten, die nur Anki zeichnen kann (ihre Notizen kommen trotzdem); der Import
sagt, wie viele. Wird dasselbe Paket erneut importiert, werden die schon importierten Notizen übersprungen.

Anki 2.1.50 und neuer komprimiert seine Pakete mit Zstandard, das ZettelApp liest. Lässt sich ein Paket trotzdem nicht
lesen, exportieren Sie es in Anki erneut mit aktiviertem **Ältere Anki-Versionen unterstützen**.

Unter Android öffnen Sie **Einstellungen ▸ Notizen importieren** und wählen die Datei: Dieselben
Fragen erscheinen auf einem Bildschirm.

### Sicherheit

Importierte Dateien werden als nicht vertrauenswürdig behandelt:

- Archivpfade werden geprüft, damit keine Dateien außerhalb des Importziels geschrieben werden können (kein „Zip Slip“).
- Archive mit zu vielen Dateien, zu großen Datenmengen oder verdächtigen Kompressionsverhältnissen („Dekompressionsbomben“) werden abgelehnt.
- Jedes Feld wird auf den richtigen Typ geprüft und in der Größe begrenzt.
- Bilder werden anhand ihres Inhalts erneut geprüft.
- Entfernte Bilder und Links zu anderen Orten auf der Festplatte werden nicht importiert.

Beim Öffnen eines Tresors wird täglich eine Sicherung erstellt. Sie können jederzeit über *Datei ▸ Tresor
jetzt sichern* eine erstellen. Siehe [Datenschutz und Sicherheit](privacy-and-security.md).

## Synchronisation

*Extras ▸ Mit synchronisiertem Ordner abgleichen…* hält einen Tresor auf mehreren Computern gleich, über
einen beliebigen Ordner, den alle synchron halten: OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing,
ein Netzlaufwerk oder ein USB-Stick. Es gibt kein Konto und keinen Server: ZettelApp schreibt Dateien in
diesen Ordner, und Ihr Synchronisierungsdienst überträgt sie.

1. **Beginnen Sie auf jedem Gerät mit einer Kopie desselben Tresors.** Schließen Sie ZettelApp, kopieren
   Sie den Tresorordner auf den anderen Computer und öffnen Sie ihn dort mit *Datei ▸ Tresor öffnen…*.
   Legen Sie jede Kopie außerhalb des synchronisierten Ordners ab, damit der Synchronisierungsdienst nicht
   die Datenbank selbst kopiert. Ein Tresor, der mit *Datei ▸ Importieren…* aus einem Archiv neu aufgebaut
   wurde, ist ein anderer Tresor und wird nicht mit dem ursprünglichen synchronisiert.
2. **Gleichen Sie auf jedem Gerät ab**: Wählen Sie *Extras ▸ Mit synchronisiertem Ordner abgleichen…* und
   den synchronisierten Ordner, auf jedem Gerät und jedes Mal denselben. Ein Abgleich sendet, was sich auf
   diesem Gerät seit seinem letzten Abgleich geändert hat, und übernimmt dann, was die anderen Geräte
   gesendet haben. Die Statusleiste zeigt, wie viele Notizen in jede Richtung gingen.
   ZettelApp merkt sich den Ordner: *Extras ▸ Optionen ▸ Synchronisierung* zeigt ihn an, synchronisiert mit einem Klick
   damit (*Jetzt synchronisieren*), ändert oder vergisst ihn und enthält darunter den Schalter für die WLAN-Synchronisierung.
3. **Achten Sie auf die Reihenfolge.** Die Änderungen eines Geräts erreichen die anderen, sobald der
   Synchronisierungsdienst sie kopiert hat: Gleichen Sie auf dem Computer ab, an dem Sie gearbeitet haben,
   lassen Sie den Ordner nachziehen und gleichen Sie dann auf dem nächsten ab.

Im synchronisierten Ordner schreibt ZettelApp in einen versteckten Ordner `.zettelapp-sync`, ein Protokoll
pro Gerät und Tresor. Jedes Gerät schreibt nur sein eigenes Protokoll, sodass der Synchronisierungsdienst
nie zwei Geräte hat, die dieselbe Datei bearbeiten. Die Bilder, die Ihre Notizen zeigen, kommen in dessen
Ordner `assets`, und jedes Gerät kopiert die hinein, die ihm fehlen; Bilder sind nach ihrem Inhalt benannt,
daher ersetzt eine Kopie nie ein anderes Bild.

### Über WLAN synchronisieren

*Extras ▸ Über WLAN synchronisieren…* überträgt dieselben Protokolle ganz ohne Ordner: Die Geräte in einem
lokalen Netzwerk liefern sie einander zu. Ein Tresor mit eingeschalteter WLAN-Synchronisierung meldet sich im
Netzwerk unter einem Hash seiner Tresor-ID an (das Netzwerk erfährt keine Namen) und findet die Geräte, die
denselben Hash melden.

Die Kopplung geschieht einmal für jedes Gerätepaar: Bei auf beiden Geräten geöffnetem Dialog zeigt eines
einen neunstelligen Code, und das andere tippt ihn ein. Der Code wird nie übertragen: Mit ihm
erkennen sich die beiden Geräte, während sie einen zufälligen Schlüssel vereinbaren, den niemand, der im Netzwerk
mithört, herausfinden kann. Beide bewahren diesen Schlüssel auf, und von da an sprechen sie nur über eine verschlüsselte
Verbindung miteinander, die diesen Schlüssel verlangt — ein nicht gekoppeltes Gerät erhält keine Antwort.
*Vergessen* beendet eine Kopplung.

Nach fünf falschen Versuchen ändert sich der Code. Läuft auf einem der beiden Geräte ein älteres ZettelApp, aktualisieren
Sie es vor dem Koppeln. Mit *erneut koppeln* markierte Geräte wurden von einer älteren Version gekoppelt, mit einem
Schlüssel, den jemand, der in diesem Moment im Netzwerk war, hätte herausfinden können: Koppeln Sie sie noch einmal.

Führt das andere Gerät einen anderen Tresor, wird eines der beiden gefragt, ob es ihm beitreten soll: das Smartphone
oder, zwischen zwei Computern oder zwei Smartphones, das Gerät, auf dem der Code eingetippt wurde. **Zusammenführen**
bringt seine Notizen in den anderen Tresor, **Ersetzen** gibt sie zugunsten der Notizen des anderen auf (eine
Sicherungskopie bleibt), und in beiden Fällen synchronisiert es von da an mit diesem Tresor. *Jetzt nicht* lässt beide
Tresore, wie sie waren.

Ein Abgleich läuft beim Öffnen des Tresors, erneut kurz nach jeder Bearbeitung und über *Extras ▸ Jetzt
über WLAN synchronisieren*: Jede Seite sagt, wie weit sie die Protokolle der anderen gelesen hat, und
erhält nur, was ihr fehlt; dann wendet dieselbe Zusammenführung wie beim synchronisierten Ordner es an.
Geräte geben weiter: Eine Notiz kann das dritte Gerät über das zweite erreichen. Dieselbe Regel aus
*Wenn eine Notiz auf zwei Geräten geändert wurde* bestimmt den Gewinner, und dieselben Dinge werden
übertragen oder nicht. Beide Wege gleichzeitig sind kein Problem: Liegt der Tresorordner selbst in einem
synchronisierten Ordner, übertragen die Ordnersynchronisierung und die WLAN-Synchronisierung dieselben
Protokolle.

### Wenn eine Notiz auf zwei Geräten geändert wurde

Die spätere Bearbeitung einer Notiz gewinnt, auf jedem Gerät. Wurde die unterlegene Bearbeitung auf diesem
Computer gemacht, wird sie nicht verworfen: Sie wartet auf der Seite **Aktivität** (Strg+6) unter
*Konflikte*, mit einem Vergleich Ihrer Bearbeitung mit der anderen. *Andere Version behalten* erledigt den
Konflikt; *Meine Version behalten* stellt Ihre Bearbeitung wieder her, und der nächste Abgleich sendet sie an
die anderen Geräte.

### Was übertragen wird

- **Synchronisiert:** Titel, Text, Tags, Quellenlink, Bild, Mindmap und Alarm jeder Notiz; neue Notizen;
  Notizen, die in den Papierkorb verschoben oder daraus wiederhergestellt wurden. Links und Lernkarten, die
  im Text einer Notiz stehen, kommen mit ihr.
- **Bilder:** Über den synchronisierten Ordner reisen die Bilder, die Notizen zeigen, mit ihnen. Über WLAN
  nicht: Kopieren Sie sie in die `assets`-Ordner der Tresore auf den anderen Geräten, oder synchronisieren
  Sie zusätzlich über einen Ordner.
- **Nicht synchronisiert:** Links, die nur in der Seitenleiste *Links* hinzugefügt wurden, und Lernkarten,
  die nur auf der Registerkarte *Lernkarten* hinzugefügt wurden; das Leeren des Papierkorbs; Linktypen, die
  Tag-Ontologie und der Wiederholungsverlauf; Ihre Optionen.
