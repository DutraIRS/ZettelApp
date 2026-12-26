# Note e collegamenti

## Scrivere note

Le note si scrivono in **Markdown**: `**grassetto**`, `*corsivo*`, `# titoli`, elenchi, `> citazioni`,
`` `codice` ``, blocchi di codice delimitati, tabelle e `~~barrato~~`. La barra degli strumenti sopra l'editor inserisce
i più comuni, e Ctrl+B / Ctrl+I funzionano come al solito. Gli elenchi continuano quando premi Enter.

L'editor ha tre modalità (Ctrl+E passa dall'una all'altra): **Modifica**, **Vista divisa** (testo e anteprima affiancati)
e **Vista lettura**: solo l'anteprima, in una colonna di larghezza comoda, con il titolo e il collegamento alla fonte
bloccati perché nulla cambi per sbaglio. La linguetta tra testo e anteprima nasconde il testo per leggere e
lo fa ricomparire (trascinala per ridimensionare). La modalità scelta viene mantenuta al prossimo avvio; una nota nuova si
apre sempre con il suo testo, pronta per scrivere.

*Opzioni ▸ Generale ▸ Anteprima e vista lettura* stabilisce come l'anteprima dispone il testo: se un solo a capo inizia una nuova riga (come nell'editor) o se le righe si uniscono in un solo paragrafo fino a una riga vuota (Markdown standard), l'allineamento (all'inizio o giustificato), l'interlinea e lo spazio tra i paragrafi.

Per sicurezza, l'HTML grezzo in una nota viene mostrato come testo e mai interpretato. I collegamenti nell'anteprima aprono solo pagine
web (`http`, `https`), e-mail (`mailto`), note, elementi di Zotero e file locali (mostrati nel gestore file,
vedi [Collegamenti a file locali](#collegamenti-a-file-locali)). Vedi [Privacy e sicurezza](privacy-and-security.md).

### Seguire i collegamenti

- **Nell'editor**, **Ctrl+clic** segue un `[[collegamento a una nota]]` (e crea la nota se non esiste ancora),
  un collegamento web, e-mail o Zotero, un collegamento a un file locale o un `#tag` (elencando le note con quel tag).
  Passa il mouse sul testo e un suggerimento ti dice cosa farà il clic. Un semplice clic posiziona solo il cursore, così
  puoi comunque modificare il testo del collegamento.
- **Nell'anteprima**, un normale clic segue i collegamenti.

### Collegamenti a file locali

*Inserisci ▸ Collega a un file…* (o il pulsante con la cartella nella barra degli strumenti) ti fa scegliere un file e inserisce un collegamento
come `[report.pdf](file:///C:/Users/me/Documents/report.pdf)`. Trascinare nel testo della nota un file che non è un'immagine
ha lo stesso effetto. Il file viene collegato dove si trova; nulla viene copiato nel vault.

Un clic sul collegamento nell'anteprima, o un Ctrl+clic nell'editor, apre **il gestore file con il file
selezionato**. Il file in sé non viene mai aperto né eseguito. Sono consentiti solo percorsi su un'unità locale: i percorsi
di rete (UNC) come `\\server\share\file.pdf` vengono rifiutati, perché la loro ricerca può inviare le tue credenziali
di rete a quel server.

Su KDE Plasma, quando Dolphin è il gestore file predefinito, è Dolphin a mostrare il file, anche se è
installato un altro gestore file.

Ogni nota ha:

- un **titolo** (il campo grande in alto);
- un **ID**, una data e ora come `20261027153012`, mostrato sotto il titolo (*Altro ▸ Copia ID nota*);
- facoltativamente dei **tag**, un **collegamento alla fonte**, un'**immagine**, una **mappa mentale** e delle **flashcard**.

## Collegamenti tra note

### Wiki link

Scrivi `[[` e inizia a digitare un titolo: ZettelApp lo completa a partire dalle tue note. In una nota, questi sono tutti collegamenti:

```markdown
Vedi [[Curva dell'oblio]].
Vedi [[20261027153012]].               (per ID)
Vedi [[Curva dell'oblio|la curva]].    (testo del collegamento personalizzato)
```

Ctrl+K (*Inserisci ▸ Collega a nota…*) apre un selettore che cerca nei titoli e nei testi e ti fa scegliere il
tipo di collegamento. Un collegamento a un titolo che non esiste ancora è mostrato in grigio nell'anteprima; cliccalo per creare
quella nota. Quando in seguito crei o rinomini una nota, i collegamenti che ne citano il titolo vengono aggiornati.

Se più note hanno lo stesso titolo, ciascuna è elencata con un tag che le altre non hanno, come in
*Imperativo (latino)*, o con la data in cui è stata creata. Sceglierne una scrive un collegamento con l'ID della nota,
`[[20261027153012|Imperativo (latino)]]`, che porta sempre a quella nota; il testo dopo `|` puoi cambiarlo.
Un titolo scritto a mano, `[[Imperativo]]`, porta alla più vecchia.

### Collegamenti tipizzati

I collegamenti possono dire **come** sono in relazione due note. Metti il tipo di collegamento davanti al collegamento, seguito da `::`:

```markdown
supports:: [[Curva dell'oblio]]
contradicts:: [[Rileggere gli appunti]]
part_of:: [[Metodo Zettelkasten]]
```

I tipi di collegamento predefiniti sono:

| Tipo | Nome | Nome inverso | Orientato | Linea | Punta della freccia |
|---|---|---|---|---|---|
| `related` | Correlata a | Correlata a | no | continua, grigia | nessuna |
| `supports` | Supporta | Supportata da | sì | tratteggiata, verde | triangolo pieno |
| `contradicts` | Contraddice | Contraddice | no | punteggiata, rossa | nessuna |
| `extends` | Estende | Esteso da | sì | tratto-punto, blu | triangolo pieno |
| `example` | Esempio di | Ha come esempio | sì | tratto-punto-punto, ambra | cerchio |
| `part_of` | Parte di | Contiene | sì | tratto lungo, viola | rombo |
| `cites` | Cita | Citata da | sì | continua, verde acqua | freccia aperta |

Questo è l'aspetto in un nuovo vault; puoi modificarlo (vedi sotto). Un vault creato con una versione precedente
mantiene le linee che aveva.

Un semplice `[[collegamento]]` è *Correlata a*. Al posto dell'id puoi scrivere il nome del tipo, in qualsiasi lingua
usata nel vault (`supporta::` come `supports::`).

Un tipo orientato si può scrivere anche dall'altro capo, con il suo **nome inverso**: nella nota B,
`supported_by:: [[A]]` è lo stesso collegamento di `supports:: [[B]]` scritto in A. Così, con un tipo
*Discute* / *Discusso da*, una nota può dire `discussed_by:: [[Gramsci]]`.

### Scegliere un tipo mentre scrivi

Scrivi `\` all'inizio di una riga o dopo uno spazio per vedere i tipi di collegamento; un tipo orientato compare in entrambi i
versi (*Parte di* e *Contiene*). Continua a scrivere per restringere l'elenco. La scelta scrive `part_of::[[` al posto della `\`, e si
apre l'elenco delle note per l'altra metà del collegamento. Davanti a un collegamento già scritto viene scritto solo `part_of::`, e
quel collegamento prende il tipo. Se nessun tipo corrisponde a ciò che hai scritto, l'elenco propone di crearne uno con quel nome.

Niente è scelto finché non scrivi una lettera o premi ↓, quindi `\` ed Enter resta un'interruzione di riga, e l'elenco non compare
nel codice né nelle formule. Su Android, il pulsante **Tipo di collegamento** sopra la tastiera apre lo stesso elenco.

### Tipi che non esistono

Un collegamento scritto con un nome che nessun tipo ha, come `equivalent_to::[[B]]`, collega comunque le due note, come
*Correlata a*. Il nome è segnalato nel testo, con una sottolineatura ondulata sul desktop e in rosso su Android, e
il pannello laterale dice *tipo sconosciuto*. Fai clic destro sul nome per
**creare il tipo di collegamento**, o per cambiarlo in quello a cui somiglia se è un errore di battitura (`suports`); su Android,
metti il cursore sul nome. ZettelApp non crea mai un tipo da solo.

Appena il tipo esiste, ogni collegamento già scritto con il suo nome, in qualsiasi nota, diventa di quel tipo.

### Collegamenti orientati e non orientati

Un tipo **orientato** si legge in modo diverso da ciascun lato. Se la nota A *supporta* la nota B, i collegamenti in entrata
di B mostrano A come *Supportata da*. I collegamenti orientati hanno le punte di freccia nel grafo e restano orientati nelle esportazioni.
I tipi **non orientati** come *Correlata a* e *Contraddice* si leggono allo stesso modo in entrambe le direzioni; quando le due note
si scrivono a vicenda un collegamento non orientato, questo viene mostrato una sola volta.

Per tenere allineato il testo delle due note, imposta *Strumenti ▸ Opzioni ▸ Tipi di collegamento ▸ Quando una nota ne collega un’altra nel testo*
in modo che il collegamento venga scritto alla fine o all'inizio della nota collegata: scrivere `discusses:: [[B]]` in A aggiunge allora
`discussed_by:: [[A]]` a B (e `related:: [[A]]` per un collegamento semplice), e cancellare il collegamento dal
testo di A toglie di nuovo quella riga da B. Per impostazione predefinita è disattivato.

Per invertire un collegamento orientato creato nel verso sbagliato, fai clic destro su di esso nel pannello laterale e scegli
**Inverti direzione**. I collegamenti scritti nel testo si invertono modificando il testo.

### Collegamenti impliciti

Un tipo di collegamento può essere **transitivo**: allora un collegamento da A a B e uno da B a C significano anche uno da A a C.
Spunta **Transitivo** per il tipo in *Strumenti ▸ Opzioni ▸ Tipi di collegamento*. È disattivato per tutti i tipi finché non lo fai.

- Un tipo **non orientato** si segue in entrambi i versi. Con un tipo *Equivale a*, se A equivale a B e B a C, tutte e tre
  sono equivalenti, qualunque sia la nota in cui è scritto ciascun collegamento.
- Un tipo **orientato** si segue solo nella sua direzione. Se una ruota è *parte di* un'auto e l'auto è *parte di* una flotta,
  la ruota è parte della flotta; la flotta non è parte della ruota, e due parti della stessa auto non sono collegate tra loro.

Il pannello laterale elenca questi collegamenti in **Collegamenti impliciti**, con le note attraverso cui passano. Vengono
dedotti dai tuoi collegamenti, mai scritti nelle tue note, e non contano come collegamenti; per rimuoverne uno, rimuovi un
collegamento da cui deriva. Il grafo li disegna, più tenui degli altri, quando spunti **Mostra i collegamenti impliciti** nel
suo menu **Tipi di collegamento**.

Lascia la casella vuota dove la regola non vale: una nota che contraddice ciò che contraddice la tua può benissimo essere
d'accordo con te.

### Collegamenti nel pannello laterale

Il pannello laterale elenca i **Collegamenti** (in uscita) e i **Collegamenti in entrata** della nota, ciascuno con il suo tipo.

- **Aggiungi collegamento…** crea un collegamento senza scriverlo nel testo.
- Fai clic destro su un collegamento per aprire l'altra nota, cambiare il tipo di collegamento, invertirne la direzione o rimuoverlo.
  I collegamenti scritti nel testo si rimuovono modificando il testo.
- Dall'elenco delle note, fai clic destro su un'altra nota e scegli **Collega dalla nota aperta come**.

### I tuoi tipi di collegamento

Aggiungi, rinomina, cambia lo stile o rimuovi i tipi di collegamento in *Strumenti ▸ Opzioni ▸ Tipi di collegamento*. Scegli un tipo nell'elenco e
modificalo accanto all'elenco:

- **Nome** e **Nome inverso**: come si legge il collegamento dall'origine e dalla destinazione. Il nome
  inverso (e la punta della freccia) compaiono solo per i tipi orientati; finché non ne indichi uno, segue il nome ("Nameon" si legge
  "Nameon (inverso)"). Nel testo, `reverse_nameon::` funziona sempre per la direzione inversa, qualunque sia il
  nome inverso.
- **Orientato**: se il tipo si legge in modo diverso da ciascun lato e ha una punta di freccia.
- **Transitivo**: se da A a B e da B a C significa anche da A a C (vedi [Collegamenti impliciti](#collegamenti-impliciti)).
- **Colore**: clicca il pulsante del colore per sceglierne uno qualsiasi.
- **Linea**: continua, tratteggiata, punteggiata, tratto-punto, tratto-punto-punto o tratto lungo.
- **Punta della freccia**: la punta disegnata dove arriva un collegamento orientato: un triangolo pieno, una freccia aperta, un
  rombo, un cerchio o una barra.

L'anteprima mostra due note unite dal collegamento, con il suo nome e come si legge dall'altro lato.
Lo stile viene usato ovunque compaiano i collegamenti: il grafo, la sua legenda, il pannello laterale, il selettore dei collegamenti e
le esportazioni in sito web, GraphML e Graphviz. Dai a ogni tipo una linea propria oltre a un colore proprio, così
i tipi restano facili da distinguere anche per chi non distingue bene i colori e sulla carta. Un nuovo tipo parte con un
colore e una linea che pochi altri tipi usano.

Nel testo, usa l'id del tipo, mostrato sotto l'anteprima (per esempio un tipo chiamato "Ispirato da" diventa
`ispirato_da::`). L'id viene fissato quando il tipo è creato, quindi rinominare un tipo non rompe i collegamenti
scritti nelle tue note. Rimuovere uno dei tuoi tipi trasforma i suoi collegamenti in collegamenti *Correlata a*, così
nulla va perso. I tipi predefiniti si possono rinominare e cambiare di stile, ma non rimuovere.

## Tag

Aggiungi i tag nel campo dei tag sotto il titolo (premi Enter dopo ciascuno), oppure scrivili **nel testo** con il
cancelletto, come `#benvenuto` o `#math/algebra`. I tag sono in minuscolo e si possono annidare con una barra, come
`math/algebra`. Filtrare per `math` trova anche le note con il tag `math/algebra`.
Usa il filtro dei tag sopra l'elenco delle note, oppure scrivi `tag:nome` nella casella di ricerca. Il numero accanto a ogni tag
indica quante note mostra quel filtro.

I tag scritti nel testo sono tag veri e propri, mostrati come **chip con il bordo** accanto alla casella *Aggiungi tag*. Spariscono
quando elimini il `#tag` dal testo. Un `#tag` viene ignorato nel codice, nelle destinazioni dei collegamenti
e in `[[#titoli]]`. I tag scritti nella casella *Aggiungi tag* sono distinti: restano finché non li rimuovi con
la loro ✕. Fai Ctrl+clic su un `#tag` nell'editor per elencare le note che lo hanno.

### Ontologia dei tag

Puoi anche indicare come sono legati tra loro i tag, senza rinominarli. Apri *Strumenti ▸ Ontologia dei tag…*, o
il piccolo pulsante accanto al filtro dei tag, e aggiungi le relazioni:

| Relazione | Esempio | Un filtro sul primo tag trova anche… |
|---|---|---|
| **Padre → figlio** | `statistica` è il tag padre di `bayes` | le note con `bayes` e, a loro volta, quelle dei suoi figli. Un tag può avere più padri. |
| **Sinonimo / alias** | `ml` è sinonimo di `apprendimento-automatico` | le note con l'uno o l'altro tag, qualunque sia quello del filtro. |
| **Concetto correlato** | `memoria` è correlato a `sonno` | nient'altro, finché non spunti *Trova anche le note con tag correlati* nel menu del piccolo pulsante. |

Un tag in una relazione non deve per forza comparire su una nota, quindi `statistica` può esistere solo per
raccogliere altri tag. Le relazioni cambiano solo ciò che trovano filtri e ricerche: le tue note e i loro tag
restano come sono. Gli archivi di ZettelApp contengono l'ontologia, e i client MCP possono leggerla.

La finestra si apre sulla scheda **Grafo**, che disegna l'intera ontologia: le frecce vanno dai padri ai
figli, le linee tratteggiate uniscono i sinonimi e quelle punteggiate i tag correlati. Fai doppio clic su un tag per vederne
le note. La scheda **Elenco** elenca le relazioni, per rimuoverne una; fai doppio clic su una relazione per vedere
le note del suo primo tag.

## Collegamento alla fonte

Il campo con l'icona del globo contiene la **fonte** della nota: una pagina web (`https://…`), un indirizzo e-mail
o un elemento di Zotero (`zotero://select/library/items/…`). Il pulsante accanto apre il collegamento. Gli altri tipi di
collegamento vengono rifiutati. Vedi [Zotero](zotero.md) per creare note direttamente dalla tua libreria di Zotero.

## Immagini

Inserisci le immagini con *Inserisci ▸ Immagine…* (Ctrl+Shift+I), **incollandole** dagli appunti o
**trascinando** dei file immagine sull'editor. Formati supportati: PNG, JPEG, GIF, WebP e BMP, fino a 25 MB.
Gli SVG sono rifiutati di proposito, perché i file SVG possono contenere script.

Le immagini vengono verificate in base al contenuto (non al nome del file), salvate una sola volta nella cartella `assets` del vault
con un nome ricavato dal loro contenuto e indicate così:

```markdown
![Diagramma](asset:3f2a9c0b1d4e5f6a7b8c.png)
```

La prima immagine che aggiungi a una nota diventa la sua **immagine del titolo**. È mostrata come una piccola miniatura arrotondata
nell'elenco delle note e dentro il cerchio della nota nel grafo. Fai clic destro su un'immagine qualsiasi nell'editor o nell'anteprima
e scegli *Usa come immagine del titolo* per sceglierne un'altra, oppure *Rimuovi immagine del titolo* per non averne nessuna.
Se elimini l'immagine del titolo dal testo della nota, questa smette anche di essere l'immagine del titolo.

### Disegni

*Inserisci ▸ Disegno…*, o il pulsante della barra degli strumenti con una penna e uno scarabocchio, apre un
blocco da disegno. Disegna con il mouse, con un dito o con una tavoletta grafica: scegli la penna,
l'evidenziatore o la gomma, uno dei sei colori (o qualsiasi altro con il pulsante della tavolozza) e un
tratto sottile, medio o spesso. La penna della tavoletta traccia tanto più spesso quanto più premi, e la sua
estremità gomma cancella. Annulla (Ctrl+Z), Ripeti (Ctrl+Y) e il cestino, che svuota la pagina, sono a
destra.

*Inserisci* mette il disegno nella nota come immagine PNG, ritagliata su ciò che hai disegnato e su carta
bianca, perché si legga allo stesso modo nei temi chiaro e scuro. Da quel momento è un'immagine come le
altre: salvata in `assets`, e immagine del titolo della nota se non ne aveva una. Per cambiare un disegno,
ridisegnalo. La penna, il colore e lo spessore scelti restano per il prossimo. Sul telefono, lo stesso
pulsante nella barra di formattazione apre lo stesso blocco, con i sei colori.

## Liste di controllo

Inizia una riga con `- [ ]` (oppure premi il pulsante della lista di controllo nella barra degli strumenti) per creare un'attività. `- [x]` è
un'attività completata. Nell'anteprima, clicca la casella per spuntarla; premere Enter alla fine di un'attività ne inizia
una nuova, e Enter su un'attività vuota chiude l'elenco.

## Allarmi

Premi il pulsante dell'allarme (oppure *Inserisci ▸ Allarme…*) per impostare una data e, facoltativamente, un'ora per una nota. Al momento
previsto, ZettelApp mostra una notifica; cliccala per aprire la nota. ZettelApp deve essere in esecuzione per avvisarti,
e gli allarmi scaduti mentre era chiuso scattano poco dopo l'apertura del vault. Le note con un allarme mostrano una
campanella nell'elenco delle note. Usa *Rimuovi allarme* nella stessa finestra per toglierlo.

## Formule

Scrivi LaTeX tra segni di dollaro: `$E = mc^2$` è in linea e `$$\int_0^1 x^2\,dx$$` è una formula su una riga propria.
Il pulsante della formula (*Inserisci ▸ Formula…*) apre una finestra con anteprima in tempo reale. Le formule vengono disegnate
nell'anteprima; le esportazioni mantengono il sorgente LaTeX.

## Mappe mentali

Ogni nota può contenere una mappa mentale (la scheda **Mappa mentale**, oppure *Inserisci ▸ Mappa mentale*). I rami vengono colorati
automaticamente.

| Tasto | Azione |
|---|---|
| Tab | Aggiungi un'idea figlia |
| Enter | Aggiungi un'idea sorella |
| F2 o doppio clic | Rinomina |
| Del | Elimina l'idea selezionata |
| Tasti freccia | Sposta la selezione |
| Rotellina del mouse / trascinamento | Zoom / spostamento |

Fai clic destro su un'idea per **collegarla a una nota**; un'idea collegata mostra un'icona di collegamento e apre quella nota.
Finché quella nota è nel cestino, l'idea non mostra alcun collegamento, e **In note** gliene crea una nuova.
**In note** crea una nota per ogni idea che non ne ha una, collegata alla nota dell'idea padre. Per annullare una di
queste operazioni, scegli una delle sue righe in *Attività ▸ Cronologia* e poi **Annulla questo gruppo…**: le note vanno
nel cestino e la mappa torna com'era.
**Dai collegamenti** crea una mappa mentale dai collegamenti della nota, raggruppati per tipo di collegamento, con i collegamenti
delle note collegate un livello più in basso. **Esporta** salva la mappa come immagine PNG o SVG, oppure come file FreeMind
(`.mm`), che FreeMind, Freeplane e XMind sanno aprire.

## Flashcard

Le flashcard trasformano le note in materiale di ripasso (vedi [Ripasso, quiz e Anki](review-and-anki.md)). Ci sono
due modi per crearle:

**Nel testo della nota.** Diventano schede automaticamente e si aggiornano mentre modifichi:

```markdown
Q: Chi descrisse la curva dell'oblio?
A: Hermann Ebbinghaus

La {{c1::pratica di recupero}} è chiamata anche richiamo attivo.
```

Una domanda può occupare più righe, fino alla riga `A:`. Qualsiasi paragrafo con `{{c1::…}}` diventa una
scheda **cloze**, che nasconde a turno ogni parte cancellata. `{{c1::testo::suggerimento}}` mostra un suggerimento al posto di `[…]`. Durante il ripasso lo spazio vuoto è in grassetto
e, quando la risposta viene mostrata, si riempie lì dov'è: funziona anche per le cloze dentro una tabella.

**Nella scheda Flashcard.** Usa *Inserisci ▸ Flashcard…* (Ctrl+Shift+F) per le schede che non devono comparire nella
nota. Le schede ricavate dal testo sono contrassegnate come *dal testo della nota* e si modificano nel testo.

## Ricerca

La casella di ricerca (Ctrl+F) cerca in titoli, testi e tag, ignora gli accenti e trova anche gli inizi di parola,
quindi `dimentic` trova *dimenticanza*. Aggiungi `tag:nome` per tenere solo le note con un certo tag, per esempio
`memoria tag:psicologia`. Le corrispondenze migliori vengono prima, e per ognuna è mostrata la parte della nota intorno alla
parola cercata; senza una ricerca, le note seguono l'ordine scelto con il pulsante di ordinamento accanto al filtro dei tag (*Ultima modifica*, *Creata*, *Titolo*, *Più
collegate*, *Più vicine per significato alla nota aperta* o *Più vicine per collegamenti alla nota aperta*). Gli ultimi due mettono
la nota aperta per prima e la seguono mentre passi da una nota all'altra; *Più vicine per significato*, l'ordine predefinito, confronta
le parole delle note (LSA) e si aggiorna un attimo dopo una modifica.

Più tipi di corrispondenza lavorano insieme, e *Strumenti ▸ Opzioni ▸ Ricerca* stabilisce quanto conta ciascuno:

- **Full-text**: le tue parole in qualsiasi punto della nota.
- **Approssimativa**: piccoli errori di battitura in titoli e tag, così `quantom` trova *Quantum*.
- **Tag e ontologia**: una parola che dà il nome a un tag trova le note di quel tag, e quelle dei suoi figli e
  sinonimi.
- **Semantica** (facoltativa): le note dal significato simile, come spiegato qui sotto.

### Ricerca semantica

La ricerca semantica trova le note in base al significato, anche quando non hanno parole in comune con la tua ricerca:
*come si nutrono le piante* può trovare una nota sulla fotosintesi, e funziona anche tra lingue diverse. Resta disattivata
finché non la configuri, spuntando *Configura la ricerca semantica* nel programma di installazione (ZettelApp
scarica allora il modello al primo avvio) oppure da qui:

1. In *Strumenti ▸ Opzioni ▸ Ricerca*, clicca **Scarica il modello** (135 MB, una sola volta, da Hugging Face).
2. Spunta **Usa la ricerca semantica** e clicca **OK**.

ZettelApp indicizza quindi le tue note in background, e tiene aggiornato l'indice mentre le modifichi. I risultati per le
parole digitate appaiono subito; le note trovate in base al significato si aggiungono un attimo dopo, con l'indicazione *≈ significato simile*. Il modello
gira sul tuo computer e le tue note non lo lasciano mai. Durante l'uso occupa circa 500 MB di memoria, che vengono liberati due
minuti dopo l'ultima ricerca. **Rimuovi modello e indice**, nella stessa pagina, cancella tutto.

### Risultati migliori con il tuo feedback

Spunta **Migliora l'ordinamento in base al mio feedback esplicito** in *Strumenti ▸ Opzioni ▸ Ricerca*, poi fai clic destro
su un risultato di ricerca e scegli **Risultato pertinente** o **Risultato non pertinente**. Da quel momento i tipi di
corrispondenza alla base dei risultati che segni contano di più o di meno. Vengono usati solo quei clic. ZettelApp
conserva un totale progressivo per tipo di corrispondenza, su questo computer, e nulla su quali note hai segnato o
su cosa hai cercato. **Reimposta preferenze apprese** dimentica tutto.

## Selezionare più note

Nell'elenco delle note, Ctrl+clic, Shift+clic o Shift+frecce selezionano più note. Fai clic destro sulla selezione
per duplicarle o spostarle nel cestino (nel cestino, per ripristinarle o eliminarle), oppure premi Delete per spostarle
nel cestino.

*Modifica ▸ Duplica nota* (Ctrl+D) copia una nota: testo, tag, collegamento alla fonte, immagine, mappa mentale, i
collegamenti che crea e le flashcard scritte a mano. I collegamenti verso di essa, il suo allarme e la sua cronologia dei
ripassi non vengono copiati.

## Cestino

*Sposta nel cestino* (Ctrl+Delete) nasconde una nota senza eliminarla. Compare subito un pulsante per annullare, e il pulsante
**Cestino** sotto l'elenco delle note mostra le note cestinate: clic destro per **Ripristina** o **Elimina
definitivamente**. **Svuota cestino** elimina tutto il contenuto dopo aver chiesto conferma. I collegamenti alle note nel cestino vengono nascosti
e tornano quando la nota viene ripristinata.

## La cronologia di una nota

ZettelApp conserva nel vault le versioni precedenti delle tue note. *Modifica ▸ Cronologia della nota…* apre la
cronologia della nota aperta: ogni versione, dalla più recente, con quando è stata creata e da chi (tu, un
assistente IA tramite MCP, un altro dispositivo tramite la sincronizzazione, o un'importazione).

Seleziona una versione per confrontarla con quella precedente: le modifiche al titolo e ai tag sono riassunte
in alto, e il testo mostra ciò che è stato tolto come `[-removed-]` e ciò che è stato aggiunto come `{+added+}`, anche a
colori. **Ripristina questa versione** rimette il testo, il titolo, il collegamento alla fonte, l'immagine, la mappa mentale e i tag
di quella versione. Il ripristino è a sua volta una modifica, quindi il testo che sostituisce resta nella cronologia.

Scrivendo non si crea una versione a ogni tasto: una sessione di modifica diventa una sola versione. Ogni versione viene
conservata per 30 giorni; dopo, solo la prima di ogni giorno, e dopo un anno la prima di ogni settimana. Eliminare
definitivamente una nota, dal cestino, ne elimina anche la cronologia, e *Opzioni ▸ Backup ▸ Cancella cronologia…* dimentica
la cronologia di tutte le note.

Per la cronologia dell'intero vault, e per annullare in un colpo solo tutto ciò che ha fatto un'importazione o un assistente, vedi la
pagina **Attività** (Ctrl+6) in [Per iniziare](getting-started.md).
