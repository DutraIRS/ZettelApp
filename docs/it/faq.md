# FAQ

### ZettelApp è gratuito?

Sì. È gratuito e open source, rilasciato nel pubblico dominio con
[The Unlicense](https://github.com/DutraIRS/ZettelApp/blob/main/LICENSE). La funzione di IA facoltativa usa
la tua chiave API, quindi è il provider a fatturarti direttamente.

### Come posso sostenere ZettelApp?

Grazie per averlo chiesto! Puoi sostenere ZettelApp su [Ko-fi](https://ko-fi.com/dutrairs). Gli sponsor vengono
ringraziati nelle note di rilascio.
Anche segnalare bug, migliorare la documentazione e far conoscere ZettelApp sono un aiuto.

### Serve Internet?

No. Tutto funziona offline. Internet viene usato solo per un piccolo controllo degli aggiornamenti all'avvio (che puoi
disattivare), quando fai una domanda nella pagina **Chiedi** e quando apri un collegamento. Vedi
[Privacy e sicurezza](privacy-and-security.md).

### ZettelApp cerca gli aggiornamenti?

Sì, una volta all'avvio: una richiesta per un piccolo file sul sito web del progetto, senza nulla su di te o sulle
tue note. Se esiste una versione più recente, compare un avviso nell'angolo in basso a destra. Su Windows
compare quando il Microsoft Store offre la nuova versione, il che può richiedere da qualche ora a tre giorni
lavorativi dopo il rilascio. Puoi disattivare il controllo con
*Strumenti ▸ Opzioni ▸ Generale ▸ Cerca aggiornamenti all'avvio di ZettelApp*, oppure con **Non cercare aggiornamenti**
nell'avviso. Vedi [Per iniziare](getting-started.md#aggiornamenti).

### Cos'è l'interruttore MCP nella barra di stato?

Permette ad assistenti IA come Claude Desktop o Claude Code di usare le tue note tramite
[MCP](mcp-server.md). È **disattivato a ogni avvio di ZettelApp**. Finché è disattivato, o ZettelApp è chiuso,
gli assistenti non possono raggiungere le tue note. Dopo averlo attivato, ricollega ZettelApp nel tuo client MCP (oppure
riavvia il client).

### Posso usare un modello sul mio computer?

Sì. Installa [Ollama](https://ollama.com) e un modello, poi in *Strumenti ▸ Opzioni ▸ Assistente IA* scegli
**Ollama (local)**: non serve alcuna chiave API, e l'elenco dei modelli mostra quelli che hai installato. Per
un altro server locale, come LM Studio, scegli **OpenAI** e imposta **Endpoint** sul suo indirizzo, per esempio
`http://localhost:1234/v1`. Vedi [Usa il tuo LLM](ai-assistant.md#usa-il-tuo-llm).

### Dove sono le mie note?

Nella cartella del tuo vault, per impostazione predefinita **Documenti\ZettelApp**: un database `zettel.db` e una cartella `assets`.
*File ▸ Mostra vault nel gestore file* la apre.

### Posso usarlo con OneDrive, Dropbox o Google Drive?

Sì. Per usare le stesse note su più computer, dai a ognuno la propria copia del vault e sincronizzale
attraverso la cartella sincronizzata con *Strumenti ▸ Sincronizza con una cartella sincronizzata…*: vedi
[Sincronizzazione tra dispositivi](export-import.md#sincronizzazione-tra-dispositivi). Puoi anche tenere il vault stesso in una cartella sincronizzata
(*File ▸ Nuovo vault…*), a patto di chiudere ZettelApp su un computer prima di aprire il vault su
un altro: due computer che scrivono contemporaneamente nello stesso database possono entrare in conflitto.

### Come mi sposto su un altro computer?

Copia la cartella del vault, oppure usa *File ▸ Esporta…* ▸ **Archivio ZettelApp** e importalo sull'altro
computer. Per continuare a lavorare su entrambi, copia la cartella e [sincronizzali](export-import.md#sincronizzazione-tra-dispositivi): un archivio
importato diventa un vault separato.

### Posso usare il mio vault di Obsidian?

Sì. *File ▸ Importa cartella Markdown…* importa i file Markdown con il loro front matter, `#tag`,
`[[collegamenti]]` e immagini. I tuoi file di Obsidian non vengono modificati. Per il percorso inverso, esporta in **File
Markdown** e apri la cartella in Obsidian.

### Perché ID "Zettel" come 20261027153012?

Ogni nota riceve un ID permanente dal momento in cui è stata creata (anno, mese, giorno, ora, minuto, secondo).
I titoli possono cambiare, gli ID no, quindi i collegamenti per ID non si rompono mai. Raramente hai bisogno di vederli.

### Qual è la differenza tra un collegamento nel testo e uno nel pannello laterale?

Sono entrambi collegamenti veri. I `[[collegamenti]]` nel testo fanno parte di ciò che scrivi e si rimuovono cancellandoli
dal testo. I collegamenti aggiunti con **Aggiungi collegamento…** o accettando un suggerimento non sono nel testo: puoi
cambiarne il tipo, invertirne la direzione o rimuoverli nel pannello laterale.

### Perché un suggerimento dice solo "18% · possibile"?

Il numero è la stima onesta, da parte del modello, della probabilità che tu colleghi le due note. In un vault giovane o con pochi collegamenti,
la maggior parte delle coppie di note non è correlata, quindi anche i buoni suggerimenti partono da valori modesti. Conta soprattutto l'ordine
dei suggerimenti, e le stime migliorano man mano che colleghi e scarti. Vedi
[Suggerimenti di collegamento](link-suggestions.md).

### Funziona su macOS o Linux?

Su Linux sì: i desktop a 64 bit (X11 o Wayland) hanno un `.deb` per Debian, Ubuntu e Mint e un `.tar.gz`
portatile per qualsiasi altra distribuzione; vedi [Per iniziare](getting-started.md). macOS non è supportato.

### Esiste un'app per il telefono?

Sì, per Android 8.0 o successivo, su [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). Si sincronizza con il desktop tramite una cartella
condivisa o via Wi-Fi; vedi [ZettelApp su Android](android.md). Non esiste un'app per iPhone.

### L'app è disponibile in altre lingue?

Sì. Il programma di installazione e l'app sono tradotti in spagnolo, portoghese (Brasile), francese, tedesco, italiano,
russo, cinese semplificato, giapponese, coreano e arabo. Per impostazione predefinita l'app segue la lingua del sistema;
puoi cambiarla in *Opzioni*. Il testo non tradotto viene mostrato in inglese.

### Come disinstallo, e cosa succede ai miei dati?

Su Windows, usa *Impostazioni ▸ App ▸ App installate ▸ ZettelApp ▸ Disinstalla*. Il programma di disinstallazione offre l'opzione **Elimina anche
le mie impostazioni e i miei dati di ZettelApp**, non spuntata, che rimuove preferenze, chiavi API salvate, log, cache e
backup automatici, **e tutte le tue note** (database e allegati dei vault). Se la lasci senza spunta, le note vengono conservate. Su Linux, rimuovi il pacchetto (`sudo apt remove zettelapp`, o disinstallalo
dal tuo gestore di software); le tue note e le tue impostazioni in `~/.config/ZettelApp` restano, a meno che tu non le elimini
personalmente. Per la versione portatile, elimina la sua cartella; le sue preferenze si trovano nel registro in
`HKEY_CURRENT_USER\Software\ZettelApp` su Windows, o in `~/.config/ZettelApp/ZettelApp.conf` su Linux, mentre
log e backup sono in `%LOCALAPPDATA%\ZettelApp` su Windows o in `~/.local/share/ZettelApp` su Linux.

### Qualcosa è andato storto. Dove sono i log?

In `%LOCALAPPDATA%\ZettelApp\Logs` su Windows, o in `~/.local/share/ZettelApp/Logs` su Linux. Includi la parte rilevante quando
[segnali un problema](https://github.com/DutraIRS/ZettelApp/issues). Prima, verifica che non contenga nulla di privato.
