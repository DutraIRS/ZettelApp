# Accessibility

ZettelApp should be usable by everyone: with a screen reader, with the keyboard alone, and with low
vision. This page collects what the app does and where to set it.

## Screen readers

ZettelApp works with **Narrator** on Windows and **Orca** on Linux — both read the same Qt
accessibility interfaces, so one app serves the two.

Every page and dialog has been audited through those interfaces. Each control has a name, including
icon-only buttons (their description is in the tooltip, which the reader also reads). Panes are read
in the order they show on screen, and a choice of several is read as what it is — the page rail as
tabs, the view and 2D/3D buttons as radio buttons — not as a row of identical check boxes.

What appears without taking your focus is announced: messages in the status bar and the info bar,
the update notice and the teaching tips in the corner of the window, the mind-map idea you pick,
and a review answer when you reveal it. Errors interrupt the reader; everything else waits for it
to fall silent. Messages that go away by themselves stay at least as long as Windows keeps its own
notifications (*Settings ▸ Accessibility ▸ Visual effects ▸ Dismiss notifications after*), so
raising that gives you longer to read them.

## The keyboard

Every action has a shortcut; the full list is in [Keyboard shortcuts](keyboard-shortcuts.md), and
*Help ▸ Keyboard Shortcuts* shows the same list in the app. Every menu also has access keys: press
**Alt**, then the underlined letter.

Once you move with the keyboard (Tab, F6, an access key), a **ring** shows where the focus is: in
the theme's text colour with a line of the background inside, so it stands out in every theme,
High contrast included. It follows the focus until you click, so the mouse never brings it up.

**F6** moves between the parts of the window, as in other Windows apps: the page buttons, the note
list, the note and the links panel (on the other pages, the buttons and the page). Each time it
lands where you last were in that part; Shift+F6 goes the other way.

In the note text, Tab indents and in the mind map it adds an idea, so **Ctrl+Tab** is the way on:
it moves to the note's next tab (*Note*, *Mind map*, *Flashcards*), and Ctrl+Shift+Tab to the
previous one. In the mind map, the arrow keys move between ideas and the **menu key** opens the
selected idea's menu, where you link it to a note.

If you'd rather Tab always moved on, turn on **Tab moves to the next control** in
*Options ▸ Accessibility*: Tab and Shift+Tab then leave the note text and the mind map like
any other control. **Insert** adds an idea to the map either way.

## Low vision

**Interface size**, in *Options ▸ Accessibility*, makes text, icons and buttons larger
together, from 100 to 200 %, so nothing is cut off. It applies when ZettelApp starts
again. On *Use system setting* it follows Windows' *Settings ▸ Accessibility ▸ Text
size*.

Four more settings are in *Options ▸ General*:

- **App theme ▸ High contrast**: strong, plain colours for text, borders and the accent, in the dark
  family. The other themes (Light, Dark, Black OLED) can also take custom colours. *High contrast
  colours* in *Options ▸ Accessibility* is the same switch. With the theme on *Use system
  setting*, ZettelApp follows a Windows contrast theme in that theme's own colours, so *Desert*
  stays light and *Night sky* dark, and switches with it.
- **Editor text size**: 9–20 pt for the editor, the preview and the reading view.
- **Editor text font**: any font installed on the computer, for the same three; *Theme default* goes
  back to the theme's own. The font box in the toolbar above the title changes it too. On the phone, the font button
  in the format bar offers Serif, Monospace and Cursive.
- **Line spacing** and **Space between paragraphs**: percentages that loosen the reading view's
  text without changing the text size.

The categorical palette used for clusters and tag groups was checked against the common
colour-vision deficiencies, in both themes, and every group is named in the graph's legend, so
colour is never the only thing that tells groups apart.

With Windows' *Animation effects* off (or *Reduce animation* on other desktops), the outline
that points the way in the adventure stays still instead of pulsing. Nothing else moves unless
you ask: the 3D graph spins and the diffusion plays only from their own buttons.
