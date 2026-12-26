# Privacy e sicurezza

## Cosa lascia il tuo computer

**Niente, a parte un piccolo controllo degli aggiornamenti, a meno che non sia tu a chiederlo.** ZettelApp non ha account,
telemetria né pubblicità e non carica nulla da Internet mentre lavori. Queste sono tutte le richieste di
rete che può fare:

| Quando… | ZettelApp contatta | Cosa viene inviato |
|---|---|---|
| Circa 4 secondi dopo l'avvio di ZettelApp (si può disattivare) | `https://dutrairs.github.io/ZettelApp/version.json` | Una richiesta HTTPS per quel file, con l'intestazione `User-Agent: ZettelApp/<version>`. Nient'altro: niente note, impostazioni o identificatori. Gli errori non vengono segnalati. Vedi [Aggiornamenti](getting-started.md#aggiornamenti). |
| Fai una domanda nella pagina **Chiedi** | Il provider di IA che hai configurato (Anthropic, OpenAI, Z.ai o il tuo endpoint); con Ollama su questo computer, nulla lascia il computer | La tua domanda e le note elencate in *Fonti inviate* |
| Provi la connessione IA o aggiorni l'elenco dei modelli | Lo stesso provider | La tua chiave API, per l'autenticazione |
| Clicchi **Scarica il modello** in *Strumenti ▸ Opzioni ▸ Ricerca* e confermi (oppure hai spuntato *Configura la ricerca semantica* nel programma di installazione: in quel caso al primo avvio) | `huggingface.co`, che può reindirizzare ai suoi server di download | Una richiesta HTTPS per ogni file del modello di ricerca semantica, con l'intestazione `User-Agent: ZettelApp/<version>`. Nulla sulle tue note. Ogni file viene verificato con uno SHA-256 fisso prima di essere usato. Vedi [Ricerca semantica](notes-and-links.md#ricerca-semantica). |
| Attivi **Strumenti ▸ Sincronizza via Wi-Fi** | Gli altri tuoi dispositivi, sulla **tua rete locale** | Annunci con un hash dell'identificativo del vault, un numero casuale per questo dispositivo e il suo indirizzo; e, solo ai dispositivi che hai abbinato, le modifiche del vault, tramite una connessione cifrata (TLS 1.3). Vedi [Sincronizzazione via Wi-Fi](export-import.md#sincronizzazione-via-wi-fi). |
| Usi **Sincronizza con Anki** | AnkiConnect su **questo computer** (`127.0.0.1`) | Le flashcard dell'ambito scelto |
| Usi **Inserisci ▸ Riferimento Zotero** o *Prova connessione* nelle opzioni di Zotero | Zotero su **questo computer** (`127.0.0.1`) | Le parole della tua ricerca (sola lettura) |
| Clicchi un collegamento web, usi *Aiuto ▸ Sito web di ZettelApp / Documentazione / Cerca aggiornamenti* oppure il pulsante **Scarica** dell'avviso di aggiornamento | Il tuo browser apre la pagina | Niente da parte di ZettelApp |

Per disattivare il controllo degli aggiornamenti, togli la spunta a *Strumenti ▸ Opzioni ▸ Generale ▸ Cerca aggiornamenti all'avvio di ZettelApp*;
da quel momento ZettelApp non fa alcuna richiesta finché non fai una domanda o usi una delle altre funzioni elencate sopra.

Le connessioni locali ad Anki e Zotero non passano mai da un proxy, quindi non possono essere dirottate fuori dal tuo computer.
Il server MCP non fa nessuna richiesta di rete.

## Dove si trovano i tuoi dati

| Cosa | Dove |
|---|---|
| Note, collegamenti, flashcard, cronologia dei ripassi | La cartella del tuo vault: `zettel.db` (SQLite). Per impostazione predefinita **Documenti\ZettelApp**. |
| Immagini | La cartella `assets` del vault. |
| Preferenze | Il registro di sistema, in `HKEY_CURRENT_USER\Software\ZettelApp\ZettelApp`. |
| Chiavi API | Il portachiavi di sistema (**Gestione credenziali di Windows**, `ZettelApp/llm/…`, su Windows; il Secret Service, GNOME Keyring o KWallet, su Linux; su Android, cifrate con una chiave dell'Android Keystore), mai in file o nel registro. |
| Log | `%LOCALAPPDATA%\ZettelApp\Logs` (a rotazione, al massimo pochi MB). Registrano gli errori, non le tue note, e non contengono mai le chiavi API. |
| Backup automatici | `%LOCALAPPDATA%\ZettelApp\Backups` |
| Piccola cache dell'interfaccia | `%LOCALAPPDATA%\ZettelApp\Cache` |
| Modello e indice della ricerca semantica, se la configuri | `%LOCALAPPDATA%\ZettelApp\Search`. L'indice è ricavato dalle tue note e non si trova mai nel vault, quindi non viene sincronizzato con esso. *Rimuovi modello e indice* in *Strumenti ▸ Opzioni ▸ Ricerca* lo elimina. |

Su Linux, gli stessi elementi si trovano nelle cartelle XDG: le note per impostazione predefinita in
**Documents/ZettelApp**, le preferenze in `~/.config/ZettelApp/ZettelApp.conf`, log, backup e modello di
ricerca in `~/.local/share/ZettelApp`, e la piccola cache dell'interfaccia in `~/.cache/ZettelApp`.

Il vault è una normale cartella: puoi copiarla, farne il backup o tenerla in OneDrive. ZettelApp scrive il
database con la sincronizzazione completa, un'impostazione scelta per adattarsi alle cartelle sincronizzate. Evita di aprire lo stesso vault su due
computer contemporaneamente. Per usare le stesse note su più computer, [sincronizzale tramite una cartella
sincronizzata](export-import.md#sincronizzazione-tra-dispositivi): ZettelApp vi scrive le modifiche di ogni dispositivo come semplici
file, con il testo delle note non cifrato come nel vault stesso, e il tuo servizio di sincronizzazione li trasporta. Nulla
passa da un server di ZettelApp.

## Backup e annullamento

- **Backup giornalieri:** la prima volta che un vault viene aperto ogni giorno, viene salvata una copia coerente del suo database.
  Vengono conservate le 10 più recenti (*Opzioni ▸ Backup*). *File ▸ Esegui backup del vault ora* ne crea una in qualsiasi momento.
  Le immagini sono archiviate in base al contenuto e non vengono mai eliminate automaticamente.
- **Cestino:** le note eliminate finiscono prima nel cestino e si possono ripristinare finché non lo svuoti.
- **Salvataggio automatico:** le note si salvano mentre scrivi. In caso di errori imprevisti, una finestra li segnala e ne scrive i dettagli nel
  log.

## Come ti protegge ZettelApp

Le note possono provenire da importazioni, dal web o da risposte dell'IA, quindi ZettelApp tratta il loro contenuto come non attendibile:

- **Nessun contenuto attivo.** L'HTML grezzo nelle note viene mostrato come testo, mai interpretato; nulla in una nota può eseguire
  script. L'anteprima della nota carica le immagini **solo dalla cartella `assets` del vault**, mai dal
  web o da altre posizioni del disco.
- **Elenco dei collegamenti consentiti.** Un clic su un collegamento apre solo pagine web (`http`/`https`), e-mail (`mailto`), note,
  collegamenti Zotero *seleziona elemento* / *apri PDF* e collegamenti a file locali (vedi sotto). `javascript:` e gli altri
  schemi vengono rifiutati.
- **I collegamenti a file locali mostrano soltanto il file.** Un collegamento `file:///` apre **il gestore file con il file
  selezionato**; il file in sé non viene mai aperto né eseguito. Sono consentiti solo percorsi su un'unità locale. I percorsi
  di rete (UNC) come `\\server\share` vengono rifiutati, perché la sola ricerca di uno di essi può inviare le tue credenziali
  di rete a quel server.
- **Le immagini sono verificate in base al contenuto**, non al nome del file. Sono accettati solo PNG, JPEG, GIF, WebP e BMP fino a 25 MB;
  gli SVG sono rifiutati perché possono contenere script. La verifica riguarda la firma del file e la
  dimensione compressa; le dimensioni in pixel vengono controllate la prima volta che l'immagine viene mostrata.
- **Importazioni sicure.** Gli archivi vengono controllati contro i trucchi sui percorsi ("zip-slip") e le bombe di decompressione. Ogni campo
  viene convalidato e limitato nella dimensione, le importazioni Markdown non possono uscire dalla cartella importata e un'importazione
  non riuscita lascia invariato il vault: le importazioni avvengono in un'unica transazione del database, annullata in caso di
  qualsiasi errore.
- **Esportazioni sicure.** I siti web esportati non contengono script e hanno una Content-Security-Policy rigorosa. I file
  vengono scritti in modo atomico.
- **Sicurezza del database.** Tutte le query al database usano parametri vincolati, e il testo cercato non viene mai interpretato come
  sintassi di query.
- **I collegamenti `zettelapp://`** (usati dalle schede di Anki) possono solo *aprire una nota tramite il suo ID*. Qualsiasi altra richiesta viene
  ignorata.
- **Una sola istanza per utente.** Un secondo avvio passa la sua richiesta all'app già in esecuzione attraverso un canale
  (una named pipe di Windows, o un socket locale riservato all'utente su Linux) a cui può accedere solo il tuo account utente.
- **Sicurezza dell'IA.** Il modello di IA non ha strumenti, quindi le istruzioni nascoste in una nota non possono farlo agire, e la sua
  risposta viene mostrata con lo stesso renderer sicuro. Le chiavi API restano nel portachiavi di sistema e vengono tolte dai
  messaggi di errore.
- **Il server MCP e il suo interruttore.** Il server MCP di ZettelApp risponde solo mentre ZettelApp è aperto **e**
  l'interruttore MCP nella sua barra di stato è attivo. L'interruttore esprime il tuo consenso, non è un lucchetto:
  qualsiasi programma eseguito con il tuo utente, compreso un client MCP con propri strumenti per i file,
  può comunque leggere direttamente i file del vault. L'interruttore è disattivato a ogni avvio di ZettelApp e il suo stato non viene mai salvato.
  Il server è di sola lettura per impostazione predefinita, viene eseguito solo quando il tuo client MCP lo avvia e comunica tramite
  input/output standard, senza alcuna porta di rete. Vedi [Server MCP](mcp-server.md).

## Disinstallazione

Su Windows, disinstalla da *Impostazioni di Windows ▸ App ▸ App installate ▸ ZettelApp ▸ Disinstalla*. Il programma di disinstallazione offre
l'opzione **Elimina anche le mie impostazioni e i miei dati di ZettelApp**, non spuntata. Se la spunti, rimuove le tue
impostazioni, le chiavi API salvate in Gestione credenziali, i log, la cache, i backup automatici e il modello e l'indice della ricerca semantica
(`%LOCALAPPDATA%\ZettelApp`) **e tutte le tue note** (il database e gli allegati dei tuoi vault). Se la lasci senza spunta,
le tue note restano dove sono. Su Linux, rimuovi il pacchetto (`sudo apt remove zettelapp`, o disinstallalo dal
tuo gestore di software); le tue note e le tue impostazioni in `~/.config/ZettelApp` restano, a meno che tu non le elimini.

Hai trovato un problema di sicurezza? Segnalalo in privato; vedi
[SECURITY.md](https://github.com/DutraIRS/ZettelApp/blob/main/SECURITY.md).
