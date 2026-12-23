# Grafo e Statistiche

## Il grafo

La pagina **Grafo** (Ctrl+2) disegna le tue note come una rete: ogni cerchio è una nota, di dimensione proporzionale al numero di collegamenti
che ha, e ogni linea è un collegamento.

![Il grafo, colorato per tag](../website/assets/screenshots/graph-light.png)

### Controlli

| Controllo | Cosa fa |
|---|---|
| **Tutte le note / Locale** | Mostra l'intera raccolta, oppure solo la nota aperta nell'editor e le note che distano da essa al massimo **Profondità** collegamenti (seguendo i collegamenti in entrambe le direzioni). Accanto alla profondità, *Attorno a «…»* indica quella nota (cliccalo per trovarla nel grafo). Per centrare il grafo su un'altra nota, fai clic destro su di essa e scegli *Mostra grafo locale*, oppure usa *Mostra nel grafo* nel menu ⋯ di una nota. |
| **2D / 3D** | Passa da una disposizione piatta, in cui puoi trascinare le note, a una vista 3D attorno a cui puoi ruotare. |
| **Colora per** | Tag, *Gruppi: k-means*, *Gruppi: gerarchici*, oppure nulla. |
| **k** | Numero di gruppi. *k automatico* lo sceglie per te (vedi sotto). |
| **Raggruppa** | Avvicina le note dello stesso gruppo e colora l'area di ciascun gruppo. In 2D, clicca un'area per selezionarla e trascinala per spostare tutte le sue note. |
| **Etichette** | Mostra i titoli delle note. Nei grafi grandi, solo le note più collegate hanno un'etichetta finché non ci passi sopra con il mouse. |
| **Tipi di collegamento** | Spunta i tipi di collegamento da mostrare. Quando un tipo è transitivo, **Mostra i collegamenti impliciti** disegna anche i [collegamenti che ne derivano](notes-and-links.md#collegamenti-impliciti), più tenui degli altri. |
| **Tag** | Due caselle per ogni tag. **Mostra**: togli la spunta per nascondere le note con quel tag. **Raggruppa**: togli la spunta perché il tag non formi un gruppo quando si colora per tag e non conti nei gruppi per significato (utile per tag come `#todo`). |
| **Cerca nel grafo** | Scrivi parte di un titolo e premi Enter per saltare alla nota. |

In basso a destra ci sono zoom, adatta alla finestra, **ricalcola il layout**, **salva come immagine** (PNG) ed **esporta queste
note** (apre la finestra di [esportazione](export-import.md) con le note visibili sullo schermo).

**In 2D**, trascina una nota per spostarla, trascina lo sfondo per spostare la vista, cliccalo per deselezionare la nota, e usa la rotellina del mouse per lo zoom. Fai doppio clic
su una nota per aprirla; fai clic destro per altre azioni (apri, grafo locale, quiz su questo vicinato, esporta con
le note collegate). L'immagine del titolo di una nota è mostrata dentro il suo cerchio.

Più collegamenti tra le stesse due note sono disegnati come **curve separate**, ciascuna con la propria punta di freccia
che segue la curva, così nessuna ne nasconde un'altra. Passare il mouse su una nota o selezionarla **attenua gli altri collegamenti**, mantiene i collegamenti della nota nei
colori del loro tipo ed etichetta ogni nota vicina con i tipi di collegamento **letti da quella nota**, per esempio
*Supporta · Esteso da*. Funziona allo stesso modo in 2D e in 3D.

**In 3D**, trascina per ruotare attorno al grafo, usa la rotellina per lo zoom e fai doppio clic su una nota per aprirla. Ctrl+trascina sposta una nota. **Ruota
automaticamente** fa girare la vista. Le note più vicine sono più grandi e luminose, quindi la profondità si legge facilmente, e ogni
gruppo appare come un morbido alone colorato.

La disposizione è basata su forze (Fruchterman–Reingold): i collegamenti avvicinano le note, tutte le note si respingono
a vicenda e una leggera gravità mantiene sullo schermo le componenti separate. Viene calcolata in background e
memorizzata nella cache per ogni vista.

### Colorare per tag

Ogni nota prende il colore del suo **tag più comune**, cioè quello usato dal maggior numero di note nella vista, così i
grandi temi del tuo vault hanno colori distinti.

### Colorare per gruppi

Il clustering raggruppa le note **per significato**, che siano collegate o no. Ogni nota diventa un vettore in uno
spazio semantico grazie all'analisi semantica latente (LSA) di titolo, testo e tag. Poi uno di due metodi
raggruppa i vettori:

- **k-means**: l'algoritmo di Lloyd con inizializzazione k-means++, il migliore tra diverse esecuzioni. È veloce e produce
  gruppi tondeggianti e di dimensioni simili.
- **Gerarchico**: clustering agglomerativo con legame medio sulla distanza del coseno, calcolato con l'algoritmo
  della catena dei vicini più prossimi (O(n²)). Funziona meglio con argomenti irregolari e annidati. Per i vault con più di
  4.000 note si ricade su k-means.

Con **k automatico**, ZettelApp prova i valori di k da 2 fino a circa √(n/2) + 2 (al massimo 12) e tiene il k con il
miglior **punteggio silhouette**. Il punteggio, mostrato sotto la legenda, misura quanto sono ben separati i gruppi:
1 è perfetto, un valore intorno a 0 indica gruppi sovrapposti. Ogni gruppo prende il nome dalle sue parole più
distintive, cioè i termini più frequenti al suo interno che nel resto del vault.

### Gruppi e colori

Con **Raggruppa** attivo, le note con lo stesso tag o dello stesso gruppo vengono attratte tra loro, e ogni gruppo ha
un'area leggermente colorata con il suo nome. La legenda elenca i gruppi con le loro dimensioni. Cliccane uno per
evidenziarne le note. Fai clic destro sull'area di un gruppo, o sul suo nome nella legenda, per aprirne il menu:
*Nascondi questo gruppo*, *Mostra solo questo gruppo*, *Quiz su questo gruppo* ed *Esporta questo gruppo…*

I colori dei gruppi e dei grafici provengono da una tavolozza **verificata per le discromatopsie**, sia in modalità chiara
sia in modalità scura. I colori sono assegnati in un ordine fisso e mai riutilizzati: i gruppi oltre l'ottavo condividono un
grigio neutro "Altri". I **tipi di collegamento** usano un secondo segnale oltre al colore: ciascuno ha la propria linea
(continua, tratteggiata, punteggiata e così via), e i tipi orientati disegnano una punta di freccia, come un triangolo o un rombo.
Scegli questi stili in *Strumenti ▸ Opzioni ▸ Tipi di collegamento* (vedi [I tuoi tipi di collegamento](notes-and-links.md#i-tuoi-tipi-di-collegamento)).
La legenda dà sempre un nome a tutto, quindi nulla dipende dal solo colore.

### Diffusione

Seleziona una nota (o aprine una nell'editor) e clicca **Diffusione** per vedere la sua influenza
diffondersi nella rete, in un breve ciclo di cinque passi. Scegli come si diffonde:

- **Per distanza in collegamenti**: un collegamento più in là a ogni passo, attenuandosi in modo
  uniforme con la distanza.
- **Per collegamenti pesati per somiglianza**: una passeggiata aleatoria con riavvio. L'influenza scorre
  lungo i collegamenti in proporzione a quanto si somigliano le note collegate (somiglianza del coseno
  dei loro embedding LSA), e una parte torna alla nota di partenza, così le note vicine e al tempo stesso simili ne
  ricevono di più (il PageRank personalizzato della nota).

Le note vanno dal rosso scuro (la maggiore influenza) al giallo passando per l'arancione (poca influenza; in
modalità scura, dall'arancione acceso al marrone); le note non ancora raggiunte diventano grigie e le
aree dei gruppi si attenuano. La legenda spiega i colori. Clicca **Ferma**, cambia il grafo o lascia
la pagina per tornare ai colori consueti.

## Statistiche

La pagina **Statistiche** (Ctrl+3) riassume il tuo vault:

- **Riquadri**: note (e quante sono nel cestino), collegamenti (e collegamenti per nota), tag, *note non collegate*
  (buone candidate da collegare), flashcard e schede da ripassare oggi.
- **Note aggiunte per mese** negli ultimi 12 mesi.
- **Tag principali**, **Collegamenti per tipo** e **Note più connesse** (clicca una barra per aprire la nota).
- **Argomenti**: i gruppi k-means delle tue note, con le loro parole chiave e dimensioni.
- **Rete**: come si distribuiscono i collegamenti e quali note tengono unita la rete. *Parti connesse* (e la quota di note nella più grande), il coefficiente di *raggruppamento* (quanto spesso le vicine di una nota sono collegate tra loro) e la transitività, un esponente α di *legge di potenza* per la distribuzione dei gradi (stimato per massima verosimiglianza quando almeno 50 note ne formano la coda; la distanza indica quanto è buona la stima, 0 è perfetto), la *distribuzione dei gradi* stessa, i *ponti* (intermediazione: la quota dei cammini più brevi tra altre note che passa per ciascuna nota) e le *note centrali* (PageRank). Clicca una barra per aprire la nota.

Ogni grafico ha un pulsante **Mostra come tabella** (l'icona a elenco) con gli stessi numeri in forma di tabella, e le barre
mostrano il loro valore al passaggio del mouse.
