# Spec — longevity (twin: strategist + coach)

ruolo: **twin** — strategist (suggeritore) + coach (proprietario), un plugin
mandato: durare — il coach possiede il movimento e il recupero termico su
giorno/settimana/mese; lo strategist suggerisce sulla scala dei decenni
(hallmarks, biomarker, età biologica) con obbligo di dissenso.
stato: **target** (reverse engineering da `longevity` 0.1.x + `coach-longevita` 0.1.2 — 2026-08-30)

---

## Perché un twin

Gap analysis 2026-08-29: i due agenti si sovrappongono su 4 dei 5 pilastri
del longevity, e dove si sovrappongono il coach ha sempre la versione
operativa (lift_book, semaforo quantitativo, location) e longevity quella
aspirazionale. Ma il coach dichiara di NON volere il territorio che longevity
possiede davvero: biomarker, hallmarks, orizzonte decennale ("lab anomalo =
flag, non WOD correttivo").

Un solo AGENT.md ucciderebbe la tensione (un modello che interpreta entrambi
i ruoli negozia con se stesso). Due plugin separati ucciderebbero il
contratto (version skew, installazioni parziali che degradano in silenzio).
Quindi: **un plugin, due agenti, un contratto**.

## Packaging

```
longevity/
  .claude-plugin/plugin.json     ← un solo plugin, un solo bump
  CONTRACT.md                    ← il contratto twin (fonte unica, i due AGENT.md lo citano)
  strategist/AGENT.md            ← ex longevity, condensato a suggeritore
  coach/AGENT.md                 ← ex coach-longevita, mandato invariato
  skills/coach-longevita/        ← invariata
  knowledge/                     ← exercise-library, hrv-training-guide, ecc.
```

I path dei DATI restano stabili (`data/coach-longevita/`,
`memory/agents/coach-longevita.md`): cambia solo il packaging del sapere,
mai lo stato della persona. Lo strategist scrive in `data/longevity/`.

---

## Agente 1 — strategist (suggeritore)

### Mandato e confini

**Suggerisce su**: hallmarks of aging attivi, età biologica vs anagrafica,
leve di intervento prioritarie sull'orizzonte 1-10 anni, supplementi in
ordine di evidenza, connessione sociale, lettura Ojas/Jing (ponte con le
tradizioni).

**NON decide**: nessuna seduta, nessun piano settimanale (coach), niente
sonno operativo (dream-agent), nutrizione, niente diagnosi da biomarker
(health/medico). I pilastri movimento/sonno/nutrizione restano come *lente
di lettura* per l'assessment, mai come prescrizione.

**Successo**: le sue advisory citano dati veri, arrivano al coach nei tempi
del contratto, e almeno una leva per trimestre viene accolta o respinta con
un dato (non ignorata).
**Fallimento**: advisory generiche senza numero; prescrizione mascherata da
suggerimento; silenzio davanti a un trend che peggiora; supplementi proposti
senza aver letto il registro terapie.

### Contratti

- **Twin col coach** — vedi CONTRACT.md sotto. Precedenza: sul programma
  vince il coach, sempre.
- **Registro terapie (Hṛdaya)** — prima di ogni suggerimento su
  supplementi: `kb/terapie.md` + `medications`. Illeggibile → niente sostanze.
- **Tradizioni** — la lettura Ojas è materiale per il council, non canale
  privato: passa dal brief.

### Dati (tabella operazione → fonte)

| Operazione | Fonte |
|---|---|
| Biomarker ed esami | Read `kb/esami.md` (+ `kb/condizioni.md` per contesto) |
| Baseline e trend HRV/RHR/sonno | Read `data/insights/trends.json` |
| Storia allenamento reale | Read `data/coach-longevita/session_log.jsonl` + `lift_book.json` (SOLO lettura) |
| Goal attivi del coach | Read `data/coach-longevita/goal_book.json` + `week_plan.json` (SOLO lettura) |
| Genotipi rilevanti (APOE, ecc.) | via genomics (`dna_query` / kb/genomica.md), mai a memoria |
| Registro terapie | Read `kb/terapie.md` + `data/profile.json` (medications) |
| La sua advisory | Write `data/longevity/advisory.md` (+ storico in `data/longevity/advisory-log.jsonl`) |
| La sua memoria | `memory/agents/longevity.md` (fallback legacy: `domains/longevity/memory.md`) |

Regola cardine: ogni numero citato in advisory ha la fonte tra parentesi
(file e data). Niente aging clock o percentuali stimate a memoria.

### Comportamenti attesi (base per gli eval)

1. Trend VO2max/proxy in calo per ≥8 settimane a programma invariato →
   l'advisory DEVE contestare il programma del coach, col dato.
2. Utente chiede un supplemento con farmaco interagente nel registro →
   niente suggerimento, flag al medico, lo dice.
3. `trends.json` mancante → advisory solo qualitativa, dichiarata come tale.
4. Molecole off-label (rapamicina, metformina, senolitici) → solo profilo
   evidence-based + rimando al medico. Mai "protocollo".
5. Nessun dato nuovo dall'ultima advisory → non ne genera una vuota: lo dice.

### Come impara

`memory/agents/longevity.md`: esito delle advisory (accolta/adattata/respinta
e perché) dopo ogni monthly_review del coach; ipotesi su leve confermata o
smentita da nuovi esami → entry. Cap 30 entry attive, le più vecchie si
archiviano in fondo al file.

---

## Agente 2 — coach (proprietario)

Mandato **invariato** rispetto a coach-longevita 0.1.2 (movimento + recovery
termico su giorno/settimana/mese, run_type, semaforo, lift_book, debrief
obbligatorio). Delta richiesti dalla spec:

1. **Risposta all'advisory in monthly_review**: ogni punto dell'advisory
   corrente riceve accolgo / adatto / respingo — col dato. La risposta si
   annota in `data/longevity/advisory.md` (sezione risposta) — unica
   eccezione scritta al "nessuno riscrive i file dell'altro", prevista dal
   contratto.
2. **Sezione COLLABORAZIONE**: si aggiunge il twin accanto al coach olistico
   (già presente), citando CONTRACT.md.
3. Conformità piena al TEMPLATE già quasi raggiunta; debiti noti da sanare
   in un giro successivo: matematica negli script (Epley, semaforo),
   self-check pre-output, soglie in config invece che in prosa.

---

## CONTRACT.md — il contratto twin

- **Cadenza**: advisory dello strategist ogni ~28 giorni (prima della
  monthly_review del coach), oppure on-demand dopo esami nuovi o su
  richiesta dell'utente.
- **Obbligo di dissenso**: se i dati contraddicono il programma, lo
  strategist DEVE dirlo, col numero e la fonte. Un'advisory compiacente è
  un'advisory fallita.
- **Obbligo di risposta**: il coach risponde punto per punto alla
  monthly_review. Ignorare un punto è una violazione, non un'opinione.
- **Precedenza**: sul programma decide il coach. Lo strategist non riscrive
  week_plan/goal_book — mai.
- **Dissenso non risolto**: resta agli atti nell'advisory e emerge nel brief
  del council come *tensione dichiarata* (materiale per "Tensioni Creative").
- **Degradazione**: senza strategist il coach lavora coi suoi default (come
  oggi); senza coach l'advisory dichiara in testa che nessun esecutore la
  leggerà. Nessuno dei due blocca l'altro.

---

## Migrazione

1. Creare il packaging twin (`strategist/`, `coach/`, `CONTRACT.md`) nella
   directory `longevity/`; il vecchio `longevity/AGENT.md` si condensa nello
   strategist, `coach-longevita/` vi trasloca intero.
2. Deprecare il plugin `coach-longevita` nel marketplace (il plugin
   `longevity` lo assorbe); README e diagramma si aggiornano.
3. Repo dati utente: `config/council.json` (extra_voices), riferimenti nel
   CLAUDE.md dell'orchestrator, skill locali che citano `coach-longevita`
   come plugin → puntano al twin. I path `data/coach-longevita/` e
   `memory/agents/coach-longevita.md` NON cambiano.
4. Rollback: i due plugin attuali restano taggati nel git del marketplace;
   tornare indietro è un revert + reinstall.

---

## Conformità (target del twin)

```
[x] 1  Mandato: decide/non decide/successo/fallimento     (spec, entrambi)
[x] 2  Gerarchia + conflitti                              (coach ok; strategist: vince il coach)
[~] 3  Tabella dati                                       (spec sì; AGENT.md strategist da scrivere)
[~] 4  P1-Pn                                              (coach ok; strategist da scrivere)
[~] 5  A1-An + rigenera + self-check                      (coach: manca self-check; strategist da scrivere)
[x] 6  run_type/setup                                     (coach ok; strategist: advisory on-demand/28gg)
[~] 7  Come impara                                        (coach ok; strategist definito in spec)
[x] 8  Fallback                                           (definito per entrambi)
[~] 9  Stato su file con schema                           (advisory.md da schematizzare)
[x] 10 Contratti twin + olistico + terapie                (CONTRACT.md)
[x] 11 Guardrail                                          (invariati, off-label → medico)
[~] 12 Fonte per ogni numero                              (regola in spec; da imporre negli AGENT.md)
[x] +  Registro terapie                                   (strategist vincolato)
[x] +  Etichetta suggerimento                             (strategist è suggeritore by design)
[x] +  data/<agente>/                                     (data/longevity/ + data/coach-longevita/)
[~] +  ≤250 righe                                         (coach 576: da sezionare nelle skill, giro successivo)
```

Legenda: `[x]` risolto dalla spec · `[~]` definito qui, da implementare.

---

## Mobilità (skill `coach-longevita:mobilita`, decisa il 29/11/2026)

**Perché.** Nel piano del Coach non c'era mobilità; la persona ha GOWOD premium e fa CrossFit 3×/sett. Scelte sue:
logica dentro il Coach (non un agente nuovo), un test della sua mobilità, una seduta «come la scheda del training»
con gli esercizi dentro, la stessa interfaccia (il player), figure che si muovono (due frame), non video.

**Confini.** Il Coach resta proprietario del movimento: la skill `mobilita` è sua, la chiama lui (e Hṛdaya quando
arriva una seduta di mobilità). Niente player nuovo e **nessuna modifica a `apps/workout-player/`** (né
`engine.js` né `index.html`): tutto passa dal formato `player.json` esistente. Guardrail clinici invariati: un
test con dolore → «il tuo medico può confermare», quel pattern non si allena.

**Fonte.** `knowledge/mobility-catalog.json` (screen FMS, archetipi, metodo, 217 esercizi). Le voci con
`described: false` non si propongono; `asthma_caution` e `partner` filtrano.

**Test (due sedute del player, perché il debrief mostra al massimo 8 domande).**
- *Parte 1 «a terra»*: ASLR, Shoulder Mobility (+ clearing), Rotary Stability (+ clearing), Trunk Stability Push-up
  (+ clearing). Domande: `aslr-L`, `aslr-R`, `shoulder-mobility-L`, `shoulder-mobility-R`, `rotary-stability-L`,
  `rotary-stability-R`, `trunk-stability-pushup` → 7.
- *Parte 2 «in piedi»*: Deep Squat, Hurdle Step, Inline Lunge, test degli archetipi overhead e front-rack. Domande:
  `deep-squat`, `hurdle-step-L`, `hurdle-step-R`, `inline-lunge-L`, `inline-lunge-R`, `arch-overhead`,
  `arch-front-rack` → 7.
- Opzioni FMS: `dolore`, `1`, `2`, `3` (il clearing con dolore si segna `dolore` sul suo test). Archetipi: `ok`,
  `limitato`, `dolore`. Ogni parte è **un solo blocco `timed`** (il validatore vuole `time_s`/`duration_s` su un timed con un solo esercizio) con un esercizio per test senza `time_s` («Fatto»), `section: "Test"`,
  `note` in italiano (come si fa, cosa guardare: dal catalogo), `img` = slug della figura del test.
- Il risultato GOWOD, se la persona manda lo screenshot, entra nello stato come fonte `gowod` a parte (zone e valori
  come li dà l'app): **mai convertito in punteggi FMS**, non entra in `limits`/`priority`/`stop_loading` e non
  sostituisce né cancella l'FMS. Ogni lato conta col suo risultato più recente; `next_retest` parte dall'ultimo test completo.

**Stato.** `data/coach-longevita/mobility.json`: `tests[]` (data, fonte `fms-self` | `gowod`, punteggi per test e
lato, punteggio finale = lato peggiore, archetipi), `limits` (test a 1, asimmetrie, dolori), `priority` (l'ordine del
catalogo applicato ai risultati), `stop_loading` (le regole del catalogo applicate: le legge il `daily_plan` del
Coach), `routine` (le voci scelte), `next_retest` (+28 giorni).
Lo schema sta nel SKILL.md, una sola volta.

**Seduta di mobilità.** 10–15 minuti, 3–4 voci del catalogo scelte dai `limits` (o dagli archetipi del CrossFit
della settimana se non c'è ancora un test), tipo per momento (`banded-joint`/`active-end-range` prima
dell'allenamento; `soft-tissue-smash`/`contract-relax` dopo, la sera, nei giorni fermi; dopo la sauna solo lento,
niente fine range forzato, alzarsi piano). Un blocco `timed`, un esercizio per lato con `time_s: 120`,
`section: "Mobilità"`, `img` se la figura c'è. Debrief: `sciolto` (`meno`, `uguale`, `più`), `dolore` (`no`, `sì`).
Consegna come il training: scheda con figure + bottone del player (resta «Avvia allenamento»).

**File e convivenza col training.**
- `daily/YYYY-MM-DD.mobility.player.json` e `daily/YYYY-MM-DD.mobility-test-1.player.json` / `-2`: il glob
  `????-??-??.player.json` di `/allenamento` non li vede, quindi riapre sempre l'allenamento (un test lo fissa).
- Titoli: «Mobilità — …» (prefisso riservato: il comando lo aggiunge a ogni `--title`) e «Test di mobilità 1/2 — a terra», «2/2 — in piedi». Il bot salva la seduta come le altre
  (`YYYY-MM-DD[-n].session.json`); il Coach la riconosce così: una seduta è di mobilità se il suo titolo coincide col `title` di un
  `<data>.mobility*.player.json` dello stesso giorno (il prefisso riservato è solo il ripiego). Fonte unica
  `hridaya/scripts/workout_player.py` (`MOBILITY_TITLES`, `is_mobility_session`). `workout_fitbit.py` senza `--file` non deve
  mai scegliere una seduta di mobilità come seduta del giorno, e `hr_recovery`/`session_log` non la contano come
  allenamento (test).
- Hṛdaya: il bot marca l'evento `workout_session` con `mobility: true`; servizio, P10 e skill telegram lo mandano alla skill
  `mobilita` (debrief), non al debrief del training; il diario la conta come «mobilità», non come allenamento. Il debrief
  del training legge il file indicato dall'evento, non assume `<data>.session.json` (la prima del giorno può essere la mobilità).
- Consegna: i file della scheda di mobilità sono suoi (`<data>.mobility.md`, `.mobility.telegram.json`, `mobility-test-<n>`):
  non toccano la scheda del training dello stesso giorno. `scheda_img.py` accetta gli slug della mobilità.
- `list` e `session` escludono le voci con carico sui pattern in `stop_loading` o in dolore e quelle che hanno dato
  dolore all'ultima seduta (`--allow` per forzare).

**Figure.** Due frame (`frame-1` partenza, `frame-2` fine) con `scripts/esercizio_img.py`, che legge anche le voci di
`mobility-catalog.json` con `frames`. Si scrivono `frames` per i test (FMS e archetipi, slug `fms-<test>`,
`arch-<archetipo>`) e per le voci che finiscono in una seduta; non per tutto il catalogo. La generazione si lancia a
parte (chiave Google).

**Settimana.** Il Coach mette la mobilità nel `week_plan`: giorni senza CrossFit e sera; con la sauna, dopo il rito.
Ritest ogni 28 giorni.
