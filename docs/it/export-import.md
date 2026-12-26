# Esportazione e importazione

## Esportazione

*File ▸ Esporta…* (Ctrl+Shift+E) esporta **l'intera raccolta o una sua parte qualsiasi**:

| Ambito | Cosa viene esportato |
|---|---|
| **Intera raccolta** | Tutte le note (escluse quelle nel cestino). |
| **Nota corrente e note collegate** | La nota aperta e le note che distano da essa al massimo **Profondità** collegamenti, seguendo i collegamenti in entrambe le direzioni: un *sottografo*. |
| **Note con tag** | Le note con il tag, compresi i tag annidati (`math` include `math/algebra`). |

La finestra mostra quante note, collegamenti e flashcard contiene l'ambito. Puoi esportare anche
dall'elenco delle note (clic destro ▸ *Esporta con le note collegate…*), dal menu ⋯ di una nota, dal grafo (il pulsante di
esportazione esporta le note visibili sullo schermo) e dal menu di un nodo del grafo.

### Formati

| Formato | File | Contenuto |
|---|---|---|
| **Archivio ZettelApp** | `.zip` | Tutto, immagini comprese: note, collegamenti tipizzati, tipi di collegamento (con colori, stili di linea e punte di freccia), flashcard, mappe mentali, l'ontologia dei tag. Reimportalo in ZettelApp su qualsiasi computer. Ideale per i backup e per spostare i vault. |
| **File Markdown** | `.zip` | Un file `.md` per nota con front matter YAML (id, titolo, tag, collegamento alla fonte, date, collegamenti tipizzati, mappa mentale) e `[[wiki link]]` tra i file. I collegamenti non scritti nel testo sono elencati sotto *Links* come `type:: [[Note]]`, e le flashcard manuali sotto *Flashcards* come `Q:`/`A:`. Le immagini sono in `assets/`. Si apre in Obsidian e in altri editor Markdown. |
| **Sito web** | `.zip` | Un sito web statico autonomo: un indice con una panoramica a grafo, un indice dei tag e una pagina per nota, con i collegamenti disegnati nei colori e negli stili di linea dei loro tipi, mappe mentali e flashcard (risposte mostrate con un clic). Nessuno script; funziona offline aprendo `index.html`. Temi chiaro e scuro. |
| **JSON** | `.json` | Dati strutturati per script e altri strumenti (immagini indicate per riferimento, non incluse). |
| **GraphML** | `.graphml` | Il grafo dei collegamenti per Gephi, yEd, Cytoscape o NetworkX, con titoli, tag e date sui nodi e i tipi di collegamento sugli archi (orientati o no), con colore, stile di linea e punta di freccia di ciascun tipo. |
| **Graphviz DOT** | `.dot` | Il grafo come diagramma Graphviz, con i tipi di collegamento colorati, etichettati e con il loro stile: linee continue, tratteggiate o punteggiate (Graphviz disegna tratteggiate le linee tratto-punto e a tratto lungo) e la punta di freccia di ciascun tipo; i tipi non orientati non hanno frecce. |
| **Mazzo Anki** | `.apkg` | Le flashcard delle note esportate. Vedi [Anki](review-and-anki.md#anki). |

Le esportazioni vengono scritte in un file temporaneo e spostate al loro posto solo quando sono complete, quindi un'esportazione
interrotta non lascia mai un file scritto a metà. Vengono eseguite in background, e **Mostra nella cartella** mostra il
risultato nel gestore file.

Le mappe mentali hanno anche una propria esportazione (PNG, SVG o FreeMind `.mm`) nella scheda **Mappa mentale**, e il grafo
si può salvare come immagine PNG.

## Importazione

*File ▸ Importa…* accetta:

- **archivi ZettelApp** (`.zip`) ed esportazioni **JSON**;
- **file Markdown** (`.md`) o uno **`.zip` di file Markdown**;
- **esportazioni di Evernote** (`.enex`);
- **mazzi e collezioni di Anki** (`.apkg`, `.colpkg`) con le loro schede: vedi [Da Anki](#da-anki);
- *File ▸ Importa cartella Markdown…* per una cartella di file Markdown, come un **vault di Obsidian**.
- Le altre app che esportano in Markdown, come **Notion**, Joplin, Bear o Logseq, si importano allo stesso modo.

Cosa viene mantenuto:

- **Da archivi ZettelApp e JSON:** le note mantengono ID, collegamenti tipizzati, flashcard, mappe mentali e
  immagini. I tipi di collegamento che il vault non ha ancora vengono aggiunti con i loro colori e stili; quelli che ha già
  mantengono i propri. Se importi due volte lo stesso archivio, le note invariate vengono saltate. Se un ID è già
  usato da un'altra nota, la nota importata riceve un nuovo ID e i collegamenti vengono aggiornati.
- **Da Markdown:**
  - il titolo viene dal campo `title` del front matter, dal primo `# titolo` o dal nome del file;
  - i tag vengono dal campo `tags` del front matter e dagli `#hashtag` nel testo;
  - il collegamento alla fonte viene da `url` o `source`, e la data di creazione da `created`;
  - i `[[wiki link]]` (compresi i collegamenti per nome di file di Obsidian) e i `type:: [[collegamenti]]` diventano collegamenti;
  - le immagini indicate con `![](path)` o con `![[image.png]]` di Obsidian vengono copiate nel vault;
  - i collegamenti ad altri file Markdown (`[testo](Nota.md)`, come li scrive Notion), i nomi elencati in
    `aliases` nel front matter e le note incorporate (`![[Nota]]`) diventano collegamenti; i lunghi ID
    di Notion vengono tolti dai titoli;
  - le cartelle nascoste come `.obsidian` e `.trash` vengono saltate;
  - l'esportazione Markdown di ZettelApp si reimporta con i suoi collegamenti tipizzati, flashcard e mappe mentali.
- **Da Evernote:** ogni nota conserva titolo, testo (titoli, elenchi, liste di controllo, grassetto,
  corsivo, collegamenti e tabelle come semplici righe), tag, collegamento alla fonte e data di creazione.
  Le immagini vengono copiate nel vault; gli altri allegati no, e i loro nomi restano nel testo. Il testo
  cifrato viene omesso.

### Da Anki

Scegli un mazzo (`.apkg`) o un'intera collezione (`.colpkg`) esportati da Anki o AnkiDroid. Prima di
importare qualsiasi cosa, una finestra chiede cosa diventano e mostra una nota come arriverà (scorri le
note con **Indietro** e **Avanti**):

- **Mazzi**: togli la spunta ai mazzi da lasciare fuori. Un mazzo dentro un altro appare come *Genitore ▸ Figlio*.
- **Ogni nota**, scelta per ogni tipo di nota (*Basic*, *Basic (and reversed card)*, *Cloze*, i tuoi):
  - **Titolo**: uno qualsiasi dei suoi campi, oppure **La domanda della prima scheda**. Il predefinito è
    il campo di ordinamento di Anki (*Front* in Basic). Se il campo è vuoto, si usa il primo con del testo.
  - **Testo**: i campi che formano il testo della nota, nell'ordine che preferisci (trascinali sul
    computer, usa le frecce su Android). **Ogni campo sotto il suo nome, come intestazione** mette ognuno
    sotto un'intestazione `### Nome del campo`.
  - **Tipi di scheda**: quali schede del tipo di nota diventano flashcard, indicate da ciò che chiedono:
    *Card 1 · Front → Back*, *Card 2 · Back → Front*. Una nota *Basic (and reversed card)* dà quindi due
    flashcard, o solo quella che tieni.
- **Flashcard**: senza **Crea flashcard** arrivano solo le note. **Mantieni la pianificazione di Anki**
  conserva scadenza, intervallo, facilità e errori di ogni scheda; **Inizia come schede nuove** le rende
  tutte da ripassare per la prima volta. Le schede sospese restano fuori, a meno che tu non le includa.
- **Tag**: i tag di Anki vengono con le note (`lang::spanish` diventa `lang/spanish`), e **Aggiungi a ogni
  nota il tag del suo mazzo** aggiunge il nome del mazzo come tag.

Ogni scheda diventa la flashcard che Anki mostra: domanda e risposta prese dal suo modello, con grassetto,
corsivo, elenchi e immagini. Una nota **cloze** dà una flashcard per ogni lacuna, con la parte nascosta
come **[…]** (o **[suggerimento]**) sulla domanda e in grassetto sulla risposta; nel testo della nota le
lacune si leggono come testo normale. Le schede con risposta da digitare mostrano la risposta attesa. Le formule MathJax e LaTeX diventano formule di ZettelApp.

Le immagini vengono copiate nel vault. I suoni vengono esclusi, perché un vault conserva immagini e non
suoni, così come le schede di occlusione immagine, che solo Anki sa disegnare (le loro note arrivano
comunque); l'importazione dice quante. Importando di nuovo lo stesso pacchetto, le note già importate
vengono saltate.

Anki 2.1.50 e le versioni successive comprimono i pacchetti con Zstandard, che ZettelApp legge. Se un pacchetto non si
riesce comunque a leggere, esportalo di nuovo in Anki spuntando **Supporta versioni precedenti di Anki**.

Su Android, apri **Impostazioni ▸ Importa note** e scegli il file: le stesse scelte compaiono in una
sola schermata.

### Sicurezza

I file importati sono trattati come non attendibili:

- i percorsi negli archivi vengono controllati, così nessun file può essere scritto fuori dall'importazione (niente "zip-slip");
- gli archivi con troppi file, troppi dati o rapporti di compressione sospetti (le "bombe" di decompressione)
  vengono rifiutati;
- ogni campo viene controllato nel tipo e limitato nella dimensione;
- le immagini vengono riverificate in base al contenuto;
- le immagini remote e i collegamenti ad altre posizioni del disco non vengono importati.

Quando si apre un vault viene creato un backup giornaliero, e puoi crearne uno in qualsiasi momento con *File ▸ Esegui backup del vault
ora*. Vedi [Privacy e sicurezza](privacy-and-security.md).

## Sincronizzazione tra dispositivi

*Strumenti ▸ Sincronizza con una cartella sincronizzata…* mantiene uguale un vault su più computer attraverso una qualsiasi cartella
che tutti tengono sincronizzata: OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, un'unità di rete o
una chiavetta USB. Non c'è nessun account e nessun server: ZettelApp scrive dei file in quella cartella, e il tuo servizio
di sincronizzazione li trasporta.

1. **Parti su ogni dispositivo da una copia dello stesso vault.** Chiudi ZettelApp, copia la cartella del vault
   sull'altro computer e aprila lì con *File ▸ Apri vault…*. Tieni ogni copia fuori dalla cartella
   sincronizzata, così il servizio di sincronizzazione non copia il database stesso. Un vault ricostruito da un archivio con
   *File ▸ Importa…* è un vault diverso e non si sincronizza con l'originale.
2. **Sincronizza su ogni dispositivo**: scegli *Strumenti ▸ Sincronizza con una cartella sincronizzata…* e indica la cartella sincronizzata,
   la stessa su ogni dispositivo, ogni volta. Un giro di sincronizzazione invia ciò che è cambiato su questo dispositivo dal suo
   giro precedente, poi porta dentro ciò che hanno inviato gli altri dispositivi. La barra di stato indica quante note sono
   andate in ciascuna direzione.
   ZettelApp ricorda la cartella: *Strumenti ▸ Opzioni ▸ Sincronizzazione* la mostra, sincronizza con essa in un clic
   (*Sincronizza ora*), la cambia o la dimentica, e sotto ha l'interruttore della sincronizzazione via Wi-Fi.
3. **Fai attenzione all'ordine.** Le modifiche di un dispositivo raggiungono gli altri solo dopo che il servizio di sincronizzazione le ha copiate:
   sincronizza sul computer su cui hai lavorato, lascia che la cartella si aggiorni, poi sincronizza sul successivo.

Nella cartella sincronizzata, ZettelApp scrive in una cartella nascosta `.zettelapp-sync`, un registro per dispositivo e per
vault. Ogni dispositivo scrive solo il proprio registro, così il servizio di sincronizzazione non ha mai due dispositivi che modificano lo stesso
file. Le immagini mostrate dalle tue note vanno nella sua cartella `assets`, e ogni dispositivo copia quelle che gli
mancano; le immagini prendono il nome dal loro contenuto, quindi una copia non sostituisce mai un'immagine diversa.

### Sincronizzazione via Wi-Fi

*Strumenti ▸ Sincronizza via Wi-Fi…* trasferisce gli stessi registri senza bisogno di una cartella: i dispositivi di una stessa rete locale
se li consegnano a vicenda. Un vault con la sincronizzazione Wi-Fi attiva si annuncia sulla rete con un
hash dell'id del vault (la rete non viene a sapere nessun nome) e trova i dispositivi che annunciano lo stesso hash.

L'abbinamento avviene una sola volta per ogni coppia di dispositivi: con la finestra aperta su entrambi, uno mostra un codice
di nove cifre e l'altro lo digita. Il codice non viaggia mai: serve ai due dispositivi per
riconoscersi mentre concordano una chiave casuale, che nessuno in ascolto sulla rete può ricavare. Entrambi conservano
quella chiave, e da quel momento comunicano solo tramite una connessione cifrata che richiede quella chiave; a un dispositivo non abbinato
non viene data alcuna risposta. *Dimentica* annulla un abbinamento.

Dopo cinque tentativi sbagliati il codice cambia. Se uno dei due dispositivi ha una versione precedente di ZettelApp,
aggiornala prima di abbinarli. I dispositivi contrassegnati con *abbina di nuovo* sono stati abbinati da una versione precedente,
con una chiave che qualcuno presente sulla rete in quel momento avrebbe potuto ricavare: abbinali ancora una volta.

Quando l'altro dispositivo ha un altro vault, a uno dei due viene chiesto se unirsi a esso: il telefono oppure, tra due
computer o due telefoni, quello che ha digitato il codice. **Unisci** porta le sue note nell'altro vault, **Sostituisci**
vi rinuncia in favore di quelle dell'altro (resta una copia di backup), e in entrambi i casi da quel momento si
sincronizza con quel vault. *Non ora* lascia i due vault com'erano.

Un giro di sincronizzazione avviene all'apertura del vault, di nuovo poco dopo ogni modifica, e con *Strumenti ▸ Sincronizza ora
via Wi-Fi*: ciascun lato dice fin dove ha letto i registri dell'altro e riceve solo ciò che gli manca, poi la
stessa unione usata per la cartella sincronizzata lo applica. I dispositivi fanno da tramite: una nota può raggiungere il terzo dispositivo
passando per il secondo. La stessa regola di *Quando una nota è cambiata su due dispositivi* decide quale modifica prevale, e
viaggiano (o non viaggiano) le stesse cose. Si possono usare entrambi i metodi insieme: se la cartella del vault si trova a sua volta in una cartella
sincronizzata, la sincronizzazione della cartella e quella via Wi-Fi trasferiscono gli stessi registri.

### Quando una nota è cambiata su due dispositivi

Prevale la modifica più recente di una nota, su ogni dispositivo. Se la modifica che ha perso è stata fatta su questo computer,
non viene buttata via: resta in attesa nella pagina **Attività** (Ctrl+6), in *Conflitti*, con un confronto
dalla tua modifica alla loro. *Conserva l’altra* chiude la questione; *Conserva la mia* rimette la tua modifica, e il
giro successivo la invia agli altri dispositivi.

### Cosa viaggia

- **Sincronizzati:** titolo, testo, tag, collegamento alla fonte, immagine, mappa mentale e allarme di ogni nota; le nuove note;
  le note spostate nel cestino o ripristinate dal cestino. I collegamenti e le flashcard scritti nel testo di una nota viaggiano
  con essa.
- **Immagini:** attraverso la cartella sincronizzata, le immagini mostrate dalle note viaggiano con loro. Via Wi-Fi
  no: copiale nelle cartelle `assets` dei vault degli altri dispositivi, oppure sincronizza anche tramite una cartella.
- **Non sincronizzati:** i collegamenti aggiunti solo nel pannello dei collegamenti e le flashcard aggiunte solo nella scheda *Flashcard*;
  lo svuotamento del cestino; i tipi di collegamento, l'ontologia dei tag e la cronologia dei ripassi; le tue opzioni.
