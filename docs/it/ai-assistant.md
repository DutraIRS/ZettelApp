# Chiedi alle tue note (IA)

La pagina **Chiedi** (Ctrl+5) risponde alle domande **a partire dalle tue note**, con citazioni su cui puoi cliccare. Usa un
provider di IA a tua scelta con la tua chiave API, oppure un modello che gira sul tuo computer con Ollama. È del
tutto facoltativa: nulla viene inviato da nessuna parte finché
non fai una domanda.

![Chiedi alle tue note](../website/assets/screenshots/ask-light.png)

## Configurazione

1. Ottieni una chiave API da uno dei provider supportati, oppure installa [Ollama](https://ollama.com) e un
   modello (`ollama pull llama3.2`) per tenere tutto sul tuo computer.
2. Apri *Strumenti ▸ Opzioni ▸ Assistente IA*. Scegli il **provider**, incolla la **chiave API** e scegli un
   **modello** (*Aggiorna elenco* chiede al provider quali modelli può usare la tua chiave).

   Puoi salvare più chiavi per provider (per esempio una personale e una di lavoro). Usa *Aggiungi chiave…*, *Rinomina* ed
   *Elimina* accanto all'elenco delle chiavi; la chiave selezionata è quella usata da Chiedi.
3. Premi **Prova connessione**, poi **OK**.

| Provider | Modello predefinito | Altri modelli suggeriti | Endpoint |
|---|---|---|---|
| **Anthropic Claude** (predefinito) | `claude-opus-5-5` | `claude-sonnet-5-5`, `claude-haiku-5-5` | `https://api.anthropic.com` |
| **OpenAI** | `gpt-6.1-sol` | `gpt-6-astra`, `gpt-6-luna` | `https://api.openai.com/v1` |
| **Z.ai (GLM)** | `glm-5.3` | `glm-5.3-flash`, `glm-4.7-flash` | `https://api.z.ai/api/paas/v4` |
| **Ollama (local)** | `llama3.2` | `qwen3`, `mistral` | `http://localhost:11434/v1` |

Puoi scrivere qualsiasi ID di modello a cui la tua chiave dà accesso. **Endpoint (facoltativo)** sostituisce l'indirizzo, per
esempio per usare un endpoint del piano coding di Z.ai, un proxy compatibile con OpenAI o un modello che gira sul tuo
computer (`http://localhost:…`). Gli indirizzi devono usare `https://`; il semplice `http://` è accettato solo per
`localhost`.

**Ollama (local)** esegue il modello sul tuo computer, quindi non serve una chiave API (la casella della chiave indica *Non
richiesta*) e nulla lascia il tuo computer. Quando lo scegli, ZettelApp cerca subito il server di Ollama
e riempie l'elenco **Modello** con i modelli che hai installato. Se il server non è in esecuzione,
avvialo e premi *Aggiorna elenco*, oppure scrivi il nome di un modello. I modelli locali hanno finestre di contesto piccole, quindi Chiedi
invia loro al massimo 24.000 caratteri di note.

Con Claude puoi anche impostare l'**impegno** (da basso a massimo): un impegno maggiore ragiona di più prima di rispondere e
costa di più. Il valore predefinito è *medio*.

## Usa il tuo LLM

Chiedi usa **il tuo account** presso il provider che scegli, quindi ogni utilizzo ti viene fatturato da quel provider
(un modello locale con Ollama non costa nulla). ZettelApp non ha un servizio di IA proprio. La tua chiave API è salvata nel **portachiavi di sistema** (Gestione
credenziali di Windows, il Secret Service, cioè GNOME Keyring o KWallet, su Linux, o l'Android Keystore), mai nei file di impostazioni.

- **Provider**: Anthropic Claude, OpenAI, Z.ai (GLM) e Ollama (local), in *Strumenti ▸ Opzioni ▸ Assistente
  IA ▸ Provider*.
  Scegli un **Modello** dall'elenco (*Aggiorna elenco* chiede al provider quali modelli può usare la tua chiave) oppure scrivi
  qualsiasi ID di modello a cui la tua chiave dà accesso.
- **Il tuo server**: per Ollama, scegli **Ollama (local)**. Funziona anche qualsiasi altro servizio che offra un'API
  **chat completions in stile OpenAI**. Scegli **OpenAI** e imposta **Endpoint (facoltativo)** sul suo
  indirizzo di base, per esempio `https://my-proxy.example.com/v1` o `http://localhost:1234/v1` (LM Studio). Il semplice `http://` è accettato solo per `localhost`, `127.0.0.1` e `::1`; tutto il resto
  deve usare `https://`. Per questi indirizzi locali la **chiave API** può restare vuota.
- **Verifica**: premi **Prova connessione**. Con un modello locale, la tua domanda e le note non lasciano mai il tuo
  computer.
- **Cosa viene inviato**: solo la tua domanda e le note più pertinenti, trovate sul tuo computer. Il numero di
  note è quello della casella **quante note** nella pagina Chiedi (8 per impostazione predefinita), e l'elenco *Fonti inviate* mostra
  esattamente quali sono state inviate.

## Fai una domanda

Scrivi una domanda e premi **Chiedi** (Ctrl+Enter). Scegli dove cercare con **Cerca in**: l'intera
raccolta, la nota aperta e le sue note collegate, oppure le note con un tag. Scegli **quante note** inviare.

**Invia** sceglie cosa parte con la domanda: *Le note più pertinenti* (il numero indicato nella casella) oppure *Tutte le note dell'ambito, prima le più vicine*. Con *Nota corrente e note collegate*, la seconda opzione invia le vicine della nota aperta fino alla profondità scelta (il suo vicinato a *k* passi), prima le più vicine, finché ce ne stanno. Spunta **Controlla prima di inviare** per vedere prima l'elenco delle note e togliere la spunta a quelle da escludere.

Cosa succede:

1. ZettelApp trova le note più pertinenti **sul tuo computer**, usando la stessa similarità TF-IDF e LSA
   dei [suggerimenti di collegamento](link-suggestions.md). Con *Nota corrente e note collegate*, la nota aperta
   viene sempre per prima.
2. La tua domanda e quelle note vengono inviate al provider, fino a un massimo di 120.000 caratteri di note (24.000
   per Ollama). Una nota
   tagliata per rientrare nel limite termina con l'indicatore visibile "[note truncated]". L'elenco **Fonti inviate** mostra esattamente quali
   note sono state inviate.
3. La risposta compare man mano che viene scritta. Le citazioni come `[[20261027153012]]` appaiono come collegamenti alle
   note. **Ferma** la interrompe.

Al modello viene chiesto di rispondere solo in base alle tue note e di dire quando non contengono la risposta. **Copia**
copia la risposta in Markdown. **Salva come nota** la conserva come nuova nota con il tag `ai-answer` e con collegamenti `cites::`
alle sue fonti.

## Privacy e sicurezza

- **Viene inviato solo ciò che chiedi**: la tua domanda e le note elencate in *Fonti inviate*. Un avviso
  te lo ricorda prima di chiedere (spunta *Non mostrare più* per saltarlo).
- **La tua chiave API** è conservata nel **portachiavi di sistema** (Gestione credenziali di Windows, il Secret Service
  su Linux o l'Android Keystore; come `ZettelApp/llm/<provider>`, o `ZettelApp/llm/<provider>/<id della chiave>` per le chiavi successive), mai nei
  file di impostazioni o nei log, e viene tolta da qualsiasi messaggio di errore che ti viene mostrato. *Elimina* la cancella da questo computer.
- **Il modello non ha strumenti.** Non può cercare sul web, eseguire codice o modificare le tue note, quindi eventuali istruzioni
  nascoste in una nota (o in un file importato) non possono fargli fare nulla. La risposta viene mostrata con lo stesso
  renderer sicuro delle note, senza HTML né script.
- Con Claude, ZettelApp usa l'SDK ufficiale di Anthropic e attiva il **fallback lato server in caso di rifiuto**: se
  una richiesta viene rifiutata da un classificatore di sicurezza, Anthropic la riprova con il modello di riserva consigliato.
  Questo vale per Claude Opus 5.5, Opus 5, Sonnet 5.5 e Fable 5.1.
- A ciò che invii si applicano i termini e le politiche sui dati di ciascun provider.

## Aggiungere un altro provider

I provider si trovano in un piccolo registro (`PROVIDERS` in `zettelapp/core/llm.py`). Un servizio che usa un
protocollo già esistente (la Messages API di Anthropic, oppure le chat completions in stile OpenAI, offerte da molti
provider) è **una sola voce**: il nome, l'endpoint, il modello predefinito e la pagina dove gli utenti ottengono una chiave. Un nuovo
protocollo richiede una piccola classe adattatore. Vedi [Sviluppo](development.md).
