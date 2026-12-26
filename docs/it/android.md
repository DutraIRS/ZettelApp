# ZettelApp su Android

ZettelApp per Android (8.0 o successivo) è su [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). È lo stesso ZettelApp, con
schermate pensate per il tocco: gli stessi vault, note iniziali, collegamenti, grafo, flashcard e lingue del
desktop, e si sincronizza con il tuo computer tramite una cartella condivisa o via Wi-Fi.

## Cosa fa

Il telefono ha le funzioni del desktop, con testi e disposizione pensati per il tocco. Ciò che resta sul
desktop è elencato più sotto.

**Note**

- L'**elenco delle note** cerca per pertinenza come il desktop: testo completo, titoli e tag tolleranti agli
  errori di battitura, l'ontologia dei tag e la vicinanza di significato. Filtra per tag e ordina per ultima
  modifica, creazione, titolo, più collegamenti, vicinanza di significato o minor numero di collegamenti di
  distanza dall'ultima nota aperta. **Tieni premuta** una nota per sceglierne diverse, poi duplicale o spostale
  nel Cestino. Il Cestino ripristina le note o le elimina definitivamente, anche più di una alla volta.
- L'**editor** colora il Markdown mentre scrivi: titoli, elenchi e liste di controllo, `[[collegamenti]]`, tag,
  righe di flashcard e cloze, formule, codice, citazioni, grassetto e corsivo. Digitando `[[` propone titoli da
  collegare; digitando `\`, o con il pulsante **Tipo di collegamento**, elenca i tipi di collegamento, e un tipo che non
  esiste compare in rosso. La barra degli strumenti formatta il testo, indenta gli elenchi e inserisce immagini, disegni, link web e
  formule (con anteprima). **Trova e sostituisci** funziona nella nota aperta. Una nota ha anche un link alla
  fonte e un'immagine del titolo.
- La **vista lettura** mostra la nota come il desktop. Le formule (`$…$` e `$$…$$`) appaiono come MathML,
  impaginato dalla WebView con JavaScript sempre disattivato. `zettelapp/core/mathml.py` legge il LaTeX che il
  desktop disegna, e il font incluso Noto Sans Math (SIL OFL) permette a parentesi, radici e operatori grandi di
  allungarsi.
- **Collegamenti e suggerimenti** (il pulsante in cima a una nota): collegamenti e backlink con i loro tipi, che
  si possono cambiare o invertire; collegamenti suggeriti da accettare o scartare, che imparano da entrambe le
  risposte; e le flashcard della nota, modificabili lì.
- **Allarmi**: *Allarme* nel menu di una nota imposta una data e un'ora; a quel punto Android mostra una
  notifica, anche ad app chiusa, e toccandola si apre la nota.
- **Mappe mentali**: *Mappa mentale* nel menu di una nota modifica la sua mappa come schema o come mappa
  disegnata, come quella del desktop (pizzica per lo zoom, trascina per spostarti, tocca per scegliere un'idea).
  Le idee si possono aggiungere, rinominare, spostare, indentare, collegare a note, annullare e ripetere. *Dai
  collegamenti* costruisce una mappa dai collegamenti della nota, *Trasforma le idee in note* crea una nota
  collegata per ogni idea, e la mappa si esporta come immagine PNG o SVG o come file FreeMind (lo aprono
  FreeMind, Freeplane e XMind). Con una tastiera funzionano i tasti della mappa del desktop: Tab aggiunge un
  figlio, Invio un fratello, F2 rinomina, Canc elimina, le frecce si spostano tra le idee.
- **Cronologia**: *Cronologia* nel menu di una nota elenca le sue versioni, ciascuna confrontata parola per
  parola con la precedente, e *Ripristina questa versione* ne riporta indietro una. **Attività** (nel menu
  dell'elenco delle note) è la cronologia del vault, tua, di altri dispositivi o delle importazioni, con *Annulla
  questo gruppo* e i conflitti di sincronizzazione da risolvere.
- **Tag e concetti** mostra l'ontologia dei tag come grafo e come elenco da modificare; **Tipi di collegamento**
  imposta il colore, lo stile della linea e il suggerimento di ogni tipo.

**Vedere l'insieme**

- Il **grafo** dispone le note con un layout a forze in 2D o 3D, con gruppi e i loro confini, etichette,
  filtri, un grafo locale attorno a una nota alla profondità scelta, ricerca, diffusione da una nota e *Salva
  come immagine*. Una nota scelta nel grafo si apre, centra il grafo, oppure avvia un quiz sul suo vicinato o
  un'esportazione di sé con le note collegate.
- **Statistiche** conta note, collegamenti, tag, parole, flashcard e le schede da ripassare, traccia grafici
  delle note per mese, dei tag e dei tipi di collegamento (ogni grafico anche come tabella), elenca gli argomenti
  trovati dal clustering e le note in attesa di un collegamento, e descrive la rete: componenti, clustering, la
  distribuzione dei gradi e le note che fanno da ponte o la tengono unita.

**Ricordare**

- **Ripasso** delle flashcard da ripassare, comprese le cloze, e **quiz**: scelta multipla, risposte scritte o
  nominare le note, sull'intera raccolta, su un tag, o su una nota e le note che la circondano.
- **Invia le flashcard ad AnkiDroid** aggiunge le nuove schede ad AnkiDroid e aggiorna quelle inviate in
  precedenza.

**Chiedere**

- **Chiedi alle tue note** risponde alle domande a partire dalle note con un provider di IA a tua scelta, e
  cita le note usate. Le chiavi sono conservate cifrate con una chiave dell'Android Keystore, fuori dai backup.
  Un'opzione aggiunge un pulsante Chiedi all'elenco delle note.

**Vault, sincronizzazione e file**

- **Più vault**: *Impostazioni ▸ Vault* elenca i vault del telefono, ne apre un altro o ne crea uno nuovo. Un
  nuovo vault parte con le stesse undici **note iniziali** del desktop, scritte per il tocco.
- **Sincronizzazione con il desktop** tramite una cartella che entrambi mantengono sincronizzata (Syncthing,
  Nextcloud, Drive…): sceglila in *Impostazioni ▸ Sincronizzazione* e, sul computer, scegli la stessa cartella in
  *Strumenti ▸ Sincronizza con una cartella sincronizzata…*. I cicli partono all'avvio dell'app, quando la lasci
  e da *Sincronizza ora*; anche le immagini viaggiano. La prima volta, il telefono si unisce al vault del desktop
  e chiede che cosa fare delle note che ha già: unirle o sostituirle (una copia di backup resta sul telefono). La
  cartella sincronizzata appartiene al vault in cui è stata scelta.
- **Sincronizzazione via Wi-Fi**, senza cartella: in *Impostazioni ▸ Sincronizza via Wi-Fi*, digita il codice
  che il computer mostra in *Strumenti ▸ Sincronizza via Wi-Fi…* (o digita lì il codice del telefono). I due
  dispositivi si associano una volta e ricordano l'uno il nome dell'altro. I dispositivi associati si
  sincronizzano da soli quando sono a portata e poco dopo una modifica, e toccandone uno nell'elenco ci si
  sincronizza subito. Le immagini non viaggiano ancora via Wi-Fi; le porta la cartella sincronizzata.
- **Importa** archivi ZettelApp, JSON, file Markdown e loro zip, esportazioni di Evernote e intere **cartelle
  Markdown** come un vault di Obsidian o un'esportazione di Notion. **Esporta** come archivio ZettelApp, file
  Markdown, sito web, JSON, GraphML, DOT o mazzo Anki, l'intera raccolta, un tag, o una nota e le note
  collegate. I **backup giornalieri** conservano il numero di copie scelto, e *Esegui backup ora* ne crea uno
  subito.
- **Link diretti**: `zettelapp://note/<id>` apre la nota corrispondente, così i collegamenti sulle schede di
  Anki funzionano.

**Il resto**

- Le **impostazioni** comprendono il tema (chiaro, scuro, nero, alto contrasto, colori dello sfondo, colori
  personalizzati), la lingua, la dimensione e la spaziatura del testo, dove si aprono le note, il ritardo del
  salvataggio automatico, il rispecchiamento dei collegamenti, la regolazione dei suggerimenti, l'ordinamento
  della ricerca che impara dai segni di *Risultato pertinente*, e altro ancora.
- **Il Principe perduto dell'Archivio**, la breve avventura del desktop attraverso le funzioni, viene proposta
  una volta dopo una nuova installazione e si può rigiocare da *⋮ ▸ Informazioni su ZettelApp*. Si accorge di
  ciò che fai, quindi non c'è mai un pulsante "Fatto".
- *⋮ ▸ Informazioni su ZettelApp* rimanda anche alla documentazione, agli aggiornamenti e al tracker delle
  segnalazioni.
- **Archiviazione**: i vault si trovano nello spazio privato dell'app. (L'archiviazione con ambito monta la
  cartella condivisa `Documents`, ma non permette a SQLite di bloccarvi un database, quindi non viene usata.)
  Log, backup e impostazioni dell'app seguono la stessa struttura del desktop, nelle cartelle private dell'app.

### Cosa resta sul desktop

- Il **server MCP**, e l'approvazione delle modifiche che gli agenti di IA fanno attraverso di esso.
- Le citazioni di **Zotero**. I link `zotero://` aprono comunque l'app di Zotero tramite un intent di Android.
- Il **modello di ricerca semantica** (onnxruntime). Sul telefono, la vicinanza di significato deriva invece
  dall'analisi semantica latente (LSA) delle note.
