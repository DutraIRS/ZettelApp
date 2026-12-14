# Accessibilità

ZettelApp dovrebbe poter essere usato da tutti: con un lettore di schermo, con la sola tastiera e con
un'ipovisione. Questa pagina raccoglie ciò che fa l'app e dove si imposta.

## Lettori di schermo

ZettelApp funziona con l'**Assistente vocale** su Windows e con **Orca** su Linux: entrambi leggono le stesse
interfacce di accessibilità di Qt, quindi un'unica app serve tutti e due.

Ogni pagina e ogni finestra di dialogo è stata verificata attraverso queste interfacce. Ogni controllo ha un nome, compresi
i pulsanti con la sola icona (la loro descrizione è nel suggerimento, che il lettore legge anch'esso). I riquadri vengono letti
nell'ordine in cui appaiono sullo schermo, e una scelta tra più opzioni viene letta per quello che è (la barra delle pagine come
schede, i pulsanti della vista e quelli 2D/3D come pulsanti di opzione) e non come una fila di caselle di controllo tutte uguali.

Ciò che compare senza prendere il focus viene annunciato: i messaggi nella barra di stato e nella barra informativa,
l'avviso di aggiornamento e i suggerimenti didattici nell'angolo della finestra, l'idea della mappa mentale che scegli
e la risposta di un ripasso quando la mostri. Gli errori interrompono il lettore; tutto il resto aspetta che
abbia finito di parlare. I messaggi che spariscono da soli restano visibili almeno quanto Windows mantiene le proprie
notifiche (*Impostazioni ▸ Accessibilità ▸ Effetti visivi*, durata delle notifiche), quindi
aumentare quel valore ti dà più tempo per leggerli.

## La tastiera

Ogni azione ha una scorciatoia; l'elenco completo è in [Scorciatoie da tastiera](keyboard-shortcuts.md), e
*Aiuto ▸ Scorciatoie da tastiera* mostra lo stesso elenco nell'app. Ogni menu ha anche dei tasti di accesso: premi
**Alt**, poi la lettera sottolineata.

Non appena ti sposti con la tastiera (Tab, F6, un tasto di accesso), un **anello** mostra dove si trova il focus: nel
colore del testo del tema, con una linea del colore dello sfondo all'interno, così risalta in ogni tema,
compreso Contrasto elevato. Segue il focus finché non fai clic, quindi il mouse non lo fa mai comparire.

**F6** si sposta tra le parti della finestra, come nelle altre app di Windows: i pulsanti delle pagine, l'elenco
delle note, la nota e il pannello dei collegamenti (nelle altre pagine, i pulsanti e la pagina). Ogni volta
ti riporta nel punto in cui eri in quella parte; Shift+F6 va nell'altro senso.

Nel testo della nota Tab aumenta il rientro e nella mappa mentale aggiunge un'idea, quindi per andare avanti si usa **Ctrl+Tab**:
passa alla scheda successiva della nota (*Nota*, *Mappa mentale*, *Flashcard*), e Ctrl+Shift+Tab a quella
precedente. Nella mappa mentale, i tasti freccia si spostano tra le idee e il **tasto Menu** apre il menu
dell'idea selezionata, da cui puoi collegarla a una nota.

Se preferisci che Tab passi sempre al controllo successivo, attiva **Tab passa al controllo successivo** in
*Opzioni ▸ Accessibilità*: Tab e Shift+Tab escono allora dal testo della nota e dalla mappa mentale come
da qualsiasi altro controllo. **Insert** aggiunge un'idea alla mappa in entrambi i casi.

## Ipovisione

**Dimensione dell'interfaccia**, in *Opzioni ▸ Accessibilità*, ingrandisce insieme testo, icone e pulsanti,
dal 100 al 200 %, così nulla viene tagliato. Si applica al prossimo avvio di
ZettelApp. Con *Usa l'impostazione di sistema* segue *Impostazioni ▸ Accessibilità ▸ Dimensioni
testo* di Windows.

Altre quattro impostazioni si trovano in *Opzioni ▸ Generale*:

- **Tema dell'app ▸ Contrasto elevato**: colori forti e semplici per testo, bordi e accento, della famiglia
  dei temi scuri. Anche gli altri temi (Chiaro, Scuro, Nero (OLED)) accettano colori personalizzati. *Colori a contrasto
  elevato* in *Opzioni ▸ Accessibilità* è lo stesso interruttore. Con il tema su *Usa l'impostazione di
  sistema*, ZettelApp segue un tema a contrasto di Windows con i colori di quel tema, così *Deserto*
  resta chiaro e *Cielo notturno* scuro, e cambia insieme a esso.
- **Dimensione del testo dell'editor**: da 9 a 20 pt per l'editor, l'anteprima e la vista lettura.
- **Carattere del testo dell'editor**: qualsiasi carattere installato nel computer, per gli stessi tre;
  *Predefinito del tema* torna a quello del tema. Anche la casella dei caratteri nella barra degli strumenti sopra il titolo lo cambia. Sul telefono, il
  pulsante del carattere nella barra di formattazione offre Con grazie, A spaziatura fissa e Corsivo.
- **Interlinea** e **Spazio tra i paragrafi**: percentuali che rendono più arioso il testo della vista lettura
  senza cambiare la dimensione del testo.

La tavolozza di colori usata per i gruppi per significato e per i gruppi di tag è stata verificata rispetto alle
discromatopsie più comuni, in entrambi i temi, e ogni gruppo ha un nome nella legenda del grafo, così
il colore non è mai l'unico elemento che distingue i gruppi.

Con gli *Effetti animazione* di Windows disattivati (o con *Riduci animazioni* su altri desktop), il contorno
che indica la strada nell'avventura resta fermo invece di pulsare. Nient'altro si muove se non sei
tu a chiederlo: il grafo 3D ruota e la diffusione si anima solo con i rispettivi pulsanti.
