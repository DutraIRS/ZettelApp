# Per iniziare

## Installazione

ZettelApp funziona su **Windows 10 (21H2 o successivo), Windows 11, i desktop Linux a 64 bit recenti e Android 8.0
o successivo**. Scaricalo dall'[ultima versione](https://github.com/DutraIRS/ZettelApp/releases/latest), oppure da
Microsoft Store, Snap Store o Google Play.

### Windows

| Download | Quando usarlo |
|---|---|
| [Microsoft Store](https://apps.microsoft.com/detail/9PB0HCDXF63D) | Il modo più semplice: si installa dallo Store, si aggiorna da solo e non mostra avvisi di SmartScreen. |
| `ZettelApp-Setup.exe` | Vuoi una normale installazione con una voce nel menu Start, un programma di disinstallazione in *Impostazioni ▸ App* e collegamenti `zettelapp://` che aprono le note da Anki. Non servono privilegi di amministratore: si installa solo per il tuo account. |
| `ZettelApp-Portable.zip` | Non puoi installare software, oppure vuoi eseguirlo da una chiavetta USB. Estrailo dove vuoi ed esegui `ZettelApp.exe`. |

Il programma di installazione chiede quale lingua usare e propone la lingua di visualizzazione di Windows. Il programma di installazione
e l'app sono tradotti in 11 lingue; puoi cambiare la lingua dell'app in *Opzioni*.

Ogni versione elenca i checksum SHA-256 (`SHA256SUMS.txt`). Per verificare un download in PowerShell:

```powershell
Get-FileHash .\ZettelApp-Setup.exe -Algorithm SHA256
```

### Linux

| Download | Quando usarlo |
|---|---|
| `ZettelApp-Linux-amd64.deb` | Debian, Ubuntu, Mint o un'altra distribuzione basata su `.deb`. Installalo con `sudo apt install ./ZettelApp-Linux-amd64.deb`, oppure aprilo nel tuo gestore di software. |
| `ZettelApp-Linux-x86_64.tar.gz` | Qualsiasi altra distribuzione, o se non vuoi installare nulla: estrailo dove vuoi ed esegui `ZettelApp/zettelapp`. |
| `ZettelApp-Linux-x86_64.flatpak` | Se usi Flatpak: `flatpak install --user ./ZettelApp-Linux-x86_64.flatpak` (il runtime arriva da Flathub). |
| `zettelapp` (Snap) | Dallo Snap Store: `sudo snap install zettelapp`. |

Tutti includono Python e Qt; richiedono un desktop a 64 bit (X11 o Wayland: GNOME, KDE e altri) con
le sue librerie grafiche standard. Per verificare un download in un terminale:

```bash
sha256sum ZettelApp-Linux-amd64.deb
```

L'app e la sua documentazione sono tradotte in 11 lingue; puoi cambiare la lingua dell'app in *Opzioni*.

Le chiavi API sono salvate nel Secret Service (GNOME Keyring o KWallet); senza un portachiavi restano
solo in memoria. Con il `.deb`, i collegamenti `zettelapp://` delle schede di Anki aprono le note senza bisogno di configurazione;
con le altre installazioni il gestore si configura in *Opzioni ▸ Integrazione con il desktop*. Un manifest Flatpak e una ricetta Snap
si trovano nel repository (`packaging/`).

### Android

Installa ZettelApp da [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp) (Android 8.0 o successivo). Per usare le stesse note sul
telefono e sul computer, sincronizzale tramite una cartella condivisa o via Wi-Fi; vedi
[ZettelApp su Android](android.md).

### "Il PC è stato protetto da Windows"

Le build non sono ancora firmate digitalmente, quindi Microsoft Defender SmartScreen potrebbe mostrare un avviso la prima volta che esegui
il programma di installazione. Se lo hai scaricato dalla pagina ufficiale delle versioni e il checksum corrisponde, scegli
**Ulteriori informazioni ▸ Esegui comunque**.

## Il tuo primo vault

Un **vault** è una cartella che contiene le tue note: un file di database (`zettel.db`) e una cartella `assets` per le immagini.
Al primo avvio ZettelApp ne crea uno in **Documenti\ZettelApp** (Windows) o **~/Documents/ZettelApp**
(Linux) con undici note iniziali collegate tra loro. La nota
*Ti diamo il benvenuto in ZettelApp* ti guida attraverso collegamenti, tag, immagini, mappe mentali, flashcard e il resto dell'app. Un'avventura
facoltativa di dieci minuti offre lo stesso giro attraverso azioni reali. I nuovi vault creati con
*File ▸ Nuovo vault…* o *File ▸ Apri vault…* ricevono lo stesso materiale iniziale, così puoi lavorare altrove,
per esempio in una cartella di OneDrive.
*File ▸ Apri recenti* elenca i vault usati per ultimi. Per usare le stesse note su più computer, vedi
[Sincronizzazione tra dispositivi](export-import.md#sincronizzazione-tra-dispositivi).

Le note si salvano automaticamente mentre scrivi. Non c'è nessun pulsante Salva.

## Un giro della finestra

![La pagina Note](../website/assets/screenshots/notes-light.png)

La **barra di navigazione** a sinistra passa da una pagina all'altra (da Ctrl+1 a Ctrl+6):

- **Note**: l'elenco delle note, l'editor e un pannello laterale.
  - L'*elenco* ha la ricerca (funzionano anche i filtri `tag:nome`), un filtro per tag, l'ordinamento e il cestino.
  - L'*editor* ha il titolo, i tag, un collegamento alla fonte facoltativo e le schede **Nota** (Markdown, con le
    modalità Modifica, Vista divisa e Vista lettura), **Mappa mentale** e **Flashcard**.
  - Il *pannello laterale* mostra i **Collegamenti suggeriti**, i **Collegamenti** della nota e i suoi **Collegamenti in entrata**.
- **Grafo**: le tue note come una rete in 2D o 3D, colorate per tag o per gruppo tematico.
- **Statistiche**: statistiche e grafici sul tuo vault.
- **Ripasso**: ripassi con ripetizione dilazionata, quiz e Anki.
- **Chiedi**: fai domande sulle tue note usando un provider di IA a tua scelta (facoltativo).
- **Attività**: cosa è cambiato nel tuo vault e chi l'ha cambiato (tu, un assistente IA, un altro dispositivo,
  un'importazione), con *Annulla questo gruppo…*. Qui attendono la tua approvazione le modifiche proposte da un assistente,
  e anche le modifiche sostituite dalla sincronizzazione (vedi [Server MCP](mcp-server.md) e [Sincronizzazione tra dispositivi](export-import.md#sincronizzazione-tra-dispositivi)).

**Opzioni** (in fondo alla barra, oppure *Strumenti ▸ Opzioni…*, Ctrl+,) contiene le preferenze: tema, dimensione
del testo dell'editor, suggerimenti di collegamento, tipi di collegamento, IA, server MCP, Anki, Zotero, integrazione con il desktop e backup.

L'app segue l'impostazione **chiaro/scuro** e il **colore d'accento** del sistema (Windows, GNOME e KDE). Puoi
forzare un tema in *Visualizza ▸ Tema*.

Se cambi il colore d'accento mentre l'app è aperta, l'app si adegua subito.

*Nero (OLED)* è il tema scuro su nero puro, per gli schermi OLED. In *Opzioni ▸ Generale* puoi scegliere il
tuo **colore principale** (pulsanti e altri accenti), **colore secondario** (collegamenti), **colore di
evidenziazione** (testo selezionato e risultati della ricerca) e **colore del testo**; *Usa il colore del tema*
ripristina quello originale.

## Aggiornamenti

Circa quattro secondi dopo l'avvio, ZettelApp effettua una sola richiesta HTTPS a
`https://dutrairs.github.io/ZettelApp/version.json` per conoscere la versione più recente. Non invia nient'altro
(solo uno user-agent `ZettelApp/<version>`) e, se la richiesta non riesce, non vedrai nulla. Quando esiste una versione più recente,
compare un piccolo avviso nell'angolo in basso a destra, al massimo una volta per versione. Su Windows
aspetta che il Microsoft Store offra quella versione, il che può richiedere da qualche ora a tre giorni
lavorativi dopo il rilascio (è il sito a interrogare lo Store, quindi ZettelApp continua a fare solo questa
richiesta). Dice in una frase cosa cambia la nuova versione. Non prende mai il
focus. **Scarica** porta al Microsoft Store (su Linux, allo Snap Store, al tuo centro software o al file del
tuo pacchetto), **✕** chiude l'avviso e
**Non cercare aggiornamenti** disattiva il controllo. Puoi riattivarlo in
*Strumenti ▸ Opzioni ▸ Generale ▸ Cerca aggiornamenti all'avvio di ZettelApp*. ZettelApp non installa mai
nulla da solo.

## Disinstallazione

Su Windows, disinstalla da *Impostazioni di Windows ▸ App ▸ App installate ▸ ZettelApp ▸ Disinstalla*. Dopo la conferma, una finestra offre
l'opzione **Elimina anche le mie impostazioni e i miei dati di ZettelApp**, non spuntata. Rimuove le tue impostazioni, le chiavi
API salvate, i log, la cache e i backup automatici (`%LOCALAPPDATA%\ZettelApp`) **e tutte le tue note** (il database
e gli allegati dei tuoi vault). Lasciala senza spunta per conservare le note. Per la versione portatile, elimina la sua cartella. Su Linux, rimuovi
il pacchetto (`sudo apt remove zettelapp`, o disinstallalo dal tuo gestore di software); le tue note e le tue
impostazioni in `~/.config/ZettelApp` restano dove sono, a meno che tu non le elimini.

## Prossimi passi

- Impara la sintassi delle note in [Note e collegamenti](notes-and-links.md).
- Leggi come funzionano i [suggerimenti di collegamento](link-suggestions.md).
- Premi **F1** in qualsiasi momento per aprire questa documentazione, oppure consulta le [scorciatoie da tastiera](keyboard-shortcuts.md).
