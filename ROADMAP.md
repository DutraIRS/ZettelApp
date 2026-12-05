# Roadmap

Planned work for ZettelApp. What has already shipped is in the [CHANGELOG](CHANGELOG.md).
Suggestions are welcome in [GitHub issues](https://github.com/DutraIRS/ZettelApp/issues).

**Companies can sponsor a specific roadmap item** through [Ko-fi](https://ko-fi.com/dutrairs) or by
getting in touch on [GitHub](https://github.com/DutraIRS/ZettelApp).

## Next

- create a note called A. create another (note B) and link to note A. change the title of note A. note B no longer is linked to note A. this cannot be, we must also update the references to the new title. i suspect the same will happen with tags slugs, though i have not tested.
- using the same link type, in the same direction (for directed links), and between the same notes should achieve nothing. but include a check box in options to allow this duplication.
+- ~~unfinished tags (typed but not enter) are carried to a new note. it should be removed.~~
- what is the default grouping method in the graph view? why does the chosen k number doesnt affect it?
+- ~~tag ontology only appear under Tools? also put it in options.~~
- ![alt text](image-2.png) i cant have no arrow tip in the direct diretion? also, let's implement all arrow tips UML diagrams use.
- we need to think of a way of integrating the tag ontology into the other features, such as the graph view.
+- ~~when typing a tag name, the suggestions that appear should not take into account accents.~~
- "O marxismo encontra Bourdieu" has the tag 'livro', but when i uncheck this tag, it continues visible. why? i think it is because it has other tags that are still to be showed. let's make this rule more clear.
 is that right? ![alt text](image-1.png)
- ![alt text](image.png) center horizontally the checkboxes and add "All" and "None" options in the top. of course, clicking none unchecks all and clicking all unchecks none. if all is checked and any option is unchecked, all unchecks. if none is checked and any check is checked, none unchecks. do this both for link types and tags
- an option to allow in the graph view for one note to be shown as belonging to more than one cluster
- Local LLM support (Ollama / OpenAI-compatible API) for Ask your notes and link suggestions, operating offline alongside LSA: Expose a configurable base_url (defaulting to http://localhost:11434/v1 for Ollama) alongside a local provider preset, passing a placeholder string when the API key field is empty. Perform a short-timeout liveness check and query /v1/models to populate installed local models dynamically, falling back to LSA if the local daemon is unreachable. Route Ask your notes and link-suggestion prompts through the unified client while bounding retrieved note chunks to fit local context window limits.
- **Mind map to notes**: turn a mind map's ideas into linked notes in one step.
- **Accessibility**: an audit with Narrator and Orca, and a high-contrast theme.
- Sync between devices: synchronize a shared vault across open devices without conflicts by exchanging a deterministic, append-only operation log (using Hybrid Logical Clocks or CRDTs) either directly peer-to-peer over the same Wi-Fi network or via a user-synced folder or self-hosted endpoint. For serverless local Wi-Fi sync, discover active vault instances automatically via mDNS/DNS-SD, authenticate peers through one-time device pairing over an encrypted local socket, and stream missing delta entries incrementally via version vectors so concurrent edits converge in real time without an online server.
+- ~~selecting a text and pressing shift+8 should add * before and after the selection, instead of replacing the whole selected text by *. the same for _. selecting text and hitting tab should indent one level the selected text.~~ (shift+tab outdents too)
+- ~~alt+arrow up/down should move up/down the current line of text~~
- uma opção para que ações via mcp que não sejam apenas leitura entrem numa lista de conferência (pensar em como fazer essa tela). esse precheck deve ser desligável nas opções think of a git like or log-like structure to detail all history of edits like
`[timestamp] create note (id)`
`[timestamp] edit note (id) {+:"Text in the body of note", -:"removed text"}`
think better about how this should work

### Android

**In progress** (`android/`): a native Kotlin/Compose app runs ZettelApp's Python core on the
device through [Chaquopy](https://chaquo.com/chaquopy/). It has the note list with search and tag
filter, editing, links, backlinks, flashcards, a graph, Insights, review and `zettelapp://` links.

- [ ] **Open notes in a reading view** first, as the desktop's Reading view.
- [ ] **The Markdown preview**, a force-directed graph and translated screens.
- [ ] **A vault in shared storage**, through the Storage Access Framework.
- [ ] **Semantic search and *Ask your notes*** on the device (they need Android builds of
  onnxruntime and tokenizers), and flashcard export to AnkiDroid.
- [ ] **A signed release** and the Google Play listing.