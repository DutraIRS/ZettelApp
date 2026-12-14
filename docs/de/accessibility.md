# Barrierefreiheit

ZettelApp soll für alle nutzbar sein: mit einem Screenreader, allein mit der Tastatur und bei
eingeschränktem Sehvermögen. Diese Seite fasst zusammen, was die App bietet und wo Sie es einstellen.

## Screenreader

ZettelApp funktioniert mit der **Sprachausgabe** (Narrator) unter Windows und mit **Orca** unter Linux —
beide lesen dieselben Qt-Schnittstellen für Barrierefreiheit, sodass eine App für beide genügt.

Jede Seite und jeder Dialog wurde über diese Schnittstellen geprüft. Jedes Steuerelement hat einen Namen,
auch Schaltflächen, die nur ein Symbol zeigen (ihre Beschreibung steht im Tooltip, den der Screenreader
ebenfalls vorliest). Bereiche werden in der Reihenfolge vorgelesen, in der sie auf dem Bildschirm
erscheinen, und eine Auswahl aus mehreren Möglichkeiten wird als das vorgelesen, was sie ist — die
Navigationsleiste als Reiter, die Ansichts- und 2D/3D-Schaltflächen als Optionsfelder —, nicht als Reihe
gleichartiger Kontrollkästchen.

Was erscheint, ohne den Fokus zu übernehmen, wird angesagt: Meldungen in der Statusleiste und in der
Infoleiste, der Update-Hinweis und die Tipps in der Fensterecke, die Idee, die Sie in der Mindmap
auswählen, und die Antwort beim Lernen, wenn Sie sie aufdecken. Fehler unterbrechen den Screenreader;
alles andere wartet, bis er verstummt. Meldungen, die von selbst verschwinden, bleiben mindestens so lange
stehen, wie Windows seine eigenen Benachrichtigungen anzeigt (*Einstellungen ▸ Barrierefreiheit ▸ Visuelle
Effekte ▸ Benachrichtigungen schließen nach*); wenn Sie diesen Wert erhöhen, haben Sie also mehr Zeit zum
Lesen.

## Die Tastatur

Jede Aktion hat ein Tastenkürzel; die vollständige Liste steht unter [Tastenkürzel](keyboard-shortcuts.md),
und *Hilfe ▸ Tastenkürzel* zeigt dieselbe Liste in der App. Jedes Menü hat außerdem Zugriffstasten:
Drücken Sie **Alt** und dann den unterstrichenen Buchstaben.

Sobald Sie sich mit der Tastatur bewegen (Tab, F6, eine Zugriffstaste), zeigt ein **Rahmen**, wo der Fokus
ist: in der Textfarbe des Designs mit einer Linie in der Hintergrundfarbe darin, sodass er in jedem Design
hervorsticht, auch bei Hoher Kontrast. Er folgt dem Fokus, bis Sie klicken, sodass die Maus ihn nie
hervorruft.

**F6** wechselt wie in anderen Windows-Apps zwischen den Teilen des Fensters: den Seitenschaltflächen, der
Notizliste, der Notiz und der Link-Leiste (auf den anderen Seiten zwischen den Schaltflächen und der
Seite). Jedes Mal landet der Fokus dort, wo Sie in diesem Teil zuletzt waren; Umschalt+F6 geht in die andere
Richtung.

Im Notiztext rückt Tab ein, und in der Mindmap fügt es eine Idee hinzu, daher geht es mit **Strg+Tab**
weiter: Es wechselt zum nächsten Reiter der Notiz (*Notiz*, *Mindmap*, *Lernkarten*), Strg+Umschalt+Tab
zum vorigen. In der Mindmap bewegen die Pfeiltasten zwischen den Ideen, und die **Menütaste** öffnet das
Menü der ausgewählten Idee, in dem Sie sie mit einer Notiz verknüpfen.

Wenn Tab lieber immer weiterspringen soll, aktivieren Sie **Tab springt zum nächsten Steuerelement** unter
*Optionen ▸ Barrierefreiheit*: Tab und Umschalt+Tab verlassen dann den Notiztext und die Mindmap wie jedes
andere Steuerelement. **Einfg** fügt der Mindmap in beiden Fällen eine Idee hinzu.

## Eingeschränktes Sehvermögen

**Größe der Oberfläche** unter *Optionen ▸ Barrierefreiheit* vergrößert Text, Symbole und Schaltflächen
gemeinsam, von 100 bis 200 %, sodass nichts abgeschnitten wird. Sie gilt ab dem nächsten Start von
ZettelApp. Bei *Systemeinstellung verwenden* folgt sie der Einstellung *Einstellungen ▸ Barrierefreiheit ▸
Textgröße* von Windows.

Vier weitere Einstellungen finden Sie unter *Optionen ▸ Allgemein*:

- **Design der App ▸ Hoher Kontrast**: kräftige, schlichte Farben für Text, Rahmen und die Akzentfarbe,
  aus der dunklen Familie. Die anderen Designs (Hell, Dunkel, Schwarz (OLED)) können ebenfalls eigene
  Farben erhalten. *Kontrastreiche Farben* unter *Optionen ▸ Barrierefreiheit* ist derselbe Schalter. Steht
  das Design auf *Systemeinstellung verwenden*, folgt ZettelApp einem Kontrastdesign von Windows in dessen
  eigenen Farben, sodass *Wüste* hell und *Nachthimmel* dunkel bleibt, und wechselt mit ihm.
- **Textgröße im Editor**: 9–20 pt für den Editor, die Vorschau und die Leseansicht.
- **Editor-Schrift**: jede auf dem Computer installierte Schrift, für dieselben drei; *Theme-Standard*
  kehrt zur Schrift des Designs zurück. Das Schriftfeld in der Symbolleiste über dem Titel ändert sie ebenfalls. Auf dem Handy bietet die
  Schriftschaltfläche der Formatleiste Serifenschrift, Feste Breite und Schreibschrift an.
- **Zeilenabstand** und **Abstand zwischen Absätzen**: Prozentwerte, die den Text der Leseansicht
  auflockern, ohne die Textgröße zu ändern.

Die kategoriale Farbpalette für Cluster und Tag-Gruppen wurde in beiden Designs gegen die häufigen
Farbsehschwächen geprüft, und jede Gruppe ist in der Legende des Graphen benannt, sodass Farbe nie das
Einzige ist, was Gruppen unterscheidet.

Sind die *Animationseffekte* von Windows ausgeschaltet (oder ist auf anderen Desktops *Animationen
reduzieren* aktiviert), bleibt der Umriss, der im Abenteuer den Weg weist, ruhig, statt zu pulsieren.
Sonst bewegt sich nichts, außer Sie verlangen es: Der 3D-Graph dreht sich und die Diffusion läuft nur über
ihre eigenen Schaltflächen.
