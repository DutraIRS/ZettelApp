# Changelog

All notable changes to ZettelApp are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.7.3] - 2026-12-27

### Fixed

- **The `.deb` and the `.tar.gz` work on Debian 13 and Ubuntu 24.04.** Those of 1.4.0 to 1.7.2
  were built on a newer Ubuntu and needed glibc 2.43, so the `.deb` was refused and the portable
  program did not start. They need glibc 2.39 now, and each release checks it.

## [1.7.2] - 2026-12-26

### Added

- **Type `\` to pick a link type.** At the start of a line or after a space, `\` lists the link types,
  directed ones in both directions; choosing one writes `part_of::[[` and opens the list of notes.
  In front of a link that is already written, it writes only `part_of::`. When no type matches what
  you typed, the list offers to create one. On Android, the **Link type** button above the keyboard
  opens the same list.
- **Link types that don't exist are pointed out.** A link such as `equivalent_to::[[B]]` whose type
  no one created is marked in the text (a wavy underline on the desktop, red on Android) and reads
  *unknown type* in the links panel. Right-click it (on Android, put the cursor on it) to create the
  type, or to correct a slip.

### Fixed

- **A new link type takes the links already written with its name**, in every note. They stayed
  *Related to* until each note was edited again.
- Removing or renaming a link type also re-reads the links written with its names at once.
- On Android, creating a link type with the name of an existing one no longer replaces that one.
- **Options no longer counts as an edit.** Pressing OK in Options, or changing the theme or the
  editor's font, marked the open note as changed, and it was saved with a new date.
- Notes with thousands of links save faster, and so does opening them in the side panel.
- **Documentation**: the translated pages now cover joining another vault over Wi-Fi, the sync
  folder kept in Options, mind map ideas turned into notes and Anki's compressed packages, which
  only the English pages had. Korean and German wording was made consistent.

## [1.7.1] - 2026-12-24

Transitive link types, and a round of security, bug fixes and speed: safer pairing over Wi-Fi,
flashcards with tables on the phone, and notes made to freeze the app no longer do.

### Security

- **Pairing over Wi-Fi gives nothing away.** Someone on the same network at the moment of pairing
  could record it and work out the key afterwards, from the nine-digit code. The two devices now
  agree on a random key, and the code changes after five wrong tries. Both devices need this
  version to pair. Devices already paired keep syncing, marked *pair again*: do it once more.
- **Notes, imports and synced entries made to freeze the app no longer do.** Text with thousands of
  unclosed brackets or marks could stop the app for half a minute; it now takes a fraction of a second.
  A few crafted lines at the top of an imported Markdown file could stop it for minutes or use up
  the memory; they are now kept as text.
- **Anki packages** are read more strictly: one built with endless rows or huge values is refused.
- **What comes from another device is checked** before it is used: note entries, dates and pictures.
- **Titles and messages show as plain text** on the desktop. A title written as HTML could load a
  picture from a network address, which gives that computer your Windows sign-in's hash.
- On Android, only files lent by other apps can be opened or shared into ZettelApp.

### Added

- **Transitive link types.** Tick **Transitive** for a type in *Options ▸ Link types*, and a link from
  A to B and one from B to C also mean one from A to C. A type such as *Equivalent to* is followed both
  ways; a directed one, such as *Part of*, only in its own direction. What follows is listed under
  **Implied links** beside the note, and in the graph when you ask for it there. Nothing is written into
  your notes, and it is off for every type until you tick it.

### Changed

- **Large vaults are faster.** On a computer, the graph of 5,000 notes is laid out in seconds, where it took
  minutes; renaming a note in such a vault takes a fraction of a second instead of nearly two; and on
  Android, a search after an edit no longer waits for the whole vault to be read again. A graph's
  notes may sit in other places than before.
- **Notes with the same title** are told apart wherever you pick or list links: after `[[`, in
  *Link to Note…*, in the links panel, in the suggestions and on the phone. Each shows a tag that the
  others don't have, as in *Imperative (latin)*, or the date it was created. The link leads to the
  note you picked, whatever happens to the others.
- A table reads as plain words in the note list, in reminders and in quiz choices, without its bars
  and dashes. They no longer count as words.

### Fixed

- **Flashcards on the phone** show their tables, pictures, formulas and code. A table came out as
  one run of words, and the rest was left out. The preview of an Anki import had the same problem.
- **The preview shows the note you open** while the mind map or the flashcards are in front. Back on
  the note's text, it still showed the note before.
- **A tag unticked under *Group*** in the graph's **Tags** menu no longer forms a group through its
  child tags or synonyms. Each tag still ticked has its own group, or its next ticked parent's.
- A time in the header of an imported Markdown file, as in `title: 12:30`, stays as written. It
  came out as 750.
- **Renaming a note to a title another note has** no longer breaks the links to it.
- Notes that arrive from a sync or an AI client are offered after `[[` at once, not only after the
  next edit.
- **Sync over Wi-Fi** no longer stalls when both devices have a lot to send, as on a first sync of
  two large vaults.
- One synced entry this version can't read no longer stops the ones after it.
- A stored date that can't be shown no longer keeps the vault, the history or Insights from opening.
- A very deeply nested JSON file says it can't be imported instead of failing without a reason.

## [1.7.0] - 2026-12-14

Import from Anki, drawings in your notes, a choice of font, and much faster large imports.

### Changed

- Large imports are much faster: 10,000 Anki notes come in in about 7 seconds instead of 52,
  and a first sync no longer slows down as the vault fills.
- Options' pages scroll when they grow past the dialog's height, so no choice at the bottom
  (the new editor text font, the update check) can fall off the dialog.

### Added

- **Editor text font**: choose the font of the note text. On the desktop, any installed font, from
  the toolbar above the title or Options ▸ General; on the phone, Serif, Monospace or Cursive,
  from the format bar. *Theme default* goes back to the theme's own.
- **Import from Anki**: *File ▸ Import…* (and **Settings ▸ Import notes** on Android) takes Anki
  decks (`.apkg`) and whole collections (`.colpkg`), from Anki and AnkiDroid, old and new formats.
  A dialog asks what they become, with a note previewed as it will come in:
  - which decks come in;
  - for each note type, the note's title (any field, or the first card's question), the fields
    that make its text, in any order and with or without their names as headings, and which of
    its card types become flashcards, so a *Basic (and reversed card)* note gives both cards or
    only one;
  - notes only or with flashcards, Anki's schedule (due dates, intervals, ease, lapses) or new
    cards, suspended cards or not, Anki's tags and the deck as a tag.

  Cards come as Anki shows them, from their templates: a cloze note gives a flashcard for each
  deletion, formulas become ZettelApp formulas and pictures come into the vault. Sounds and image
  occlusion cards are left out, and the import says how many. Importing the same package again
  skips what came in before.
- **Drawings**: *Insert ▸ Drawing…*, and a button in the toolbar and in the phone's format bar,
  opens a drawing pad. Draw with the mouse, a finger or a pen: the pen, the highlighter or the
  eraser, six colours (and any other on the desktop) and three line widths, with undo and redo. A tablet pen draws
  thicker the harder you press, and its eraser end erases. The drawing goes into the note as a
  picture, cropped to the ink and on white paper.

### Fixed

- **Insights**: in the table view, each heading now sits over its column. The count column used
  to stretch across the card with its heading centred, far from the numbers at its left edge.

## [1.6.3] - 2026-12-09

Quicker saves on Android, and the Windows update notice follows the Microsoft Store.

### Changed

- **New versions reach the stores by themselves**: each release is sent to the Microsoft Store
  for certification and to Google Play's testers as soon as it's out, as it already was to the
  Snap Store.
- **For contributors**: the lint limit on a function's complexity is 9 instead of 10. The
  functions over it were split into smaller ones, with no change in what they do.

### Fixed

- **Android**: saving a note or a mind map could wait behind slower work the app had queued
  (reloading the notes list, the tags and the note's links), which on a large vault held a save
  up. Saves now go first. While you type, each autosave reloads the list and the links once, a
  reload still waiting being dropped for the newer one, and the tags only when they changed.
- **Update notice on Windows**: the installed and portable copies announce a new version only
  once the Microsoft Store offers it, since that's where **Download** takes you. Before, the
  notice came as soon as the release was out, hours to days before the Store had certified it.
  The website checks the Store every hour, so ZettelApp still makes only its one request.

## [1.6.2] - 2026-12-09

Wi-Fi sync fixes, and a computer can join another computer's vault.

### Added

- **Wi-Fi sync**: a computer that pairs with a computer keeping another vault can join that
  vault, as a phone already could: merge its notes into it, or replace them (a backup copy stays
  on the computer). Only the computer that typed the code is asked.

### Changed

- **Options ▸ Sync** has the Wi-Fi pairing and the paired devices on the page itself, instead
  of a button that opened a second window over Options. *Tools ▸ Sync over Wi-Fi* is as before.
- **Graph**: a left click on a cluster only selects it. Its menu (hide, show only this group,
  quiz, export) is now on the right button, on the cluster's area or on its name in the legend.
  The 3D graph outlines the selected cluster.
- **Android**: on a phone, the notes list, graph, Review and Insights run on behind the bottom
  bar, so the notch around the New note button shows the page instead of a blank gap. The last
  lines still scroll up clear of the bar.

### Fixed

- Phone Wi-Fi sync: with several paired devices in reach, the phone syncs with each of them in turn; before, only the first heard of the edits.
- Sync: an entry another device wrote that this version can't read is skipped instead of stopping the round, and notes from other devices are held to the same limits as notes saved here (text length, source link, picture, mind map, alarm, tags).
- Wi-Fi sync: two rounds at once (two devices syncing with this one) can no longer copy the same changes twice; a device's copy of another's log now measures itself by its own size, and one cut short mid-line is mended.
- Phone notes list: picking notes no longer moves the titles or makes the tag strip jump, and New note steps aside until the picking ends.
- Phone trash: the Delete forever message uses the same curly quotes and apostrophe throughout.
- Phone settings and graph options: a slider's value (text size, spacing, clusters) sits at the end of its title line, and the colour rows show the colour in use instead of a misaligned "Theme".
- Note previews no longer show a typed link's raw "type::" prefix (for example "extends::").
- Phone editor: tag chips line up with the tag field, and the [[ link suggestions use the full width.
- Phone connections: the Suggestions tab shows how many suggestions there are, like the other tabs.
- Phone trash: a note deleted moments ago says "Deleted just now" rather than "Deleted Just now".
- Phone mind map: the bottom actions stay hidden until the map has a first idea, instead of looking usable on an empty map.
- **Graph**: Find in graph finds as you type, as on the phone; Enter still says when nothing
  matches.
- **Activity**: Edit Before Approving… is disabled when there is nothing to approve.
- **Mind map**: the empty map's hint names the Add idea button it means, and the first idea
  opens for its name at once, as every later one does.
- **Android graph**: the 3D view fills the screen, cluster names no longer pile up far from
  their areas (one that would cover another is left to the legend), and a title moves above its
  note when the space under it is taken; found notes' titles come first.
- **Insights** and the status bar count links as the graph draws them: two notes linking each
  other with an undirected type are one link. On the phone, the notes waiting for a link list
  up to 30 and say how many more there are.
- **History**: renaming a note, restoring an earlier version and undoing a change each say so
  (“Renamed «A» to «B»”, “Restored an earlier version of «B»”, “Undid a change to «B»”),
  where they all read “Edited”, on the computer and on the phone.
- **Links panel**: trashing or restoring notes updates the open note's links at once, and
  suggestions show notes' current titles, never one from before a rename.
- **Android**: choosing a tag in the tag strip scrolls the strip to it at the front, and no
  longer puts the cursor in the search box.
- **Android**: moving notes to the trash, from the list or from a note's menu, shows Undo in
  the message, and neither asks first any more (the trash keeps them anyway).
- **Android, held sideways**: a rail at the side, with New note at its top on every tab,
  replaces the bottom bar that took a quarter of the height. Back closes the note open beside
  the list before it leaves the app, and turning the phone no longer clears a mind map's undo
  history and selection.
- **Android graph**: the card of the selected note no longer covers it: the drawing moves the
  note up into view. A card you closed stays closed when you come back to the Graph tab.
- **Android**: screen readers name the Edit, Restore this version, Relate tags, New type and
  Ask your notes buttons.
- **Notes**: a New note closed without writing anything no longer stays behind as an empty
  Untitled note, on the computer and on the phone.
- **Wi-Fi sync**: a device paired while ZettelApp was running was refused with a handshake
  error until Wi-Fi sync restarted, on the computer and on the phone, and a device you had
  forgotten on the computer was still answered until then.
- **Wi-Fi sync**: a computer never listed the devices it found on the network. None showed
  under *Devices in reach*, so it could not type another device's code, and it started no
  round by itself.
- **Wi-Fi sync**: other devices could not find a computer by themselves, because it
  announced no network address.
- **Wi-Fi sync**: when the other device started a round, it could get none of your notes (a
  phone about to join the computer's vault was told it held 0 notes), and what it brought did
  not appear until this device started a round of its own.
- **Wi-Fi sync**: the computer now says why pairing or a round failed, and closing the window
  with Esc no longer leaves the pairing code answering.
- **Wi-Fi sync**: on Android and Linux, a restart of the sync server (as after joining a vault)
  could move it to another port, so a device that could not discover it no longer reached it.
- A frame no longer appears around a list, a button or the graph when a window opens or you
  change page: only Tab, F6 and access keys bring up the keyboard focus outline.
- **Wi-Fi sync**: a round sent every log a device held. A phone that asked to join a computer's
  vault left a copy of its own notes' log there, even when you chose *Not now*.
- **Wi-Fi sync**: two phones with different vaults were both asked to join the other's. Now only
  the one that typed the code is asked.
- The folder picker of *Options ▸ Sync* opens over Options.
- **Mind map ▸ To notes** can be undone as one step (*Activity ▸ History ▸ Undo This Batch*).
  It was filed with everything else done since the app opened, so undoing it undid all of that.
- **Activity ▸ History ▸ Undo This Batch** on a change you made yourself undid everything you
  had done since the app opened. Each thing you do (a save, a trash of several notes, a rename) is
  now a batch of its own. Changes made before 1.6.2 keep their old batch: the confirmation says
  how many changes it would undo.
- **Mind map**: the *To notes* button, which makes a note of each idea, had no icon and
  looked like a gap in the toolbar.
- **Mind map**: an idea whose note you deleted kept its link icon, and *To notes* made no new
  note for it. While its note is in the trash it shows no link now, and *To notes* makes one.
- **Graph**: the boxes of the *Tags* and *Link types* lists, *All* and *None* included, did not
  respond to a click on them, only to one at the left edge of their column.
- Number fields, as in *Options ▸ General*, had their text against the left border.
- Icons were blurry on screens scaled to 125 % or more: they were drawn smaller than shown and
  stretched to fit.
- **Android**: when the save made as you left a note or its mind map failed (as it does while
  the source link is one the app refuses), what you had changed was lost. It is now kept while
  the app is open, and saved when you open the note again. A sync round or an undone batch no
  longer puts the stored text over an edit whose save had failed.
- The outline around tags written in the note text had gaps at its corners.
- **Android 3D graph**: nodes farther back were drawn over nearer ones, so turning it seemed to
  go the wrong way, and dragging up or down did turn it the wrong way.

## [1.6.1] - 2026-12-08

Bug fixes and speed.

### Changed

- **Updates come from the stores**: when a new version is out, the update notice and
  *Help ▸ Check for Updates* no longer open GitHub's release page or fetch the unsigned
  installer. Windows goes to the Microsoft Store, the Snap to the Snap Store and the Flatpak to
  the software centre. No store carries the .deb or the portable folder, so the notice's
  *Download* still fetches their own package file; any other copy goes to the website.
- **The update notice says what changed**, in one sentence in your language.
- **Large vaults are much quicker**: typing no longer lags behind, and lists, searches, wiki
  links, previews, imports and the Trash are faster. At 2000 notes, previewing a note with 400
  links takes 0.08 s instead of 0.6 s, and emptying a full Trash 5 s instead of 37 s.
- **The graph is smooth again** when zooming, dragging a note and orbiting in 3D. Its layout
  needs about 14 MB instead of 200 MB at 2000 notes, and editing a note's text no longer
  computes it again.
- **Photos in the preview** are no longer read again at every keystroke.
- **Android**: the graph pans and spins much faster, Insights opens at once when nothing
  changed, link suggestions learn again faster, and the app is about 10 MB smaller.

### Fixed

- **Renaming a note** wrote a title still being typed into other notes' links. Links now follow
  once you leave the title or the note, and links to an older note of the same title stay.
- **Sync** could drop another device's edit to the note you had open, without listing a
  conflict. Choosing a different synced folder could send and read nothing; such a folder now
  gets every note.
- **Trash**: a link survives the note it points to being deleted and restored, and renames
  reach the notes in the Trash.
- **Links to titles** with `#`, `|`, `[` or `]`, very long or empty titles, and titles that two
  notes share were dead or went to the wrong note.
- **Export and import** keep edit dates, alarms, links, flashcards and nested tags. One odd or
  damaged file no longer stops a whole import, Markdown in other encodings is read or flagged
  instead of garbled, and long titles no longer make file names Linux and Android refuse.
- **Search** looks for punctuation such as `->`, and finds Arabic and Hebrew words typed
  without their article.
- **Editor**: after an emoji, and in right-to-left text, bold, italics, `[[` completion,
  colours and Ctrl+click now act on the right letters. A damaged picture is refused instead of
  showing as nothing.
- **Note list**: Ctrl+click and right-click work on several notes again.
- **Review**: rewording a flashcard during a session no longer leaves it stuck. A quiz that
  cannot start gives the right reason, and very long intervals no longer fail.
- **MCP server**: unusual input no longer stops it.
- **Smaller things**: no error when closing the app while it is busy, graph group names no
  longer print over each other, a refused AI endpoint no longer leaves other options half
  saved, and the *Undo* bar of one vault no longer shows in the next.
- **Android: files**: a file with a long name was refused or closed the app, and so could a
  file that could not be read or written. Folder import skipped names containing
  `: * ? " < > |`. A very long note can now be shared, as a Markdown file.
- **Android: editing**: letters typed while a sync or a rename reloaded the note could be
  overwritten, and a typed tag now shows as it is stored without changing the note's date.
- **Android: graph**: a tap after panning picks the note under the finger, and
  *Recompute layout* rearranges once instead of after every later change.
- **Android: other**: turning the phone no longer restarts a quiz, a phone held sideways shows
  one *New note* button, adding the same link twice no longer closes the app, sorting by
  meaning or distance is remembered, and notes in the Trash are no longer counted in Review.
- **Android: Wi-Fi pairing**: a device that had just paired could be announced a moment before
  it appeared in the list.

## [1.6.0] - 2026-12-08

### Added

- **Options ▸ Sync**: the synced folder and Wi-Fi sync have a page in the Options window. It
  shows the folder chosen last, syncs with it in one click, changes or forgets it, turns Wi-Fi
  sync on or off and opens the paired devices. *Tools ▸ Sync with a Synced Folder…* now starts
  in the folder chosen last.
- **Android: the graph, rebuilt**: flat or in 3D, picked with a 2D | 3D switch (drag to turn
  it, pinch to zoom, or let it turn by itself), coloured by tag or by clusters with a legend,
  each group inside a frontier with its name, as on the desktop, and the desktop's graph
  options in a sheet: the number of clusters and their quality, overlapping groups, pull groups
  together, labels, link types, which tags to show and group. A tapped note can be opened,
  centred on or used as a diffusion source; Find in graph, Recompute layout and Save as image
  are there too.
- **Android: the tag ontology as a graph**: *Tags and concepts* opens on a graph of the tags
  and their relations; tags only in the ontology are grey, and tapping a tag shows its notes.
- **Android: source link, reversing a link, flashcards by hand**: the editor has a *Source
  link* chip (http(s), mailto or zotero:// links, checked as on the desktop, and opened from
  the note); a link of a directed type can be reversed from its menu; and *Flashcards* adds,
  edits and deletes question-and-answer or cloze cards beside those written in the text.
- **Android: sync over Wi-Fi**: *Settings ▸ Sync over Wi-Fi* pairs the phone with the
  computer through a nine-digit code, typed on either side, and the phone joins the computer's
  vault (merging its notes in, or replacing them after a backup). Paired devices sync by
  themselves when they come into reach and shortly after an edit; the phone can also pair with
  a computer at an address typed by hand, for networks that block discovery.
- **Wi-Fi sync: known devices**: once two devices have paired they keep each other's name and
  the address they were last reached at, and choosing one in the list of paired devices (*Sync
  now*, or a double-click; a tap on Android) syncs with it then, even when discovery does not
  list it. The desktop's dialog shows its own address for devices that cannot find it.
- **Android: quiz scope and length**: *Review ▸ Practise* draws on the entire collection, a
  tag's notes or the note opened last and those up to N links away, and asks the number of
  questions chosen; a note's menu has *Quiz on this note's neighbourhood*; *Settings ▸ Anki deck
  name* sets the deck the flashcards go to, as on the desktop.
- **Android: every export format, and backups**: *Settings ▸ Export…* writes a ZettelApp
  archive, Markdown files, a website, JSON, GraphML, Graphviz DOT or an Anki deck, of the
  entire collection, a tag's notes or the note opened last and its links. The vault is backed
  up once a day when the app opens it, keeping the newest few (*Settings ▸ Backups*, with *Back
  up now*), and *Clear History…* forgets every note's history, as on the desktop.
- **Android: suggestion tuning and search ranking**: *Settings ▸ Link suggestions* picks the
  features the suggester weighs, how many it shows, the minimum match and the prior strength,
  and forgets dismissed suggestions; *Settings ▸ Search ▸ Ranking* sets what fuzzy, full-text,
  semantic and tag matches count for. Both are the desktop's settings.
- **Android: line and paragraph spacing**: *Settings ▸ Reading* sets the reading view's line
  spacing and the space between paragraphs, as the desktop's General page does.
- **Android: custom colours**: *Settings ▸ Appearance* chooses the primary, secondary (links),
  highlight (selected text) and text colours over any theme, from a palette or as #RRGGBB, as
  on the desktop.
- **Android: autosave delay**: *Settings ▸ Reading ▸ Save after typing stops for* sets how long
  after the last keystroke a note is saved, from 300 ms to 10 s.
- **Android: Ask settings**: *Connect an AI provider* keeps several API keys by name (add,
  rename, delete, pick the one used), sets Claude's effort and how many notes go with a
  question, and has *Test connection*, as the desktop's AI page.
- **Android: find and replace, web links, formulas, title image**: while editing, the search
  icon opens a find bar that highlights every match, steps through them, matches case and
  replaces one or all (undone in one step); the format bar inserts a web link and a LaTeX
  formula, inline or on its own line, with a live preview; and *Title image* in a note's menu
  picks which of its pictures is shown at its top, or none.
- **Android: Insights as on the desktop**: Topics (the notes grouped by meaning), and a Network
  section with connected parts, clustering, the power-law fit, the degree distribution, bridges
  (betweenness) and central notes (PageRank); each chart has *Show as table*, which a screen
  reader reads out in full.
- **Android: picking several notes**: a long press on a note in the list or in the trash
  starts picking; then each tap picks or drops one, and the bar on top duplicates them, moves
  them to the trash, restores them or deletes them for good, or picks them all.
- **Android: alarms**: *Alarm* in a note's menu sets a day, and a time of day if wanted, at which
  the phone shows a notification for the note, even with the app closed; the note shows its
  alarm, and the list marks notes that have one. Alarms set on the desktop come with a sync.
- **Android: drawn mind maps**: a mind map shows as an outline or drawn as on the desktop
  (pinch to zoom, drag to move, tap to pick an idea, tap it again to rename it); *From links*
  builds one from the note's links, asking before it replaces a map; and the map exports as a
  PNG or SVG picture or as a FreeMind file (FreeMind, Freeplane, XMind).
- **Android: search feedback, Markdown folders and help**: with *Settings ▸ Search ▸ Improve
  ranking from my explicit feedback* on, picking search results offers *Relevant result* and
  *Not a relevant result*, and the kinds of match you prefer count for more (*Reset learned
  preferences* forgets them); *Import Markdown Folder…* imports an Obsidian vault or a Notion
  export; and *About ZettelApp* links to the documentation, updates and the issue tracker.
- **Android: several vaults**: *Settings ▸ Vault ▸ Change* lists the vaults on the phone, opens
  another one, or makes a new one with the starter notes. A synced folder belongs to the vault it
  was chosen in.
- **Android: the adventure**: *The Lost Prince of the Archive* comes to the phone, with the same
  chapters and the tasks and hints said for touch. It is offered once, notices what you do as
  on the desktop, and can be resumed or restarted from *About ZettelApp*; the starter notes
  point to it.
- **Android: a note picked in the graph** also starts a quiz on its neighbourhood or exports it
  with its linked notes, as the desktop's graph menu does.
- **Android: Ask AI button**: *Settings ▸ Ask your notes ▸ Show a button for it on the notes
  list* (off by default).
- **Status messages are announced and wait for slow readers**: the status bar's messages go
  to the screen reader like the info bar's, and every message that goes away by itself
  stays at least as long as Windows' *Dismiss notifications after*. With the system asking
  for less motion (Windows' *Animation effects* off), the adventure's outline stays still
  instead of pulsing.
- **Android: formulas in a math font**: the reading view draws formulas with Noto Sans
  Math (SIL OFL, 480 KB, served from the APK to the WebView and nothing else), whose
  OpenType MATH table makes brackets, braces, roots and big operators stretch to fit what
  they hold; the device's fonts have none, so they stayed one size before.
- **Android: History and Activity**: *History* in a note's menu lists its versions from the
  change journal, each compared word by word with the one before, and *Restore this
  version* puts one back (the open editor reloads). *Activity*, in the notes list's menu,
  is the vault's history, by everyone or by you, AI agents, other devices or imports, with
  *Undo this batch*, a copy as text and the sync conflicts to settle; on a tablet the
  versions and the diff sit side by side. Approving an AI agent's changes stays on the
  desktop, where the MCP server runs.
- **Android: Ask your notes**: in the notes list's menu, or *Ask about this note…* in a
  note's, a question goes to Anthropic, OpenAI or Z.ai, or to Ollama on a computer of the
  same network, with the notes that bear on it, and the answer streams in, its sources a tap
  away; *Copy* it, or *Save as note* (tagged `#ai-answer`, its sources cited). The same
  privacy notice and optional review of the notes as on the desktop come first. Claude is reached over plain HTTP where the Anthropic SDK
  can't be installed, and API keys are kept encrypted with a key in the Android Keystore,
  left out of backups.
- **Android: flashcards to AnkiDroid**: *Send flashcards to AnkiDroid* in Settings adds the
  vault's cards to AnkiDroid on the same phone, in the deck and note types the desktop uses
  with AnkiConnect, pictures included, and updates the ones sent before instead of adding them
  again. AnkiDroid's permission is asked for the first time.
- **Pictures travel through the synced folder**: *Sync with a Synced Folder…* now carries the
  pictures notes show, in the folder's `.zettelapp-sync/assets`; each device copies in the ones it
  lacks, so they no longer have to be copied by hand. Pictures are named after their content, so a
  copy never replaces a different one.
- **Android: sync with the desktop through a synced folder**: *Settings ▸ Sync* picks a folder
  the devices keep synchronised (Syncthing, Nextcloud, Drive…), the one the desktop's *Sync with a
  Synced Folder…* uses. Rounds run when the app starts, when you leave it and from *Sync now*, and
  carry pictures too. The first time, the phone joins the desktop's vault and asks what becomes of
  its own notes: merged in, or replaced after a backup; the starter notes nobody changed stay
  behind, and a note whose id the desktop already uses gets a new one.
- **Android: starter notes for touch**: a new vault on the phone starts with the same ten
  notes, worded for the app: tap a link, the links button, the menus, the mind map's buttons;
  the desktop's keys, side panel and adventure stay on the desktop.
- **Plain http to a model on the local network**: an AI endpoint may now use `http://` on a
  private address (192.168.x.x, 10.x.x.x, fd00::/8…) or a `.local` name, not only `localhost`,
  so Ollama can run on another computer at home; anywhere else it must be `https://`. Provider
  errors point to where the key is set on each platform.
- **Android: search and sort by meaning**: a search also finds notes close in meaning to it
  (LSA, built on the device), and a note found that way alone says *≈ similar meaning*. The
  list sorts by closeness in meaning to the note opened last, or by how few links away from
  it, as the desktop sorts around the open note.
- **Android: import and export**: Settings' *Import and export* saves the vault as a zip of
  Markdown files, or its flashcards as an Anki deck, wherever the system's *Save* dialog
  points (Downloads, Drive, another app), and *Import notes* opens ZettelApp archives,
  Markdown files and zips of them, and Evernote exports from anywhere the system's picker
  reaches. A Markdown file opened or shared from another app comes in as a new note and
  opens. The history names each import after its file, as on the desktop.
- **High contrast follows the system**: with *App theme* on *Use system setting*, turning on
  a contrast theme (Windows' *Aquatic*, *Desert*, *Dusk*, *Night sky*, or another system's
  high contrast) switches ZettelApp to high contrast, and back when it is turned off. On
  Windows it takes the contrast theme's own colours (`GetSysColor`), light or dark, over
  any custom colours; elsewhere the built-in High contrast. *Options ▸ Accessibility ▸
  High contrast colours* is a switch for *App theme ▸ High contrast*, and turning it off
  returns to the theme before.
- **Options ▸ Accessibility ▸ Tab moves to the next control**: Tab and Shift+Tab then
  leave the note text and the mind map like any other control, instead of indenting
  and adding an idea (off by default). **Insert** now adds an idea to the mind map
  too, so the map keeps a key for it.
- **Options ▸ Accessibility ▸ Interface size**: 100–200 %, or *Use system setting*,
  which follows Windows' *Text size* (Qt doesn't). It scales everything together
  (text, icons, click targets) through Qt's scale factor, set before the app starts,
  so nothing clips; a `QT_SCALE_FACTOR` set by hand still wins. Resizing and moving
  the frameless window by its edges and title bar were checked at 150 %.
- **Android: mind maps and formulas**: *Mind map* in a note's menu edits its map as an outline —
  add ideas and sibling ideas, rename, delete, indent, move, link an idea to a note, undo and redo,
  and *Turn ideas into notes* — with the desktop map's keys on a keyboard. Formulas (`$…$` and
  `$$…$$`) show in the reading view as MathML, which the WebView lays out itself with JavaScript
  still off; `core.mathml` reads the LaTeX the desktop draws.
- **Android: Markdown colouring as you type**: the note editor colours headings, list and
  checklist marks, `[[links]]`, tags, flashcard lines and clozes, formulas, code, quotes, bold and
  italics the way the desktop's editor does. Enter in a list starts the next item (the next number,
  an empty box) and an empty item ends the list; *Increase indent* and *Decrease indent* in the
  toolbar, or Tab and Shift+Tab on a keyboard, move lines a level in or out. Compose moves to 1.9,
  whose text fields can style their text.
- **Sync over Wi-Fi** (*Tools ▸ Sync over Wi-Fi…* and *Sync Now over Wi-Fi*): the devices on one
  local network move the sync logs to each other, no synced folder needed. The vault announces
  itself under a hash of its id (the network learns no names); devices pair once through a
  nine-digit code shown on one and typed on the other — the code never travels, it becomes the key
  both keep, and only paired devices are answered over the encrypted connection. A round runs when
  the vault opens, shortly after each edit and from *Sync now*: each side says how far it has read
  every log and receives only what it lacks, then the folder sync's own merge applies. Devices
  relay, so a note reaches the third device through the second, and both ways (folder and Wi-Fi)
  work together. TLS-PSK needs Python 3.13+; the 20 new strings are translated in all ten
  languages.
- **What appears without taking focus is announced**: messages in the info bar, the update notice
  and the teaching tips, the mind-map idea you pick, and the review answer when it is revealed go
  through `QAccessibleAnnouncementEvent` (Qt 6.8+), so the screen reader speaks them. Errors
  interrupt the reader; everything else waits its turn.
- **An *Accessibility* docs page** (docs/accessibility.md, in all 11 languages on the site): screen
  readers, the keyboard, and the *Options ▸ General* settings for text size, spacing and contrast.
- **A focus ring when moving by keyboard**: once Tab, Ctrl+Tab, F6 or an access key moves the
  focus, a ring shows where it is, in every window and theme (the theme's text colour with a line
  of the background inside it, Windows' two-tone focus visual, so one of the two always stands
  out). It follows the focus until the next click, so the mouse never brings it up; menus and
  lists that drop down show their own highlight. Before, only the text fields showed the focus,
  with a thin accent line.
- **F6 moves between the panes**, as in other Windows apps: the page buttons, the note list, the
  note and the links panel (on the other pages, the buttons and the page), landing where the focus
  last was in each and passing a folded pane over; Shift+F6 goes the other way.

- **Renaming writes through to the references**: changing a note's title rewrites `[[old title]]`
  in every other note's text (anchors and aliases kept), so the links other notes declare survive
  the rename. A title that wouldn't sit safely inside `[[…]]` is replaced by the note id, which
  resolves just as well.
- **Duplicate links are a choice**: adding a link that is already there — same notes, same type,
  same direction, either end of an undirected one — achieves nothing, as before. A new checkbox in
  Options ▸ Links, *Allow the same link more than once*, lets the repeated link be created.
- **Text and reading view keep each other in view**: clicking or selecting text in the editor
  centres the same word in the preview, and clicking a word in the preview moves the caret and the
  editor's scroll to it (in the text-and-preview mode). Clicking the word already in view again
  does nothing.
- **The tag ontology reaches the graph**: colouring by tags groups synonyms and child tags with
  their root tag (the ontology's first ancestor), and the graph says so in the quality line.
- **A tag-filter rule you can pick**: the Tags popup states its rule and carries a checkbox —
  hide a note when any of its tags is unticked (the old behaviour), or only when every tag of the
  note is unticked.
- **Local models with Ollama** (*Options ▸ AI assistant*): a local provider preset whose endpoint
  defaults to `http://localhost:11434/v1`, no API key (a placeholder goes on the wire instead),
  a three-second liveness check that fills the model box with the server's installed models from
  `/v1/models`, and Ask-your-notes note chunks bounded to the provider's context window. When the
  daemon is unreachable, the suggested model names stay and retrieval keeps running on LSA.
- **Mind map to notes** (mind-map tab ▸ *To notes*): every idea without a note becomes one,
  linked to its parent's note in one step; the notes' ids are written onto the nodes, so running
  it again creates nothing twice.
- **A high-contrast theme** (*Options ▸ App theme ▸ High contrast*): pure black under pure white,
  borders that state themselves and one loud accent, for low vision.
- **Sync with a synced folder** (*Tools ▸ Sync with a Synced Folder…*): point at a folder your
  devices keep synchronised (a cloud folder, a network drive, a USB stick) and each device keeps
  its own append-only log there, HLC-stamped (hybrid logical clocks). The greatest stamp per note
  wins, so concurrent edits converge to the same state everywhere without a server. Notes travel
  whole: text, source, picture reference, tags (with which were added by hand), mind map, alarm
  and deletion. Picture files stay out (copy the vault's `assets` folder across), and the links
  table, like the review history, stays behind (links written in the text come back with the
  text). The user guide explains it under *Export and import ▸ Sync between devices*.

- **A history of every change**, kept inside the vault: notes created, edited, trashed, restored
  and purged, and links added, removed, re-typed and reversed, each with who made it (you, an MCP
  client by name, a synced device, an import) and what was there before. Typing folds into editing
  sessions; every version stays for 30 days, then the first of each day, and past a year the first
  of each week. Deleting a note for good deletes its history.
- **A note's history** (*Edit ▸ Note History…*): every version of the open note, with who made it
  and when, each compared with the one before — title and tags summed up, the text as a word diff
  marked `[-removed-]` and `{+added+}` (in colour too, but never only in colour) — and *Restore
  This Version*, which puts back the text, title, source, picture, mind map and tags. Restoring is
  an edit of its own, so the text it replaces stays in the history. *Options ▸ Backups ▸ Clear
  History…* forgets the history of every note.
- **AI agents' changes wait for your approval** (*Options ▸ MCP server ▸ Hold their changes for my
  approval*, on by default): a note or link an MCP client creates is held as a proposal, with a count
  in the status bar, until you approve it, edit it first, or reject it with a reason the agent can
  read. The agent gets the note's id at once, can link to it and read it back, and a new
  `list_my_changes` tool tells it what you decided. No tool can approve anything.
- **The Activity page** (Ctrl+6): changes to approve, sync conflicts, and the history of the whole
  vault — who changed what and when, filtered by you, AI agents, other devices or imports — with
  *Undo This Batch…* for an agent's session, an import or a sync round, and *Copy as Text*.
- **Sync says when it replaced your edit**: when another device's later edit wins over an edit made
  here that hadn't been synced yet, the round says so and the note appears under *Activity ▸
  Conflicts*, compared with your version: *Keep Mine* puts yours back everywhere, *Keep Theirs*
  leaves it.
- **A Google Play button on the website** (all 11 languages), shown to Android visitors in place
  of the desktop downloads. It stays out of the site until the app is listed: then set
  `GOOGLE_PLAY_LISTED` in `tools/website.py` and rebuild.

### Changed

- **Android: New note in the bottom bar**: on phones New note is a "+" docked in a cradle in
  the bottom bar; the bar hides on screens opened over the tabs, such as the editor.

- **Android: the notes list's sort menu**: each way to order the list has an icon that tells it
  apart, and the two that order the list around the note opened last say so in a line under
  their names instead of in a sentence that wrapped.
- **No new features are planned**: ZettelApp is considered functional and complete as of 1.6.0,
  and gets bug fixes from here on. The README, the website and the FAQ say so in every language
  and ask for bug reports and ideas in GitHub issues; the roadmap is gone.
- **For contributors: a copy run from a checkout keeps to itself**: `python -m zettelapp`, the tests
  and the tools keep their settings, logs, backups, caches and default vault in the checkout's
  `.dev-profile/` folder, whatever the shell sets, so they never open, migrate or rewrite the
  vault and settings of a ZettelApp installed on the same computer (a source run had moved an
  installed 1.5.0's vault to the new schema, which 1.5.0 then refused).
- **For contributors: no function is more complex than 10** (ruff's C901, checked in CI). The
  functions that were over it are split into named steps, each shown to behave as before.
- **The tag ontology opens on its graph**: the whole ontology at a glance, with the List tab
  beside it for removing relationships (*Remove selected* shows with the list only).
- **The Snap Store's badge** on the website's Download section (in each language Snapcraft offers)
  and in the README, which now also lists the Microsoft Store, the Snap and the Flatpak bundle.
- **Down at the last line of the editor puts the caret at the end of the line, and Up at the
  first one at its start** (Qt used to leave the caret where it was). A wrapped line counts its
  visual lines: only the true edge snaps.
- **The graph's k number owns up to what it does**: it steers only the two cluster modes, so the
  spin is disabled while colouring by tags or nothing, and its tooltip says so.
- **MCP**: `create_note` answers `status: "created"` (or `"pending_review"`), and `add_link` refuses a
  link from a note to itself instead of answering `added: false`.
- **Sync logs** record, with each change, the version it was made on (`base`), which is how a round
  tells a conflict from an edit that built on the other device's. Older logs still import.
- **Disabled checkboxes look disabled**: a greyed box and muted text, in every theme.
- **All ten translations were read through in full**
  and corrected: the app with its starter notes and the adventure, the user guide with the
  tutorial, and the website. The tutorial's examples are now in the reader's language, and every
  website language says ZettelApp runs on Windows and Linux.
- Docs: 1.6.x is the supported version in SECURITY.md; the README says imports are checked and
  size-limited (not "sandboxed"); and the MCP switch is described as a consent switch for
  ZettelApp's server, not a lock against other programs (all 11 languages).

### Fixed

- **Release builds include zeroconf**, without which Wi-Fi sync could not find devices in the
  installed app.
- **Quiz on this note's neighbourhood** asks typed answers when the notes have too few
  flashcards for multiple choice, instead of finding nothing to review.
- **Graph ▸ Recompute layout** draws a new layout instead of the same one again.
- A cluster with no keywords is named "Cluster 1", not "Cluster 1:".
- **Wi-Fi sync**: a round sends the edits made on this computer since the last one in the
  same round, instead of the next; the round no longer reads the vault from a worker thread;
  and opening or closing the dialog on a computer with Wi-Fi sync on no longer fails to update
  what the network is told.
- **Android**: filtering the notes by a tag that no note has (one only in the ontology) shows
  the tag above the list, so the filter can be cleared.
- **The focus ring no longer fails on a page itself**: with the keyboard focus on one of the
  pages (Ask, Activity, Graph…), placing the ring raised an error, because the pages keep the
  main window in an attribute named like Qt's `window()`.
- **Links to a heading work in every language on the website**: the site built its anchors
  without accents, Japanese voiced marks or composed Korean syllables, unlike GitHub, so a link
  written for one missed on the other. Anchors now keep them, as GitHub does.
- **Android: *Share* in a note's menu** shared its string with the Insights column for a share
  of the paths, so most languages showed the word for *proportion*; it has its own string now.
- **Screen readers can name and place every control**: Narrator and Orca read a name for each
  button, field, list and table (icon-only buttons used to read out an icon-font glyph or nothing,
  and the search fields' clear buttons had no name). They read the panes in the order they show
  (the note list came after the note), the page rail as tabs and the view, scope and 2D/3D buttons
  as radio buttons, not check boxes. A note in the list is named by its title, with the rest of
  its row after it, rather than by its title and the start of its text. A test walks every page
  and dialog for all of it.
- **What Narrator gets, checked on Windows itself** (its UI Automation tree, read natively): a link
  in the side panel is read on one line, *Linking notes, Supports*, adding *from a [[link]] in the
  text* when the text made it; a suggested link is named by its note and says why in plain words
  (its tooltip's table used to be read out tag by tag); the note's picture has a name; decorative
  icons (the light bulb, the icons of the info bar, the update notice and the adventure's task, the
  window's own icon, the About logo) are skipped rather than read as "image"; and the rows of Note
  History and *Activity ▸ Conflicts* are read on one line. The audit test now also catches a row
  named over two lines, markup in a description and a picture without a name.
- **The status bar's counts follow every change** the vault makes, however it is made: removing
  a link from the side panel, for one, left *N notes · N links* as it was.
- **The mind map has a way out by keyboard**: Tab adds an idea there, and so did Ctrl+Tab, which
  now leaves the map for the note's next tab, as it does from the note's text. The menu key opens
  the selected idea's menu (*Link to note…*, *Open linked note*), which only a right-click reached:
  it opened the empty canvas's menu.
- **A suggested note opens from the keyboard**: its title in the side panel answered only a click;
  it is now a link Tab reaches and Enter or Space opens, read as a link a screen reader can press.
- **Strings that stayed in English**: the review grades (*Again / Hard / Good / Easy*), the export
  formats, the AI effort levels, *Other* in the charts, the count of replacements, *No tip* for a
  link type's arrow, and the key names in the Keyboard Shortcuts window (now *Strg*, *Umschalt*,
  *Maj*… as the interface's language writes them).
- **Options opens where you left it**, at the size you left it; the first time, centred on the main
  window and fitted to its screen. It used to open wherever the system put it.
- **MCP in the Flatpak and the Snap**: *Options ▸ MCP server* now points clients at
  `flatpak run` or `snap run`, which reach the app's MCP switch, and *Add to Claude Desktop*
  writes Claude Desktop's real configuration file instead of one inside the sandbox.
- `SHA256SUMS.txt` on the release page also lists the `.flatpak` and `.snap` downloads.
- **Dates in an English interface are written in English**: with the interface in English on a
  Windows in another language, dates came out in the system's language (*10 mai 2026*). They
  now read *10 May 2026*, in the order the system's country writes them (day first in Germany,
  month first in the US); where Qt has no English for that country, day first with a 24-hour
  clock. Other languages also follow the system's country (Spanish on a US Windows writes
  *10/5/2026*), and keep the system's own formats when it speaks the same language.

### Security

- **Windows alarm toasts no longer build PowerShell from note text.** A title or text with a
  typographic quote (‘ ’ ‚ ‛) could end PowerShell's string and run commands, from a note
  imported from someone else's archive or synced into a shared vault. The toast's text now reaches
  PowerShell in base64. The same bug kept alarms such as “Don’t forget” from showing at all.
- Imported alarms whose time has passed come in as already announced.
- **Linux alarm notifications** show the note's text as plain text: markup such as links or
  images in a note is no longer drawn by GNOME Shell or KDE Plasma.
- **Releases**: the signing certificate and the Snap Store credentials are given only to the steps
  that use them, and third-party actions are pinned to commits.

## [1.5.0] - 2026-11-25

### Changed

- **One top row on Windows** (roadmap item 10): the app's icon, the menus, the window's title and
  the minimise, maximise and close buttons share one row in the theme's colours, instead of
  Windows' title bar above the menu bar. The window still snaps, resizes from every edge, keeps its
  shadow and rounded corners, and maximises on a double click. Linux keeps the desktop's own title
  bar.
- **Notes in the rail (or Ctrl+1) brings a folded note list back**: there is nothing else to see
  on that page. Opening a note from the graph or elsewhere still leaves the list as it was.

### Added

- **Diffusion in the graph** (*Graph ▸ Diffusion*): select a note and watch its influence spread
  through the network in a five-step loop, by link distance (one link further at each step) or by
  links weighted by similarity (a random walk with restart that favours links between notes alike
  in meaning). Notes run from deep red to yellow as their share falls, unreached notes turn grey,
  and the legend explains the colours; in 2D and 3D.
- **Preview and Reading view options** (*Options ▸ General*): whether a single line break starts a
  new line or lines join into one paragraph (standard Markdown), alignment at the start or
  justified, line spacing and the space between paragraphs. They apply wherever notes are shown
  read-only: the preview, the Reading view, Review and Ask.
- **Ask your notes: send the open note's neighbours** (*Send ▸ Every note in the scope, nearest
  first*): with *Current note and linked notes*, every note within the depth chosen goes, nearest
  first, instead of only the most relevant. **Review before sending** shows the notes about to be
  sent, to untick any first.
- **Network measures in Insights**: connected parts, the clustering coefficient and transitivity,
  the degree distribution with a power-law exponent (fitted by maximum likelihood when the vault
  is big enough), and the notes that bridge the network (betweenness) or sit at its centre
  (PageRank).
- **Arrow tips at each end** (*Options ▸ Link types ▸ Tip at the start*): a directed link type can
  start with a different tip from the one it ends with, and an undirected type can have tips, the
  same at both ends. Graph, samples and the SVG, GraphML and DOT exports draw them. The vault's
  schema goes to version 6; older ZettelApp versions won't open a vault after this one has.

### Fixed

- **The first window fits the screen**: on its first start the window took 1440 × 900 whatever the
  screen, so on a small one (a 1366 × 768 laptop) it ran off the edge, and Xfce leaves it there.
  It now shrinks to the screen's free area.
- **Pictures fit the Reading view's column**: a picture was scaled to the whole preview's width, so
  in Reading view a wide one stuck out of the centred column and the preview scrolled sideways (a
  little in Split view too). It now fits the text's width, and follows it: a picture kept the
  size it was loaded at, so after switching to Reading view or resizing the window it was sized
  for the old layout.
- **Diffusion's legend title wraps**: *Diffusion from “…”* was cut off at the legend's edge when
  the note's title was long ("Welcome to ZettelAp"); it now goes onto a second line.
- **An alarm's notification has an Open note button on KDE Plasma and GNOME**: they made the
  notification's only action the click on it and showed no button. The button is now sent too,
  except to Xfce's notification service, which already showed it.
- **The website on phones**: links to a section (*Download*, *Features*) no longer hide its heading
  under the header; the menus close once a link in them is followed (and on Escape); the Linux
  install commands stay on one line and scroll sideways instead of breaking mid-word, and read
  left to right on the Arabic page; in Arabic the menu
  opens under its button. A screenshot opens full size when tapped (the dark one in dark mode).
- **The mind map** no longer opens with the central idea highlighted, and a click on the empty
  canvas lets go of the selected idea, as in the graph. The first arrow key picks the central
  idea.
- **The window's top row on Windows**: the menus sat a few pixels above the row's middle; they
  now line up with the icon, the title and the window buttons.
- **The fold tabs** show only their chevron: the grip dots are the sash's own, halfway down.
- **Imports from Obsidian**: links by path (`[[Folder/Note]]`) and to a block (`[[Note^id]]`)
  now link to the note; where two notes share a name, a bare link goes to the one nearest the
  vault's root, and links to a title that two notes share name the note by its id, so they
  can't land on the wrong one (also a note of that name already in the vault).
- **Imports from Evernote**: list items from Evernote 10 keep their text on the bullet's line,
  checklist items in a list become checklist lines, tables become Markdown tables, and code
  blocks are fenced.

## [1.4.0] - 2026-11-23

### Added

- **Black (OLED) theme** (*View ▸ Theme*, or Options): the dark theme on true black.
- **Your own colours** in *Options ▸ General*: a primary colour (buttons and other accents), a
  secondary colour (links), a highlight colour (selected text and find matches) and a text colour,
  over any theme; each can go back to the theme's own.
- **Folding side panels**: the note list and the links panel each have a small tab near the bottom
  of their edge that folds them away to give the note more room, and brings them back; dragging the edge resizes them
  and a double-click on it folds them too. *View ▸ Note List* (Ctrl+Shift+L) and *View ▸ Links
  Panel* (Ctrl+Shift+K) do the same, and ZettelApp remembers each panel's state.
- **Reading view** (roadmap item 9): the third editor mode shows the note alone, as a centred
  column of comfortable width at the editor's text size, with the title and source link locked
  (an empty source link is left out). A tab between the text and the preview folds the text away
  and brings it back, like the side panels' tabs and in line with them. The mode chosen is kept
  for the next start; a new note still opens with its text, and the next note opens in Reading
  view again.
- **The adventure card's story** is set in justified paragraphs with space between them (aligned
  to the start in Chinese and Japanese, where justifying stretched the gaps around Latin words).
- **Android (alpha)** (roadmap item 5): a native Kotlin/Compose app in `android/` runs the Qt-free
  Python core on device through Chaquopy, with a notes list, title search, editing and creating
  notes, a tag filter, links and backlinks, a graph, Insights, flashcard review, the trash and
  `zettelapp://note/<id>` deep links. A new vault starts with the starter notes. The vault lives in
  the app's private storage (scoped storage denies SQLite the shared `Documents` folder), API keys
  stay in memory for the session, and
  AnkiDroid detection plus `zotero://` links go through Android intents. The desktop apps are
  unchanged; `paths` and `core.secrets` gained explicit Android branches so the platform dispatch
  stays correct (`sys.platform` is `linux` on Android).
- **Linux support** (roadmap item 2): ZettelApp now runs on 64-bit Linux desktops, on X11 and Wayland.
  - New install options: a `.deb` for Debian-based distributions and a portable `.tar.gz`, built by
    `packaging/build-linux.sh`. A Flatpak manifest (`packaging/flatpak/`, freedesktop 24.08) and a Snap
    recipe (`packaging/snap/`, core24 with the GNOME extension) live in the repository; store listings
    are planned, and releases can already publish the Snap when store credentials are configured.
  - API keys are stored in the Secret Service (GNOME Keyring / KWallet) instead of Windows Credential
    Manager. Without a keyring they are kept in memory only, as before, and *Options ▸ AI* and the
    *Ask* page say so; a keyring that refuses (a dismissed prompt, a locked collection) gets an error
    message. Nothing changes on Windows.
  - Alarms show a desktop notification through the desktop's notification service, also on desktops
    without a tray such as GNOME; clicking it (*Open note*) opens the note, as the toast does on
    Windows.
  - Notes default to `~/Documents/ZettelApp` (the desktop's own Documents folder, through
    `xdg-user-dir DOCUMENTS`, so `~/Documentos` on a Portuguese desktop), settings live in
    `~/.config/ZettelApp`, caches and generated images in `~/.cache/ZettelApp`: the XDG base
    directories, instead of `%LOCALAPPDATA%`.
  - Where the Windows icon fonts are missing, icons come from the desktop's icon theme when it has a
    monochrome symbolic icon of the same meaning (Adwaita, for instance), and otherwise from the
    Fluent UI System Icons, the open-source set the Windows glyphs belong to (MIT licence, a small
    subset bundled by `tools/fetch_icons.py`): the same pictures as on Windows, including the Graph,
    Insights, Review and Mind map icons and the language-specific Bold and Italic letters, drawn
    sharp at any scaling and in the theme's colour. Mind map nodes linked to a note show their link
    icon again.
  - The theme follows the desktop's light/dark setting as Qt's platform theme reports it (on Xfce,
    the GTK theme) and switches when it changes. The accent colour is GNOME's on GNOME, KDE's on
    KDE and the settings portal's where it offers one, in a lighter or darker shade per theme as
    Windows does; desktops without an accent setting, such as Xfce, keep the Windows blue.
  - Text uses the desktop's own font (whatever GNOME, KDE, Xfce… are set to) at the app's usual
    sizes, so layouts match Windows; code in the preview uses the desktop's monospace font, and
    formulas use the serif and maths fonts Linux distributions ship. Graphviz exports made on Linux
    name `sans-serif` after Segoe UI, so diagrams drawn from them don't fall back to a serif font.
  - `zettelapp://` links from Anki cards open the matching note: the `.deb` ships a desktop entry
    advertising the scheme, and other installs register a user-local one from
    *Options ▸ Desktop integration* (also from a folder whose name has spaces).
  - Revealing a file in the file manager selects it through `org.freedesktop.FileManager1`, also when
    the file manager isn't running yet (Thunar, Nautilus, Dolphin and Nemo start on demand); a folder
    opens as on Windows, and without that service the file's folder opens.
  - The MCP switch holds a lock that the system releases when ZettelApp exits in any way, so MCP
    clients are refused as soon as ZettelApp closes, even after a crash.
  - The update notice's *Download* button offers the `.deb` to the `.deb` install, the `.tar.gz` to
    the portable folder and the software centre to Flatpak and Snap.
  - On Linux, links to local files in notes accept only absolute paths on the same machine: network
    shares, `file://` URLs with a host and control characters are refused before any lookup.
- CI now runs the tests on Ubuntu as well as Windows, builds and self-tests the Linux packages on every
  pull request, and releases carry the `.deb` and `.tar.gz` alongside the Windows installer.
- **Reverse names in the text**: with a directed type such as *Discusses* / *Discussed by*, a note can
  write `discussed_by::[[A]]` for the link A → this note. Types are also written by their name
  (`apoia::`), and built-in types answer to their English names in any language. A directed type
  whose reverse isn't named yet reads "Reverse Nameon", and `reverse_nameon::` always works.
- **Write links in both notes** (*Options ▸ Link types*, off by default): a `[[link]]` added in a
  note's text is also written in the linked note's text as seen from its side (`discussed_by::[[A]]`
  for `discusses::[[B]]`), at its end or start, and taken out again when the link is deleted.
- **Note list ordered by closeness to the open note**, by meaning (LSA, the new default) or by the
  fewest links away. The open note comes first and the order follows it as you move between notes.
- **Graph filters with checkboxes**: *Link types* is now a list of checkboxes that stays open, and a new
  *Tags* list has *Show* (hide the notes with a tag) and *Group* (a tag that forms no group and doesn't
  count for clusters, for tags like `#todo`) for each tag. The choices are kept between sessions.
- **Microsoft Store package**: `packaging/build.ps1` also builds `dist/ZettelApp.msix` (with the
  Windows SDK). In the package the app leaves updates to the Store, links come from its manifest, and
  the MCP server is reached through a `zettelapp-mcp.exe` alias.
- **Find and replace in a note**: Ctrl+F in the note text (Ctrl+F again searches all notes), Ctrl+H to
  replace one or all matches.
- **Several carets**: Alt+Shift+click (or Alt+click) adds a caret; typing, deleting and moving happen
  at every one. Alt+Shift+click works on Linux desktops that keep Alt+click for moving windows (Xfce,
  KDE before Plasma 6).
- `PRIVACY.md`: the one automatic network request (the update check) and what else is sent, and when.
- The local graph says which note it is centred on (*Around "…"*), or that no note is open.

### Changed

- *Options*: the *Windows integration* page is now *Desktop integration*, and on Linux it configures a
  `zettelapp` (not `zettelapp.exe`) MCP binary and a Claude Desktop config under `XDG_CONFIG_HOME`.

### Fixed

- **Clicking an alarm notification on Windows 11 showed the desktop** instead of the note:
  Windows never passed the click on Qt's tray balloon to the app. Alarms are now a Windows
  reminder toast with the app's icon, the note's title and text, and **Open note** and
  **Dismiss** buttons; it stays until you choose, and opening it brings the window back as it
  was (maximised stays maximised). It opens the note through its `zettelapp://` link, so the
  installed app and the Store app use it; a portable copy does once links are registered in
  *Options ▸ Desktop integration*, and shows the old balloon otherwise.
- *Options ▸ General ▸ Editor text size* now applies from the start: the note text was always
  11 pt and the preview the interface's size until Options was saved again.
- Closing a vault (or switching to another) while the note list was being reordered by closeness
  raised an error in the background.
- The preview spaced paragraphs, headings and lists unevenly and used a smaller text than the
  editor. Every block now leaves the same space below it, a heading more above it, and the
  preview follows the editor's text size (also in Review and Ask).
- A change of the desktop's accent colour was followed only after a restart. The app now
  follows it at once: on Windows, on GNOME 47+ and on KDE Plasma 6.
- KDE Plasma: *Show in folder* and local file links opened whichever file manager owned the
  `org.freedesktop.FileManager1` D-Bus name (Nautilus, when installed). When Dolphin is the
  default file manager, Dolphin now shows the file.
- Windows: file dialogs (insert image, link to a file, mind map export, save graph image) opened
  the working folder, which from the Start-menu shortcut is the install folder. They now open the
  folder used last, or Documents.
- A maximised window came back un-maximised after clicking an alarm or a `zettelapp://` link.
- Menu access keys were used twice in some menus (in English, and more in translations); every
  item now has its own, in every language.
- A message strip on screen kept the old theme's colours after a theme switch.
- Alt+click on the caret just added takes it away again.
- Icons follow a theme switch made while ZettelApp runs (*View ▸ Theme*, or the system turning dark);
  they kept the old theme's colour, nearly invisible on dark.
- In the find bar, Tab goes from the search straight to *Replace with*.
- A system keyring that answers with an error (locked, refused or timed out) no longer crashes the
  *Ask* page: it shows no key, and *Ask* reports the keyring's error.
- Replaced link suggestions no longer stay drawn under the new ones while a dialog is open.
- Note list snippets keep underscores inside words, so `supported_by:: [[…]]` no longer shows as
  `supportedby:: …`.
- *Help ▸ Donate* has its own access key (Alt+H, O in English) instead of sharing D with
  *Documentation*; the same clash is fixed in Arabic, Chinese, French, Japanese, Korean, Portuguese
  and Spanish.
- On Linux, *Insert ▸ Image…*, *Link to a File…*, the mind map export and *Save graph as image*
  open the folder used last (Documents the first time), as on Windows, instead of the folder
  ZettelApp was started from.
- Markdown files saved with a byte-order mark (as Notepad and other Windows editors do) keep their
  front matter (title, tags, aliases) when imported; JSON exports with one import too.
- Importing a Markdown folder no longer follows symbolic links to notes or images outside that
  folder.
- On Linux, the settings, data (logs, backups, search index) and cache folders are made readable by
  your account only (0700), and so is the log file (0600), whatever the umask; folders made by an
  earlier version are tightened at the next start.
- `---` under a line of text drew a heading in the preview (a Markdown "setext" heading) while the same
  `---` elsewhere drew a rule, and the editor showed neither as a heading. It is now always a rule, and
  indented lines are no longer code blocks (fence code with ```), so the preview reads like the editor.
- Cloze cards in a table: the prompt was capped in height, so the blank could sit out of sight and the
  card looked like the whole table with nothing hidden; revealing printed the table again. The prompt
  now fills the card, the blank is bold and scrolled into view, and the answer fills it in place.
- Bold or Italic on part of a bold or italic stretch nested a second one (no visible change); it now
  takes the formatting off that part (`*homo nov*os`).
- The Linux app ID is `io.github.dutrairs.zettelapp` (it was missing an r).
- An undirected link written in both notes is drawn once in the graph and listed once in the side panel.
- A click on empty space in the graph unselects the note.
- The link types list in *Options* (and the note picker and Zotero results) no longer starts with
  overlapping rows.
- Wording no longer assumes Windows on Linux: the *App theme* and *Language* options and the
  *View ▸ Theme* menu say "use system setting", privacy notes about API keys say "the system
  keyring", the About dialog says "for Windows and Linux", and *File ▸ Show Vault in File Manager*,
  the hints on file links and the welcome notes say "file manager" instead of "File Explorer".
  Translations updated in all 11 languages.
- A link to a local file whose address contains a tab or a line break is refused, instead of
  silently pointing at the file named without those characters.
- Links to local files whose names contain spaces or accented letters open again: the renderer now
  decodes the link destination before looking the file up (markdown-it writes destinations
  percent-encoded).

## [1.3.1] - 2026-11-05

### Changed

- Bold and Italic (buttons, Ctrl+B and Ctrl+I) work like a word processor's: pressing again removes them,
  spaces and list, heading or quote marks at the edges of the selection stay outside the markers, each
  selected line is formatted on its own, and the text stays selected so both can be combined.
- The Bold and Italic buttons show the letters Windows uses in each language: N in Portuguese and
  Spanish, G in French and Italian, F in German, Ж in Russian, and so on.
- After `[[`, the best match is highlighted, so Enter or Tab takes it. Titles that start with what
  you typed come first, and accents don't matter.
- Search results that only semantic search found say *≈ similar meaning*, and *Options ▸ Search*
  says that semantic search works in the search box. The link suggestions name their own semantic
  similarity (LSA), which doesn't use the language model.
- The note list's sort order is a menu behind an icon, next to the tag options, so *All tags* fits in
  every language. A tag too long for its box ends in "…" and shows in full on hover.

### Fixed

- Bold inside italics, and bold italics, show as bold in the editor and the preview.
- An autosave while the `[[` list is open no longer clears the highlighted note.
- The match strength of suggested links ("possible", "likely", "strong") and the "3 of 8" note
  count are translated.
- Tests and the screenshot tool no longer write backups, search indexes or caches into the real
  ZettelApp data folder.

## [1.3.0] - 2026-11-03

### Added

- Import Evernote exports (`.enex`): text, tags, pictures, checklists, source links and dates.
- Markdown imports turn links to other Markdown files (as Notion and some Obsidian vaults write them),
  `aliases` in the front matter and embedded notes (`![[Note]]`) into note links, and leave Notion's
  long IDs out of titles.
- An unticked installer option, *Set up semantic search*: ZettelApp then downloads the language
  model the first time it starts and turns semantic search on.
- In the 3D graph, Ctrl+drag a note to move it.
- A **Graph** tab in *Tools ▸ Tag Ontology…* draws the ontology.

### Changed

- Notes in the 3D graph are shaded like spheres instead of flat discs.
- The website's screenshots show the current version, with English dates on any computer.

### Fixed

- Group names in the 3D graph no longer overlap.

## [1.2.1] - 2026-11-03

### Fixed

- Opening a note whose stored time has no time zone no longer crashes the app.

## [1.2.0] - 2026-11-02

### Added

- **Tag ontology** (*Tools ▸ Tag Ontology…*): say that a tag is the parent, a synonym or a related concept
  of another, and tag filters and searches follow. ZettelApp archives carry it, and MCP's `list_tags`
  returns it.
- **Hybrid search** in the note list: full text, typo-tolerant titles and tags, and the tag ontology, fused
  into one ranking whose weights can be set in *Tools ▸ Options ▸ Search*. Results show the part of the
  note around your word.
- **Semantic search** (optional, off by default): after a one-time 135 MB download you ask for, a language
  model on your computer finds notes by meaning, across languages. Your notes never leave your computer.
- An unticked installer option, *Set up semantic search*, downloads the model on the first start.
- **Adaptive ranking** (optional, off by default): right-click a search result to mark it as relevant or
  not, and the kinds of match you prefer count for more.
- Vaults move to schema 5 when opened; older versions of ZettelApp can't open them afterwards.

### Changed

- The update notice's **Download** button fetches the installer directly on installed copies; portable
  copies still open the release page.
- The MCP server is stricter about malformed requests, and `tag:name` also follows the tag ontology.
- The 3D graph stops rotating while it isn't visible.

### Fixed

- Searching Chinese, Japanese or Korean text now finds words inside longer runs of characters.
- A search combining a tag filter and a very common word could miss tagged notes.
- API keys are never sent to another site when a provider redirects a request.
- A timestamp without a time zone in an imported file is read as local time.
- Dialogs are freed when closed; each one used to stay in memory until the app closed.
- *Computing layout…* and *Analysing…* no longer stay on screen when another program changes the vault.

## [1.1.1] - 2026-10-29

### Added

- Select several notes in the list (Ctrl+click, Shift+click, Shift+arrows) to duplicate, trash,
  restore or delete them together; Delete moves the selection to the Trash.
- Duplicate a note (*Edit ▸ Duplicate Note*, Ctrl+D): its text, tags, picture, mind map, the links
  it makes and its hand-written flashcards.
- In the 2D graph, click a group's area to select it and drag it to move all its notes.

### Changed

- The website is built with [Rational Web](https://github.com/DutraIRS/Rational-Web). It looks and
  works exactly as before, with a "Proudly developed with RationalWeb" line in the footer.

## [1.1.0] - 2026-10-28

### Added

- **The Lost Prince of the Archive**, an optional first-run adventure that teaches notes, links, tags,
  suggestions, the graph, mind maps, attachments, review and Insights through real actions.
- Line styles and arrow-tip choices for built-in and custom link types, including a live preview.
- Checklists (`- [ ]`) in note bodies, toggled from the preview.
- Alarm notes: set a date and optional time and get a notification (ZettelApp must be running).
- LaTeX formulas (`$…$` and `$$…$$`) with a formula dialog and live preview.
- A title image per note (right-click an image), shown as a rounded thumbnail in the note list.
- Insert file links, and manage several saved AI API keys.
- Interface, documentation and website translations: Spanish, Portuguese (Brazil), French, German,
  Italian, Russian, Simplified Chinese, Japanese, Korean and Arabic. Change the app's language in
  *Options ▸ General*; the website suggests your browser's language once and has a language menu
  (the globe) on every page. The installer is also offered in Korean and Arabic.

### Changed

- Split view is the default; the delete button moved to the editor toolbar.
- Menu and option check marks now show a tick.
- The 3D graph labels are clearer, its group areas are bounded hulls that follow depth, and 2D
  arrows follow nodes while dragging.
- Link styles now travel through archive and JSON export, import and MCP responses.
- New vaults start with a small linked tour of ZettelApp.
- The website, documentation navigation and footer now adapt to narrow phone screens.
- Installing an update keeps the interface language picked in *Options*.
- The main window can be made much narrower (about 1,000 px in every language): the editor and
  graph toolbars wrap onto a second line instead of setting the window's minimum width.
- Deleting a note's title image from its text also clears it as the title image.

### Fixed

- Dragging and dropping images into a note now works.
- Ticking "delete my data" when uninstalling now also removes your notes, and only the files
  ZettelApp created: other files in a vault's folders (even in its `assets` folder) are kept.
- Close the database connection when opening or upgrading a vault fails.
- *Options* showed "Use Windows setting" when the language had been chosen in the installer.
- Options, the graph page, the link panel and many messages were still in English in the other
  languages, and counts used English plurals.
- An alarm time edited by hand into the database no longer breaks the alarm check.
- Background tasks (link suggestions, the graph layout, Insights) were never freed, so memory grew
  with every note opened (about 85 MB per 60 notes in a 2,000-note vault). Graph layouts kept for
  quick switching are now also limited to the latest few.
- Website: the first-visit language redirect opened the documentation index instead of the same
  page, Arabic pages scrolled sideways, and between 720 and 900 px the header wrapped so the
  language list opened off-screen.

## [1.0.0] - 2026-10-28

First release.

### Added

- **Notes**
  - Atomic Markdown notes with timestamp IDs and autosave.
  - Edit, Split and Preview modes.
  - Tags (nested `a/b`), source links (web, e-mail or Zotero) and images (paste, drop or insert).
  - `#tags` written anywhere in the text are real tags (ignored in code, link targets and
    `[[#headings]]`), shown as outlined chips that disappear when the `#tag` is deleted.
  - Ctrl+click in the editor follows `[[note links]]` (creating the note if needed), web, e-mail, Zotero
    and file links, and `#tags`, with a tooltip saying what will happen. In the preview a normal click
    follows links.
  - Links to local files (*Insert ▸ Link to a File…*, or drag a file into the text) show the file in File
    Explorer without opening or running it. Network (UNC) paths are refused.
  - A welcome note in new vaults that explains links, tags, images, mind maps and flashcards.
  - Note pictures.
  - Full-text search with `tag:` filters.
  - A Trash with restore.
- **Links**
  - `[[Wiki links]]` by title or ID, with completion.
  - **Typed links** (`supports:: [[…]]`): seven built-in types and custom ones, directed or undirected,
    with reverse names.
  - Reverse direction, and backlinks.
- **Link suggestions**: a Naive Bayes classifier over eight similarity features (LSA, TF-IDF,
  Levenshtein and Jaro-Winkler on titles, Levenshtein on text, tag and link overlap, title mentions).
  It learns from accepted and dismissed suggestions and explains each suggestion.
- **Mind maps** per note, with keyboard editing and links to notes. "From links" generation. PNG, SVG and
  FreeMind export.
- **Graph**
  - 2D and 3D views, local graphs with depth, and link-type filters.
  - Links between the same two notes are separate curves with arrowheads. Hovering or selecting a note
    dims other links and labels each neighbour with the link types as read from that note.
  - Colouring by tag or by **k-means / hierarchical clusters** (auto k by silhouette, named by keywords).
  - **Grouping** with shaded regions.
  - Colour-vision-safe palette and dash patterns.
- **Insights**: stat tiles and charts (notes per month, top tags, links by type, hubs, topics), each with a
  table view.
- **Review**
  - SM-2 spaced repetition.
  - Quizzes: flashcards, multiple choice, typed answers graded by edit distance, and "Name that note".
  - Flashcards from `Q:`/`A:` and `{{c1::cloze}}` text, or added by hand.
- **Anki**: sync through AnkiConnect, and `.apkg` export with stable IDs. `zettelapp://` links on cards
  open the note.
- **Zotero**: search the local library, insert citations, create literature notes with PDF links.
- **Ask your notes**: retrieval-augmented answers with citations from Anthropic Claude (default
  `claude-opus-5-5`), OpenAI or Z.ai, through an extensible provider registry. Keys are kept in Windows
  Credential Manager.
- **MCP server** (`zettelapp-mcp.exe`) for Claude Desktop, Claude Code and other MCP clients. It is
  read-only by default. It works only while ZettelApp is open and the MCP switch in its status bar, which
  is off at every start, is on.
- **Update check** at start-up (one optional HTTPS request) with a small notice in the lower-right corner.
- **Export**
  - Scopes: the whole collection, a note's subgraph, or a tag.
  - Formats: ZettelApp archive, Markdown (Obsidian-compatible), static website, JSON, GraphML, Graphviz
    DOT and Anki deck.
- **Import**: ZettelApp archives and JSON, Markdown files, zips and folders (including Obsidian vaults).
- **Windows**
  - Light/dark theme and accent colour that follow Windows.
  - Standard menus and shortcuts.
  - Per-user installer with a language picker.
  - Portable zip.
  - Daily backups.
  - Single instance with `zettelapp://` link handling.
  - An uninstaller option to delete settings, saved API keys, logs, cache and backups. Notes are never
    deleted.
- **Documentation** (including an MCP API reference and a *Bring your own LLM* guide) and a website.
