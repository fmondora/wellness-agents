# Wellness Agents

Marketplace di agenti per il benessere integrato — coaching, domini medici
osservazionali e tradizioni (Ayurveda, TCM, medicina funzionale…) — installabili
**uno per uno** come plugin di Claude Code.

Il principio di design: **identità senza memoria**.

- **Qui** vivono le identità degli agenti (chi sono, come ragionano, i loro
  guardrail) e la knowledge generica (cataloghi esercizi, ontologie, protocolli).
- **Nel tuo repo dati privato** vive tutto ciò che riguarda te: profilo, log,
  esami, wearable, memorie che gli agenti accumulano su di te. Niente di
  personale entra mai in questo repository.

Ogni persona compone il proprio consiglio: installa solo gli agenti che vuole
e decide chi partecipa in `config/council.json` del proprio repo dati.

---

## Installazione

### 1. Aggiungi il marketplace

```bash
claude plugin marketplace add fmondora/wellness-agents
```

### 2. Installa i plugin che vuoi

```bash
claude plugin install wellness-core@wellness-agents      # obbligatorio
claude plugin install coach-longevita@wellness-agents    # e gli altri a scelta
```

`wellness-core` è richiesto da tutti gli altri: contiene le convenzioni del
repo dati, il fondamento ontologico e il propagation agent.

### 3. Prepara il tuo repo dati

La via semplice: crea una directory vuota, entra e lancia `/setup` —
Hṛdaya ti guida e crea tutto lui (Telegram compreso, se vuoi). Oppure a mano:

Gli agenti lavorano nella directory corrente, che deve essere il tuo repo
dati personale (privato, MAI questo repo):

```
mkdir ~/wellness-me && cd ~/wellness-me && git init
mkdir -p data kb memory/agents config
```

Crea `data/profile.json` con l'essenziale (gli agenti ti guideranno a
completarlo):

```json
{ "name": "…", "birth_year": 0, "conditions": [], "medications": [] }
```

e `config/council.json` con chi vuoi al tavolo:

```json
{
  "members": ["functional-medicine", "ayurveda"],
  "pre_reading": null,
  "extra_voices": ["coach-longevita"],
  "output_style": "compact"
}
```

Il layout completo e le regole sono in [`core/CONVENTIONS.md`](core/CONVENTIONS.md).

### 4. Primo uso

Da dentro il tuo repo dati, ad esempio con il coach:

```
/coach-longevita
```

Al primo avvio l'agente fa il **setup una tantum** (12 domande secche su
luoghi, attrezzi, tempi, preferenze, vincoli) e da lì in poi: piano del
giorno, debrief a fine seduta, piano settimanale, review mensile.

### Aggiornamenti

```bash
claude plugin marketplace update wellness-agents
claude plugin update <plugin>@wellness-agents
```

Sviluppo dal checkout locale (com'è durante la migrazione a Hṛdaya):
`claude plugin marketplace add ~/wip/personal/wellness-agents` sostituisce la sorgente GitHub senza
disinstallare nulla. Gli shim del repo dati leggono la **cache** (`~/.claude/plugins/cache/wellness-agents/`, o sotto
`$CLAUDE_CONFIG_DIR` se Claude Code usa un'altra configurazione):
dopo una modifica a uno script si alza la versione in `plugin.json` e si lancia `claude plugin update`,
altrimenti la cache resta quella vecchia.
Per hridaya, ogni versione nuova ha la sua sezione in `hridaya/NOVITA.md`, scritta per la persona
(un test lo controlla): al riavvio il bot la manda una volta sul canale, dal cancello.

---

## Plugin disponibili

| Plugin | Categoria | Cosa fa |
|---|---|---|
| `wellness-core` | core | Convenzioni repo dati, fondamento ontologico, propagation agent, /council /ask /propagate — **obbligatorio** |
| `hridaya` | frontline | Hṛdaya, il cuore: voce unica e coordinatore (/diario, /telegram, /servizio, /setup), quadro della giornata con le scadenze cliniche, convocazione degli specialisti; registro delle cose da seguire per giorni (domande a bottoni, follow-up); canale Telegram (bot, cancello dei push col silenzio notturno fino all'alzata, server MCP, `/diario`, vocali, meditazioni e canzoni generate in locale, novità di versione) |
| `coach-longevita` | coaching | Training per durare, non per performare: daily/week plan, lift book, debrief obbligatorio, uno skill ginnico alla volta, recovery termico; workout player (Telegram Mini App) |
| `dream-agent` | coaching | DreamAgent: il sonno — ora di letto a fine ciclo, piano settimanale, review settimanale e mensile |
| `maestro-sauna` | coaching | Maestro di sauna: il rito del calore con il rigore di una Spa — partitura (soglia, calore, aria, acqua, riposo) dentro i tetti della persona, rito guidato sul telefono con clessidra e suoni (Mini App `apps/rito`), debrief |
| `health` | dominio | Corpo fisico: sintomi, HRV, red flag con escalation — mai diagnosi; /sonno; pipeline dati del corpo (sync wearable, insights, trends, FC al minuto, webhook) |
| `nutritionist` | coaching | Il Cuoco: il cibo — diario dei pasti dalle foto (numeri accanto al fabbisogno, mai voti), proposte dalla giornata del Coach, del DreamAgent e del Maestro, ricette in scheda, bussola e spesa, sondaggi della fame, incroci cibo↔sonno e seduta con n e incertezza |
| `longevity` | dominio | Hallmarks dell'aging, forza e VO2max come predittori; swarm Attia · Patrick · Longo |
| `genomics` | dominio | SNP e pathway dai dati DNA del repo dati — mai determinismo |
| `george` | dominio | Framework reverse aging di @Bluefidel47 — claim etichettati |
| `ayurveda` | tradizione | Dosha, agni, ama, rasayana |
| `tcm` | tradizione | Qi, cinque elementi, pattern di organi, stagionalità |
| `functional-medicine` | tradizione | Root cause, matrice IFM, biomarker di sistema |
| `shamanic-plants` | tradizione | Intelligenza vegetale, adattogeni, dimensione cerimoniale |
| `jyotish` | tradizione | Dasha, transiti, prashna, graha-dhatu, muhurta |
| `tantra-guide` | guida | Kaula: pratica, pratyabhijna, Vigyan Bhairava, spanda |

I job schedulati (launchd/cron) restano nel repo dati dell'utente come shim
sottili che chiamano gli script dei plugin (`hridaya` per il bot, `health` per
sync e detector) con `WELLNESS_DATA` puntato al proprio repo. Mappa dei percorsi:
[`MIGRATION.md`](MIGRATION.md).

Runtime tipico nel repo dati (macOS, launchd): bot di Hṛdaya (long polling + cancello dei push, KeepAlive),
daemon (merge HRV + insight engine di `health`), sync completo del wearable al mattino, ricevitore webhook
di `health` dietro un tunnel, brief settimanale deterministico, ingest del canale del Kaula. Nessun job
lancia un LLM: risponde solo la sessione Claude aperta nel repo dati, accesa con `/hridaya:servizio`
(il server MCP `telegram` di `hridaya` dà alla sessione i tool `mcp__plugin_hridaya_telegram__*`).

---

## Chi decide e chi suggerisce

Gli agenti non sono pari: alcuni **possiedono** un mandato e decidono,
gli altri **suggeriscono** dentro quel mandato. Hṛdaya è la voce unica verso
la persona e il punto di passaggio obbligato per i suoi dati.

```mermaid
flowchart TB
    U(["👤 Utente"])
    MED(["🩺 Medico reale"])

    subgraph FRONTLINE["FRONTLINE — voce unica, proprietario dei dati"]
        GEN["🫀 hridaya<br/>triage · diario · quadro della giornata · canale Telegram<br/><b>possiede data/ e il registro terapie</b><br/>(kb/terapie.md + medications)"]
    end

    subgraph OWNERS["PROPRIETARI — decidono nel proprio mandato"]
        COACH["🏋️ coach-longevita<br/><b>movimento + recovery termico</b><br/>daily/week plan · lift book · goal book"]
        OLI["🌙 dream-agent<br/><b>sonno</b><br/>ora di letto · piano settimanale · review"]
        HEALTH["🩺 health<br/><b>escalation clinica + pipeline dati</b><br/>red flag a 3 livelli"]
        NUT["🍲 nutritionist — il Cuoco<br/><b>cibo</b><br/>diario dalle foto · proposte · bussola · incroci"]
    end

    subgraph ADVISORS["SUGGERITORI — propongono, mai prescrivono"]
        LONG["🔬 longevity — strategist<br/>hallmarks · biomarker · orizzonte decenni"]
        GEO["🥩 george<br/>protocolli come spunti, claim etichettati"]
        DNA["🧬 genomics<br/>informazione, mai determinismo"]
    end

    subgraph COUNCIL["TRADIZIONI — voci del council"]
        JYO["🕉 jyotish — pre/post reading"]
        TRAD["🌿 ayurveda · 🔴 tcm<br/>🔬 functional-medicine · 🍄 shamanic-plants"]
        TAN["🪷 tantra-guide — memoria intima,<br/>il propagator non la tocca"]
    end

    U <--> GEN
    GEN -. "registro terapie: chi suggerisce<br/>sostanze prima legge qui" .-> ADVISORS
    GEN -. "registro terapie" .-> COUNCIL
    LONG ==>|"advisory + dissenso<br/>obbligatorio, col dato"| COACH
    COACH ==>|"risposta punto per punto:<br/>accolgo / adatto / respingo"| LONG
    COACH <-->|"week_plan → / ← àncore serali<br/>conflitto: vince il più conservativo"| OLI
    COACH -->|"week_plan, sedute"| NUT
    OLI -->|"ora di letto → ora e peso della cena"| NUT
    NUT -->|"pasti prima e dopo la seduta"| COACH
    NUT -->|"incroci cena↔sonno"| OLI
    GEN ==>|"convoca + vincoli del giorno;<br/>consegna i blocchi firmati"| OWNERS
    ADVISORS -->|"suggerimenti"| OWNERS
    COUNCIL -->|"letture nel council"| U
    HEALTH -->|"red flag → subito"| MED
```

Le regole del colloquio:

1. **Ogni mandato ha un solo proprietario.** Nessun agente prescrive nel
   mandato di un altro: il movimento è del coach, il sonno di DreamAgent,
   l'escalation di health, i dati e il canale di Hṛdaya.
2. **I suggeritori etichettano.** Dosaggi, ricette e protocolli escono
   sempre come suggerimenti con fonte (dal corpus, dal database, dal file) —
   mai come prescrizioni, mai dalla memoria del modello.
3. **Il registro terapie prima di tutto.** Chi suggerisce qualsiasi sostanza
   legge prima cosa la persona sta già prendendo (via Hṛdaya). Se non
   può leggerlo, non suggerisce sostanze.
4. **Il dissenso è un dovere, non un incidente.** Longevity e coach sono
   twin: lo strategist deve contestare col dato, il coach deve rispondere.
   Il disaccordo non risolto emerge nel council come tensione dichiarata.
5. **Nessuno riscrive i file dell'altro.** Ogni agente scrive solo nel
   proprio spazio (`data/<agente>/`, la propria memoria) e legge il resto.

---

## Altri runtime

Le identità sono markdown neutro; solo il packaging cambia:

- **Grok Build / TUI** — `adapters/grok/install.sh <skills-dir>` materializza
  le skill sostituendo i path del plugin

(L'adapter Hermes è stato tolto: usava lo stesso token Telegram del canale di Hṛdaya.)

Dettagli in [`adapters/README.md`](adapters/README.md).

---

## Hṛdaya — un frontman, specialisti che decidono, script che trasportano

Design del 6/11/2026: [`docs/specs/2026-11-06-hridaya-refactor-design.md`](docs/specs/2026-11-06-hridaya-refactor-design.md).

- **Una voce sola**: Hṛdaya parla, in sessione e su Telegram; il lavoro degli specialisti arriva in
  blocchi firmati (🏋️ Coach Longevità, 🌙 DreamAgent, 🕉️ Kaula — quest'ultimo sempre intatto).
- **Un solo Claude**: risponde la sessione accesa nel repo dati (`/servizio`); senza sessione il bot
  dice una riga e accoda, e sera/mattino arrivano in versione automatica senza LLM.
- **Ritmo**: la sera la meditazione del Kaula per il mattino dopo + ora di letto (+ prelievo domani);
  dopo l'alzata, rilevata sui dati al minuto, la notte e le scadenze 48 h; in mezzo silenzio.
- **Cancello unico** dei push: silenzio dall'ora di letto all'alzata, fusione, red flag subito.

## Specs

Il repo è spec-first: ogni agente ha (o avrà) una spec in [`specs/`](specs/)
che ne definisce mandato, contratti e conformità; l'AGENT.md la implementa e
questa tabella la rispecchia. La struttura obbligatoria è in
[`specs/TEMPLATE.md`](specs/TEMPLATE.md); spec presenti:
[`hridaya`](specs/hridaya.md), [`dream-agent`](specs/dream-agent.md),
[`longevity`](specs/longevity.md) (twin strategist + coach), [`nutritionist`](specs/nutritionist.md) (il Cuoco).

## Principi non negoziabili

1. **Il repo dati è la persona; il plugin è il sapere.** Mai mescolarli.
2. **Nessun agente diagnostica o prescrive.** Niente farmaci, dosaggi,
   interpretazione di esami come diagnosi. Red flag clinici → medico, subito.
3. **Guardrail identici per tutti**, non configurabili.
4. **Output umano**: le strutture (JSON, schemi) vivono nei file di stato;
   alla persona arriva prosa da coach, non payload.

## Crediti knowledge

- Illustrazioni esercizi: [bryllim/workout-guide](https://github.com/bryllim/workout-guide)
  (MIT / CC BY-SA 4.0, Bryl Lim / Everkinetic)
- Video tecnica movimenti CrossFit: pagine *Essentials* di crossfit.com
  (lista via [bad13/crossfit](https://github.com/bad13/crossfit))
