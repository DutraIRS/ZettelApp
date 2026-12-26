# Notizen und Links

## Notizen schreiben

Notizen werden in **Markdown** geschrieben: `**fett**`, `*kursiv*`, `# Überschriften`, Listen, `> Zitate`,
`` `Code` ``, Codeblöcke, Tabellen und `~~durchgestrichen~~`. Die Symbolleiste über dem Editor fügt häufig
verwendete Elemente ein; Strg+B und Strg+I funktionieren wie gewohnt. Listen werden fortgesetzt, wenn Sie Eingabe drücken.

Der Editor hat drei Modi (Strg+E wechselt zwischen ihnen): **Bearbeiten**, **Geteilte Ansicht** (Text und
Vorschau nebeneinander) und **Leseansicht**: nur die Vorschau, als Spalte in angenehmer Breite, Titel und
Quelllink gesperrt, damit sich nichts versehentlich ändert. Die Lasche zwischen Text und Vorschau blendet
den Text zum Lesen aus und wieder ein (ziehen ändert die Größe). Der gewählte Modus bleibt beim nächsten
Start erhalten; eine neue Notiz öffnet sich immer mit ihrem Text, bereit zum Schreiben.

*Optionen ▸ Allgemein ▸ Vorschau und Leseansicht* legt fest, wie die Vorschau den Text setzt: ob ein einfacher Zeilenumbruch eine neue Zeile beginnt (wie im Editor) oder Zeilen bis zu einer Leerzeile zu einem Absatz verbunden werden (Standard-Markdown), Ausrichtung im Flattersatz oder Blocksatz, Zeilenabstand und Abstand zwischen Absätzen.

Aus Sicherheitsgründen wird rohes HTML in einer Notiz als Text angezeigt und nie dargestellt. Links in der
Vorschau öffnen nur Webseiten (`http`, `https`), E-Mail-Adressen (`mailto`), Notizen, Zotero-Einträge und
lokale Dateien (werden in Ihrem Dateimanager angezeigt, siehe [Links zu lokalen Dateien](#links-zu-lokalen-dateien)).
Siehe [Datenschutz und Sicherheit](privacy-and-security.md).

### Links folgen

- **Im Editor** folgt **Strg+Klick** einem `[[Notizlink]]` (und erstellt die Notiz, falls sie noch nicht existiert), einem Web-, E-Mail- oder Zotero-Link, einem Link zu einer lokalen Datei oder einem `#tag` (und listet Notizen mit diesem Tag auf). Wenn Sie auf den Text zeigen, erklärt ein Tooltip, was beim Klicken geschieht. Ein normaler Klick setzt nur den Cursor, sodass Sie den Linktext weiterhin bearbeiten können.
- **In der Vorschau** folgen Sie Links mit einem normalen Klick.

### Links zu lokalen Dateien

Mit *Einfügen ▸ Link zu einer Datei…* (oder der Ordnerschaltfläche in der Symbolleiste) wählen Sie eine
Datei aus und fügen einen Link wie `[report.pdf](file:///C:/Users/me/Documents/report.pdf)` ein. Wenn Sie
eine Datei, die kein Bild ist, in den Notiztext ziehen, passiert dasselbe. Die Datei bleibt an ihrem
Speicherort; in den Tresor wird keine Kopie eingefügt.

Wenn Sie in der Vorschau auf den Link oder im Editor bei gedrückter Strg-Taste darauf klicken, wird **Ihr
Dateimanager mit ausgewählter Datei geöffnet**. Die Datei selbst wird weder geöffnet noch ausgeführt.
Erlaubt sind nur Pfade auf einem lokalen Laufwerk: Netzwerkpfade (UNC) wie `\\server\share\file.pdf` werden
abgelehnt, denn deren Abfrage könnte Ihre Netzwerk-Anmeldedaten an den Server senden.

Unter KDE Plasma zeigt Dolphin die Datei, wenn es Ihr Standard-Dateimanager ist, auch wenn ein anderer
Dateimanager installiert ist.

Jede Notiz hat:

- einen **Titel** (das große Feld oben);
- eine **ID**, einen Zeitstempel wie `20261027153012`, der unter dem Titel angezeigt wird (*Mehr ▸ Notiz-ID kopieren*);
- optional **Tags**, einen **Quellenlink**, ein **Titelbild**, eine **Mindmap** und **Lernkarten**.

## Links zwischen Notizen

### Wiki-Links

Tippen Sie `[[` und beginnen Sie mit der Eingabe eines Titels: ZettelApp vervollständigt ihn anhand Ihrer
Notizen. Innerhalb einer Notiz funktionieren alle diese Links:

```markdown
Siehe [[Vergessenskurve]].
Siehe [[20261027153012]].            (über die ID)
Siehe [[Vergessenskurve|die Kurve]]. (eigener Linktext)
```

Strg+K (*Einfügen ▸ Link zu Notiz…*) öffnet eine Auswahlliste, die Titel und Text durchsucht und Sie den
Linktyp auswählen lässt. Ein Link zu einem Titel, der noch nicht existiert, wird in der Vorschau grau
angezeigt; klicken Sie darauf, um die Notiz zu erstellen. Wenn Sie später eine Notiz erstellen oder
umbenennen, werden Links, die ihren Titel enthalten, aktualisiert.

Haben mehrere Notizen denselben Titel, wird jede mit einem Tag aufgeführt, das die anderen nicht haben, etwa
*Imperativ (latein)*, oder mit ihrem Erstellungsdatum. Bei der Auswahl wird ein Link mit der ID der Notiz
geschrieben, `[[20261027153012|Imperativ (latein)]]`, der immer zu dieser Notiz führt; den Text nach dem `|`
können Sie ändern. Ein von Hand eingegebener Titel, `[[Imperativ]]`, führt zur ältesten von ihnen.

### Typisierte Links

Links können beschreiben, **wie** zwei Notizen zusammenhängen. Setzen Sie den Linktyp mit `::` vor den Link:

```markdown
supports:: [[Vergessenskurve]]
contradicts:: [[Notizen erneut lesen]]
part_of:: [[Zettelkasten-Methode]]
```

Die integrierten Linktypen sind:

| Typ | Name | Name in Gegenrichtung | Gerichtet | Linie | Pfeilspitze |
|---|---|---|---|---|---|
| `related` | Verwandt mit | Verwandt mit | nein | durchgezogen, grau | keine |
| `supports` | Unterstützt | Unterstützt durch | ja | gestrichelt, grün | ausgefülltes Dreieck |
| `contradicts` | Widerspricht | Widerspricht | nein | gepunktet, rot | keine |
| `extends` | Erweitert | Erweitert durch | ja | Strich-Punkt, blau | ausgefülltes Dreieck |
| `example` | Beispiel für | Hat Beispiel | ja | Strich-Punkt-Punkt, bernsteinfarben | Kreis |
| `part_of` | Teil von | Enthält | ja | langer Strich, violett | Raute |
| `cites` | Zitiert | Zitiert von | ja | durchgezogen, türkis | offener Pfeil |

Dies sind die Voreinstellungen eines neuen Tresors; Sie können sie ändern (siehe unten). Ein Tresor aus
einer älteren Version behält seine bisherigen Linien bei.

Ein einfacher `[[Link]]` bedeutet *Verwandt mit*. Statt der ID können Sie auch den Namen des Typs schreiben,
in jeder Sprache, die der Tresor verwendet (`unterstützt::` ebenso wie `supports::`).

Ein gerichteter Typ lässt sich mit seinem **Namen in Gegenrichtung** auch vom anderen Ende aus schreiben:
In Notiz B ist `supported_by:: [[A]]` derselbe Link wie `supports:: [[B]]` in Notiz A. Mit einem Typ
*Diskutiert* / *Diskutiert von* kann eine Notiz also `diskutiert_von:: [[Gramsci]]` schreiben.

### Einen Typ beim Schreiben wählen

Geben Sie am Zeilenanfang oder nach einem Leerzeichen `\` ein, um die Linktypen aufzulisten; ein gerichteter Typ steht
in beiden Richtungen darin (*Teil von* und *Enthält*). Schreiben Sie weiter, um die Liste einzugrenzen. Die Auswahl schreibt
`part_of::[[` an die Stelle des `\`, und die Notizliste öffnet sich für die andere Hälfte des Links. Vor einem Link, der schon
dasteht, wird nur `part_of::` geschrieben, und dieser Link erhält den Typ. Passt kein Typ zu dem, was Sie eingegeben haben,
bietet die Liste an, einen mit diesem Namen zu erstellen.

Bis Sie einen Buchstaben eingeben oder ↓ drücken, ist nichts ausgewählt: `\` und Eingabe bleibt ein Zeilenumbruch. In Code und
Formeln erscheint die Liste nicht. Unter Android öffnet die Schaltfläche **Linktyp** über der Tastatur dieselbe Liste.

### Typen, die es nicht gibt

Ein Link mit einem Namen, den kein Typ hat, etwa `equivalent_to::[[B]]`, verbindet die beiden Notizen trotzdem, als
*Verwandt mit*. Der Name wird im Text markiert, auf dem Desktop mit einer Wellenlinie und unter Android in Rot, und
die Seitenleiste nennt ihn *unbekannter Typ*. Per Rechtsklick können Sie
**den Linktyp erstellen** oder ihn bei einem Tippfehler (`suports`) in den ähnlichen Typ ändern; unter Android setzen Sie den
Cursor darauf. ZettelApp erstellt nie von selbst einen Typ.

Sobald es den Typ gibt, wird jeder Link, der in irgendeiner Notiz schon mit seinem Namen steht, ein Link dieses Typs.

### Gerichtete und ungerichtete Links

Ein **gerichteter** Linktyp wird von jeder Seite anders gelesen. Wenn Notiz A Notiz B *unterstützt*, zeigen
die Rückverweise von B die Notiz A als *Unterstützt durch* an. Gerichtete Links erhalten Pfeilspitzen im Graphen und bleiben
beim Export gerichtet. **Ungerichtete** Typen wie *Verwandt mit* und *Widerspricht* lesen sich in
beide Richtungen gleich. Schreiben beide Notizen einen ungerichteten Link aufeinander, wird er nur einmal angezeigt.

Damit der Text beider Notizen übereinstimmt, stellen Sie *Extras ▸ Optionen ▸ Linktypen ▸ Wenn eine Notiz im Text auf eine andere verlinkt* so ein, dass der Link am Ende oder am Anfang der verlinkten Notiz geschrieben wird: Wenn Sie in A `diskutiert:: [[B]]` schreiben, erhält B dann `diskutiert_von:: [[A]]` (und `related:: [[A]]` bei einem einfachen Link), und wenn Sie den Link aus dem Text von A löschen, verschwindet diese Zeile wieder aus B. Standardmäßig ist das ausgeschaltet.

Um die Richtung eines falsch herum angelegten gerichteten Links umzukehren, klicken Sie in der Seitenleiste
mit der rechten Maustaste darauf und wählen **Richtung umkehren**. Links im Text kehren Sie um, indem Sie
den Text bearbeiten.

### Abgeleitete Links

Ein Linktyp kann **transitiv** sein: Ein Link von A zu B und einer von B zu C bedeuten dann auch einen von A zu C.
Aktivieren Sie **Transitiv** für den Typ unter *Extras ▸ Optionen ▸ Linktypen*. Bis dahin ist es bei jedem Typ ausgeschaltet.

- Einem **ungerichteten** Typ wird in beide Richtungen gefolgt. Ist bei einem Typ *Entspricht* A gleichbedeutend mit B
  und B mit C, dann sind es alle drei, egal in welcher Notiz der jeweilige Link steht.
- Einem **gerichteten** Typ wird nur in seiner Richtung gefolgt. Ist ein Rad *Teil von* einem Auto und das Auto *Teil von*
  einem Fuhrpark, dann ist das Rad Teil des Fuhrparks; der Fuhrpark ist nicht Teil des Rads, und zwei Teile desselben
  Autos sind nicht miteinander verknüpft.

Die Seitenleiste führt diese Links unter **Abgeleitete Links** auf, zusammen mit den Notizen, über die sie führen. Sie werden
aus Ihren Links ermittelt, nie in Ihre Notizen geschrieben und nicht als Links gezählt; um einen zu entfernen, entfernen
Sie einen Link, aus dem er folgt. Der Graph zeichnet sie blasser als die übrigen, wenn Sie in seinem Menü **Linktypen**
die Option **Abgeleitete Links anzeigen** aktivieren.

Lassen Sie das Kästchen leer, wo die Regel nicht stimmt: Eine Notiz, die dem widerspricht, was Ihrer widerspricht, kann
durchaus mit Ihrer übereinstimmen.

### Links in der Seitenleiste

Die Seitenleiste listet die **Links** (ausgehend) und **Rückverweise** (eingehend) der Notiz jeweils mit ihrem Typ auf.

- **Link hinzufügen…** erstellt einen Link, ohne ihn in den Text zu schreiben.
- Mit der rechten Maustaste auf einen Link können Sie die andere Notiz öffnen, den Linktyp ändern, seine Richtung umkehren oder ihn entfernen. Links im Text entfernen Sie durch Bearbeiten des Textes.
- Klicken Sie in der Notizliste mit der rechten Maustaste auf eine andere Notiz und wählen Sie **Link von der geöffneten Notiz als**.

### Eigene Linktypen

Unter *Extras ▸ Optionen ▸ Linktypen* können Sie Linktypen hinzufügen, umbenennen, neu gestalten oder
entfernen. Wählen Sie einen Typ in der Liste aus und ändern Sie die Einstellungen daneben:

- **Name** und **Name in Gegenrichtung**: So wird der Link von der Quelle bzw. vom Ziel aus gelesen. Der Name in Gegenrichtung (und die Pfeilspitze) erscheinen nur bei gerichteten Typen; solange Sie keinen festlegen, richtet er sich nach dem Namen („Nameon“ wird zu „Nameon (umgekehrt)“). Im Text funktioniert `reverse_nameon::` immer für die Gegenrichtung, unabhängig vom Namen in Gegenrichtung.
- **Gerichtet**: Legt fest, ob der Typ von jeder Seite aus anders gelesen wird und eine Pfeilspitze erhält.
- **Transitiv**: Legt fest, ob A zu B und B zu C auch A zu C bedeuten (siehe [Abgeleitete Links](#abgeleitete-links)).
- **Farbe**: Klicken Sie auf die Farbschaltfläche, um eine beliebige Farbe zu wählen.
- **Linie**: durchgezogen, gestrichelt, gepunktet, Strich-Punkt, Strich-Punkt-Punkt oder langer Strich.
- **Pfeilspitze**: Die Spitze am Ziel eines gerichteten Links: ausgefülltes Dreieck, offener Pfeil, Raute, Kreis oder Balken.

Die Vorschau zeigt zwei Notizen, die durch einen Link verbunden sind, mit seinem Namen und der Bezeichnung
von der anderen Seite. Der Stil wird überall verwendet, wo Links angezeigt werden: im Graphen, seiner Legende,
der Seitenleiste, der Linkauswahl sowie in den Exporten Website, GraphML und Graphviz. Geben Sie jedem Typ
eine eigene Linie und Farbe, damit die Typen für farbenblinde Leser und auf Papier unterscheidbar bleiben.
Ein neuer Typ erhält zunächst eine Farbe und Linie, die nur wenige andere Typen verwenden.

Verwenden Sie im Text die ID des Typs, die unter der Vorschau angezeigt wird (zum Beispiel wird aus einem
Typ namens „Inspiriert von“ `inspiriert_von::`). Die ID wird beim Anlegen festgelegt; durch Umbenennen eines
Typs werden Links im Text also nicht ungültig. Wenn Sie einen eigenen Typ entfernen, werden seine Links zu
Links vom Typ *Verwandt mit*; es geht nichts verloren. Integrierte Typen können umbenannt und neu
gestaltet, aber nicht entfernt werden.

## Tags

Fügen Sie Tags in das Tag-Feld unter dem Titel ein (drücken Sie nach jedem Tag Eingabe) oder schreiben Sie sie
**im Text** mit einem Rautezeichen, etwa `#welcome` oder `#math/algebra`. Tags werden kleingeschrieben und
können mit einem Schrägstrich verschachtelt werden, zum Beispiel `math/algebra`. Ein Filter auf `math`
findet auch Notizen mit dem Tag `math/algebra`.
Verwenden Sie den Tag-Filter über der Notizliste oder geben Sie `tag:name` in das Suchfeld ein. Die Zahl neben jedem Tag gibt an, wie viele Notizen dieser Filter zeigt.

Im Text geschriebene Tags sind echte Tags und erscheinen als **umrandete Chips** neben dem Feld *Tag
hinzufügen*. Wenn Sie `#tag` aus dem Text löschen, verschwinden sie. Ein `#tag` wird innerhalb von Code,
in Linkzielen und in `[[#headings]]` ignoriert. Tags aus dem Feld *Tag hinzufügen* sind davon unabhängig:
Sie bleiben erhalten, bis Sie sie mit ✕ entfernen. Mit Strg+Klick auf ein `#tag` im Editor listen Sie die
Notizen mit diesem Tag auf.

### Tag-Ontologie

Sie können auch festlegen, wie Tags zueinander stehen, ohne sie umzubenennen. Öffnen Sie *Extras ▸ Tag-Ontologie…*
oder die kleine Schaltfläche neben dem Tag-Filter und fügen Sie Beziehungen hinzu:

| Beziehung | Beispiel | Ein Filter auf den ersten Tag findet auch … |
|---|---|---|
| **Übergeordnet → untergeordnet** | `statistik` ist `bayes` übergeordnet | Notizen mit `bayes` und wiederum mit dessen untergeordneten Tags. Ein Tag kann mehrere übergeordnete Tags haben. |
| **Synonym / Alias** | `ml` ist ein Synonym von `maschinelles-lernen` | Notizen mit einem der beiden Tags, egal nach welchem Sie filtern. |
| **Verwandtes Konzept** | `gedächtnis` ist verwandt mit `schlaf` | nichts weiter, bis Sie im Menü der kleinen Schaltfläche *Auch Notizen mit verwandten Tags finden* aktivieren. |

Ein Tag in einer Beziehung muss an keiner Notiz hängen, `statistik` kann also nur dazu dienen, andere Tags zu
bündeln. Beziehungen ändern nur, was Filter und Suchen finden: Ihre Notizen und deren Tags bleiben, wie sie sind.
ZettelApp-Archive enthalten die Ontologie, und MCP-Clients können sie lesen.

Der Dialog öffnet sich mit seinem **Graph**, der die ganze Ontologie zeichnet: Pfeile führen von übergeordneten
zu untergeordneten Tags, gestrichelte Linien verbinden Synonyme und gepunktete verwandte Tags. Doppelklicken Sie
auf einen Tag, um seine Notizen zu sehen. Der Reiter **Liste** listet die Beziehungen auf, um eine zu entfernen;
doppelklicken Sie auf eine Beziehung, um die Notizen ihres ersten Tags zu sehen.

## Quellenlink

Das Feld mit dem Globussymbol enthält die **Quelle** der Notiz: eine Webseite (`https://…`), eine
E-Mail-Adresse oder einen Zotero-Eintrag (`zotero://select/library/items/…`). Die Schaltfläche daneben
öffnet den Link. Andere Linktypen werden abgelehnt. Unter [Zotero](zotero.md) erfahren Sie, wie Sie Notizen
direkt aus Ihrer Zotero-Bibliothek erstellen.

## Bilder

Fügen Sie Bilder über *Einfügen ▸ Bild…* (Strg+Umschalt+I), durch **Einfügen** aus der Zwischenablage oder
indem Sie Bilddateien auf den Editor **ziehen** ein. Unterstützte Formate: PNG, JPEG, GIF, WebP und BMP,
bis zu 25 MB. SVG wird absichtlich abgelehnt, da SVG-Dateien Skripte enthalten können.

Bilder werden anhand ihres Inhalts (nicht des Dateinamens) geprüft, einmalig im Ordner `assets` des Tresors
unter einem aus ihrem Inhalt abgeleiteten Namen gespeichert und wie folgt referenziert:

```markdown
![Diagram](asset:3f2a9c0b1d4e5f6a7b8c.png)
```

Das erste Bild, das Sie zu einer Notiz hinzufügen, wird zum **Titelbild**. Es wird als kleines abgerundetes
Vorschaubild in der Notizliste und im Kreis der Notiz im Graphen angezeigt. Klicken Sie im Editor oder in
der Vorschau mit der rechten Maustaste auf ein beliebiges Bild und wählen Sie *Als Titelbild verwenden*,
um ein anderes auszuwählen, oder *Titelbild entfernen*, um keins festzulegen. Löschen Sie das Titelbild aus
dem Notiztext, wird es ebenfalls als Titelbild entfernt.

### Zeichnungen

*Einfügen ▸ Zeichnung…* oder die Schaltfläche der Symbolleiste mit Stift und Kringel öffnet einen
Zeichenblock. Zeichnen Sie mit der Maus, dem Finger oder einem Grafiktablett: Wählen Sie den Stift, den
Textmarker oder den Radierer, eine von sechs Farben (oder jede andere über die Schaltfläche mit der Palette)
und eine feine, mittlere oder dicke Linie. Der Stift eines Tabletts zeichnet umso dicker, je fester Sie
drücken, und sein Radiererende radiert. Rückgängig (Strg+Z), Wiederholen (Strg+Y) und der Papierkorb, der
die Seite leert, liegen rechts.

*Einfügen* setzt die Zeichnung als PNG-Bild in die Notiz, auf das Gezeichnete zugeschnitten und auf weißem
Papier, damit sie im hellen wie im dunklen Design gleich aussieht. Danach ist sie ein Bild wie jedes andere:
in `assets` gespeichert und das Titelbild der Notiz, wenn sie noch keines hatte. Um eine Zeichnung zu
ändern, zeichnen Sie sie neu. Stift, Farbe und Stärke, die Sie gewählt haben, bleiben für die nächste. Auf
dem Handy öffnet dieselbe Schaltfläche in der Formatleiste denselben Block, mit den sechs Farben.

## Checklisten

Beginnen Sie eine Zeile mit `- [ ]` (oder klicken Sie in der Symbolleiste auf die Schaltfläche **Checkliste**),
um eine Aufgabe zu erstellen. `- [x]` kennzeichnet eine erledigte Aufgabe. Klicken Sie in der Vorschau auf
das Kästchen, um es anzukreuzen. Wenn Sie am Ende einer Aufgabe Eingabe drücken, wird die nächste begonnen;
Eingabe bei einer leeren Aufgabe beendet die Liste.

## Alarme

Klicken Sie auf die Alarm-Schaltfläche (oder wählen Sie *Einfügen ▸ Alarm…*), um für eine Notiz ein Datum
und optional eine Uhrzeit festzulegen. Wenn der Alarm fällig ist, zeigt ZettelApp eine Benachrichtigung;
klicken Sie darauf, um die Notiz zu öffnen. ZettelApp muss laufen, damit Sie benachrichtigt werden. Alarme,
die fällig wurden, während ZettelApp geschlossen war, werden kurz nach dem Öffnen des Tresors ausgelöst. Notizen mit
Alarm sind in der Notizliste mit einer Glocke markiert. Wählen Sie im selben Dialog *Alarm entfernen*, um
den Alarm zu löschen.

## Formeln

Schreiben Sie LaTeX zwischen Dollarzeichen: `$E = mc^2$` ist eine Inline-Formel und
`$$\int_0^1 x^2\,dx$$` eine abgesetzte Formel. Die Formelschaltfläche (*Einfügen ▸ Formel…*) öffnet einen
Dialog mit einer Live-Vorschau. Formeln werden in der Vorschau dargestellt; Exporte behalten den
LaTeX-Quelltext.

## Mindmaps

Jede Notiz kann eine Mindmap enthalten (Registerkarte **Mindmap** oder *Einfügen ▸ Mindmap*). Die Zweige
werden automatisch eingefärbt.

| Taste | Aktion |
|---|---|
| Tab | Unteridee hinzufügen |
| Eingabe | Gleichrangige Idee hinzufügen |
| F2 oder Doppelklick | Umbenennen |
| Entf | Ausgewählte Idee löschen |
| Pfeiltasten | Auswahl verschieben |
| Mausrad / Ziehen | Zoomen / verschieben |

Klicken Sie mit der rechten Maustaste auf eine Idee, um sie **mit einer Notiz zu verknüpfen**; eine
verknüpfte Idee zeigt ein Linksymbol und öffnet die Notiz.
Solange diese Notiz im Papierkorb liegt, zeigt die Idee keinen
Link, und **Zu Notizen** erstellt ihr eine neue. **Zu Notizen** erstellt für jede Idee ohne Notiz eine Notiz, verknüpft
mit der Notiz der übergeordneten Idee. Um einen solchen Lauf zurückzunehmen, wählen Sie eine seiner Zeilen unter
*Aktivität ▸ Verlauf* und dann **Diesen Stapel rückgängig machen…**: Die Notizen wandern in den Papierkorb, und die
Mindmap ist wieder wie zuvor.
**Aus Links** erstellt eine
Mindmap aus den Links der Notiz, nach Linktyp gruppiert, mit den eigenen Links der verknüpften Notizen eine
Ebene tiefer. **Exportieren** speichert die Map als PNG- oder SVG-Bild oder als FreeMind-Datei (`.mm`), die
FreeMind, Freeplane und XMind öffnen können.

## Lernkarten

Lernkarten machen aus Notizen Wiederholungsmaterial (siehe [Wiederholung, Quizfragen und Anki](review-and-anki.md)).
Es gibt zwei Möglichkeiten, sie zu erstellen:

**Im Notiztext.** Diese Karten werden automatisch erstellt und beim Bearbeiten aktualisiert:

```markdown
Q: Wer hat die Vergessenskurve beschrieben?
A: Hermann Ebbinghaus

{{c1::Abrufübung}} wird auch aktives Abrufen genannt.
```

Eine Frage kann sich über mehrere Zeilen erstrecken, bis die Zeile `A:` beginnt. Jeder Absatz mit
`{{c1::…}}` wird zu einer **Lückentextkarte**, die jede Lücke nacheinander ausblendet. `{{c1::text::hint}}`
zeigt einen Hinweis statt `[…]`. Bei der Wiederholung ist die Lücke fett, und beim Aufdecken wird sie an Ort
und Stelle ausgefüllt; das funktioniert auch bei Lückentexten in einer Tabelle.

**Auf der Registerkarte „Lernkarten“.** Verwenden Sie *Einfügen ▸ Lernkarte…* (Strg+Umschalt+F) für Karten,
die nicht in der Notiz erscheinen sollen. Karten aus dem Text sind mit *aus Notiztext* gekennzeichnet und
werden im Text bearbeitet.

## Suche

Das Suchfeld (Strg+F) durchsucht Titel, Text und Tags, ignoriert Akzente und findet Wortanfänge: `forget` findet
also *forgetting*. Mit `tag:name` behalten Sie nur Notizen mit diesem Tag, zum Beispiel `memory tag:psychology`.
Die besten Treffer stehen oben, und jeder zeigt die Stelle der Notiz rund um Ihr Wort; ohne Suchbegriff folgen
die Notizen der Sortierung, die Sie mit der Sortier-Schaltfläche neben dem Tag-Filter wählen (*Zuletzt bearbeitet*, *Erstellt*, *Titel*, *Meistverlinkt*, *Inhaltlich der geöffneten Notiz am nächsten* oder *Über Links der geöffneten Notiz am nächsten*). Die letzten beiden stellen
die geöffnete Notiz an den Anfang und folgen ihr, wenn Sie zwischen Notizen wechseln; *Inhaltlich der geöffneten Notiz am
nächsten* ist die Voreinstellung, vergleicht die Wörter der Notizen (LSA) und zieht kurz nach einer Bearbeitung nach.

Mehrere Arten von Treffern arbeiten zusammen, und unter *Extras ▸ Optionen ▸ Suche* legen Sie fest, wie viel jede zählt:

- **Volltext**: Ihre Wörter irgendwo in der Notiz.
- **Unscharf**: kleine Tippfehler in Titeln und Tags, sodass `quantom` *Quantum* findet.
- **Tags und Ontologie**: Ein Wort, das einen Tag benennt, findet dessen Notizen sowie die seiner untergeordneten
  Tags und Synonyme.
- **Semantisch** (optional): Notizen mit ähnlicher Bedeutung, wie unten beschrieben.

### Semantische Suche

Die semantische Suche findet Notizen nach ihrer Bedeutung, auch wenn sie kein Wort mit Ihrer Suche gemeinsam
haben: *wie ernähren sich Pflanzen* kann eine Notiz über Photosynthese finden, und das funktioniert auch
sprachübergreifend. Sie bleibt aus, bis Sie sie einrichten:

1. Klicken Sie unter *Extras ▸ Optionen ▸ Suche* auf **Modell herunterladen** (135 MB, einmalig, von Hugging Face).
2. Aktivieren Sie **Semantische Suche verwenden** und bestätigen Sie.

Sie können auch im Installationsprogramm *Semantische Suche einrichten* aktivieren: ZettelApp lädt das Modell dann beim ersten Start herunter und schaltet sie ein.

ZettelApp indiziert Ihre Notizen dann im Hintergrund und hält beim Bearbeiten Schritt. Ergebnisse zu den
eingegebenen Wörtern erscheinen sofort; nach Bedeutung gefundene Notizen kommen einen Moment später hinzu, markiert mit *≈ ähnliche Bedeutung*. Das
Modell läuft auf Ihrem Computer, und Ihre Notizen verlassen ihn nie. Während der Nutzung belegt es etwa 500 MB
Arbeitsspeicher, die zwei Minuten nach Ihrer letzten Suche wieder frei werden. **Modell und Index entfernen** auf
derselben Seite löscht alles.

### Bessere Ergebnisse durch Ihr Feedback

Aktivieren Sie **Ranking anhand meines expliziten Feedbacks verbessern** unter *Extras ▸ Optionen ▸ Suche*, klicken
Sie dann mit der rechten Maustaste auf ein Suchergebnis und wählen Sie **Relevantes Ergebnis** oder **Kein
relevantes Ergebnis**. Die Trefferarten hinter den markierten Ergebnissen zählen danach mehr oder weniger. Nur
diese Klicks werden verwendet. ZettelApp speichert pro Trefferart eine laufende Summe auf diesem Computer und
nichts darüber, welche Notizen Sie markiert oder wonach Sie gesucht haben. **Gelernte Einstellungen zurücksetzen**
vergisst alles.

## Mehrere Notizen auswählen

In der Notizliste wählen Sie mit Strg+Klick, Umschalt+Klick oder Umschalt+Pfeiltasten mehrere Notizen aus. Klicken Sie
mit der rechten Maustaste auf die Auswahl, um sie zu duplizieren oder in den Papierkorb zu verschieben (im
Papierkorb, um sie wiederherzustellen oder zu löschen), oder drücken Sie Entf, um sie in den Papierkorb zu
verschieben.

*Bearbeiten ▸ Notiz duplizieren* (Strg+D) kopiert eine Notiz: Text, Tags, Quellenlink, Bild, Mindmap, die von ihr
ausgehenden Links und die von Hand geschriebenen Lernkarten. Links auf sie, ihr Alarm und ihr Wiederholungsverlauf
werden nicht kopiert.

## Papierkorb

*In den Papierkorb verschieben* (Strg+Entf) blendet eine Notiz aus, ohne sie zu löschen. Sofort erscheint
eine Schaltfläche zum Rückgängigmachen. Über die Schaltfläche **Papierkorb** unter der Notizliste sehen Sie
die Notizen im Papierkorb: Klicken Sie mit der rechten Maustaste auf eine Notiz, um sie **wiederherzustellen** oder
**endgültig zu löschen**. **Papierkorb leeren** löscht alle darin enthaltenen Notizen nach einer
Bestätigung. Links zu Notizen im Papierkorb werden ausgeblendet und sind nach dem Wiederherstellen wieder
sichtbar.

## Der Verlauf einer Notiz

ZettelApp bewahrt die früheren Versionen Ihrer Notizen im Tresor auf. *Bearbeiten ▸ Notizverlauf…* öffnet
den Verlauf der geöffneten Notiz: jede Version, die neueste zuerst, mit Zeitpunkt und Urheber (Sie, ein
KI-Assistent über MCP, ein anderes Gerät per Synchronisierung oder ein Import).

Wählen Sie eine Version aus, um sie mit der vorherigen zu vergleichen: Änderungen an Titel und Tags werden
oben zusammengefasst, und der Text zeigt Entferntes als `[-entfernt-]` und Hinzugefügtes als
`{+hinzugefügt+}`, zusätzlich farbig. **Diese Version wiederherstellen** stellt Text, Titel, Quellenlink,
Bild, Mindmap und Tags dieser Version wieder her. Das Wiederherstellen ist selbst eine Bearbeitung, der
ersetzte Text bleibt also im Verlauf.

Beim Tippen entsteht nicht für jeden Tastenanschlag eine Version: Eine Bearbeitungssitzung ergibt eine
Version. Jede Version wird 30 Tage lang aufbewahrt, danach die erste jedes Tages und nach einem Jahr die
erste jeder Woche. Wird eine Notiz endgültig aus dem Papierkorb gelöscht, wird auch ihr Verlauf gelöscht,
und *Optionen ▸ Sicherungen ▸ Verlauf löschen…* vergisst den Verlauf aller Notizen.

Den Verlauf des ganzen Tresors und wie Sie alles, was ein Import oder ein Assistent getan hat, auf einmal
rückgängig machen, finden Sie auf der Seite **Aktivität** (Strg+6) unter [Erste Schritte](getting-started.md).
