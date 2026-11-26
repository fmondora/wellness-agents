# Il Cuoco (nutritionist 0.2.0) — Implementation Plan

> **Esecuzione:** decisa da Francesco (CLAUDE.md globale, sotto le 2.000 righe): un implementer
> per pezzo coerente — **A** = Task 1-3, **B** = Task 4-5 — poi **una** revisione avversariale
> sul diff finito col modello più capace. Niente ledger né brief su disco. Steps con `- [ ]`.

**Goal:** rifondare il plugin `nutritionist` come il Cuoco e dare al canale di Hṛdaya le foto in ingresso e il cue dei pasti.

**Architecture:** il Cuoco è prosa (AGENT.md + skill + knowledge) più due script deterministici
per i numeri (diario e fabbisogno, incroci). Hṛdaya scarica le foto in `data/telegram/photos/`,
le mette in coda, e il servizio emette `PASTO` agli orari del setup del Cuoco; la sessione
convoca la skill del Cuoco e consegna il blocco firmato.

**Tech Stack:** python3.12 stdlib, pytest; Telegram Bot API (`getFile`); plugin Claude Code.

**Spec:** `specs/nutritionist.md` (leggerla tutta prima di iniziare).

## Global Constraints

- Firma «🍲 Cuoco». Nomi degli esercizi in inglese CrossFit, il resto in italiano.
- Nel plugin nulla di personale (il repo è pubblico): dati solo nel repo dati (`WELLNESS_DATA` o cwd).
- Il Cuoco scrive solo `data/nutritionist/` e `memory/agents/nutritionist.md`.
- AGENT.md ≤ 250 righe, le 12 dimensioni di `specs/TEMPLATE.md`, procedure nella skill.
- Numeri sul cibo sì, mai voti; totali accanto al fabbisogno con fonte, tono informativo.
- Composizione: nel plugin solo USDA FoodData Central o sottoinsieme curato con fonte per voce; niente CREA nel plugin.
- Foto: `data/telegram/photos/` e `data/nutritionist/photos/` fuori da git, mai cancellate.
- Bump: nutritionist 0.1.2 → 0.2.0, hridaya patch o minor; hridaya è installato in due scope (user + project).

## Review Focus

1. Album di più foto (stesso `media_group_id`) → una sola riga in coda con tutte le foto, non N messaggi.
2. `getFile`/download che fallisce o foto oltre 20 MB → la riga entra comunque con `photo_error`, il bot non cade.
3. Red flag scritta nella didascalia di una foto → stessa escalation del testo.
4. Peso o altezza assenti → le calorie vengono dal dispositivo se c'è, le proteine escono senza confronto; senza nessuno dei due `needs()` = `None`, nessuna eccezione.
5. `data/nutritionist/setup.json` assente o senza `meal_times` → nessun cue `PASTO`.

---

### Task 1: Diario dei pasti e fabbisogno (A)

**Files:**
- Create: `nutritionist/scripts/meal_log.py`, `nutritionist/scripts/tests/conftest.py`, `nutritionist/scripts/tests/test_meal_log.py`

**Interfaces:**
- Produces:
  - `item_nutrients(item: dict) -> dict` — item `{name, grams, per100: {kcal, protein_g, carb_g, fat_g}, source, confidence}` → `{kcal, protein_g, carb_g, fat_g}` (= grams·per100/100, 1 decimale).
  - `append_meal(meal: dict) -> dict` — valida, calcola `totals` e `confidence` (media pesata sui grammi), aggiunge `id`, scrive una riga in `data/nutritionist/meals.jsonl`, restituisce la riga. `ValueError` se grams ≤ 0, confidence fuori [0,1], `type` fuori `colazione|pranzo|cena|spuntino`. `photo` può essere `null`.
  - `correct_meal(meal_id: str, items: list[dict]) -> dict` — riga nuova con `corrects: meal_id` (append-only, niente riscritture).
  - `day_totals(day: str) -> dict` — somma dell'ultima versione di ogni pasto del giorno.
  - `needs(setup: dict, profile: dict, on: date) -> dict | None` — `{kcal, kcal_source, kcal_days, bmr, protein_g, protein_source}`. **Calorie, in quest'ordine:** (1) dispositivo — mediana di `fitbit.calories.total` in `data/logs/<d>.json` sugli ultimi 7 giorni *completi* prima di `on` (il giorno in corso non conta: è parziale), almeno 4 giorni validi, `kcal_source` = `"wearable:fitbit"` (o il nome della fonte se la chiave è di un altro device), `kcal_days` = n; (2) se no, teorico Mifflin × fattore, `kcal_source` = `"teorico:mifflin"`. Proteine sempre teoriche (g/kg). **Peso e altezza, in quest'ordine:** ultimo `weight_kg` / `height_cm` del sync in `data/logs/` (li estrae già `health_sync.py` se sono nell'app), poi `setup.json`, poi `profile.json`; nel risultato `body_source`. `None` solo se mancano sia il dato del dispositivo sia quanto serve al teorico; senza peso, `protein_g` = `None`.
  - `append_body(rec: dict) -> dict` — `{at, clothes: larghi|uguali|stretti, size?, waist_cm?, weight_kg?, height_cm?}` → riga in `data/nutritionist/body.jsonl`; `waist_cm` 50-200, `ValueError` fuori dominio. `needs()` usa anche l'ultimo peso/altezza di `body.jsonl` (dopo il sync, prima del setup).
  - `waist_to_height(waist_cm, height_cm) -> float` (2 decimali).
  - `append_hunger(rec: dict) -> dict` — `{at, moment: prima|dopo|pomeriggio, intensity: 0-10, kind: stomaco|testa, satiety?}` → riga in `data/nutritionist/hunger.jsonl`; `ValueError` fuori dominio.
  - CLI: `python3.12 meal_log.py add <json> | correct <id> <json> | day <YYYY-MM-DD>`.

- [ ] **Step 1: test** — `test_item_nutrients` (150 g, kcal 130/100 → 195.0); `test_append_meal_scrive_e_calcola`; `test_append_meal_rifiuta_grammi_zero`; `test_pasto_senza_foto_valido`; `test_correzione_vince_nel_totale_del_giorno`; `test_needs_proteine_1_6_g_kg` (80 kg → `protein_g` 128.0, `protein_source` che contiene «Morton 2018»); `test_needs_kcal_da_wearable_mediana_7_giorni` (totali 2900, 3000, 3100, 3150, 2800, 3200, 3050 → 3050, source `wearable:fitbit`); `test_needs_ignora_il_giorno_in_corso`; `test_needs_wearable_con_meno_di_4_giorni_passa_al_teorico`; `test_needs_kcal_mifflin` senza dati del dispositivo (persona di fantasia: M, nato 1980-01-15, `on` 2026-11-26 → 46 anni, 80 kg, 180 cm, fattore 1.55 → BMR 1700.0, kcal 2635.0); `test_needs_none_senza_peso_ne_wearable`; `test_peso_dal_sync_vince_sul_setup`; `test_append_hunger_rifiuta_intensita_11`; `test_append_body_e_rapporto_vita_altezza` (94 cm, 180 cm → 0.52); `test_peso_da_body_usato_se_manca_il_sync`.
- [ ] **Step 2:** `cd nutritionist/scripts && python3.12 -m pytest tests/test_meal_log.py -v` → FAIL.
- [ ] **Step 3: implementa.** Valori fissati, ognuno con la sua fonte nel codice:
  - proteine 1.6 g/kg (Morton et al., BJSM 2018);
  - BMR con Mifflin-St Jeor (10·kg + 6.25·cm − 5·età + 5 per M, −161 per F);
  - fattore di attività da `setup["activity_factor"]`, default 1.55.

  Peso e altezza si cercano in `setup` e poi in `profile`. L'età si ricava da `profile["birth_date"]` (o dalla chiave equivalente) al giorno del calcolo.
- [ ] **Step 4:** stessi test → PASS.
- [ ] **Step 5:** commit `nutritionist: meal_log, diario dei pasti e fabbisogno`.

### Task 2: Incroci (A)

**Files:**
- Create: `nutritionist/scripts/crossings.py`, `nutritionist/scripts/tests/test_crossings.py`, `nutritionist/config/crossings.json`

**Interfaces:**
- Consumes: `meals.jsonl` (Task 1), `data/logs/<d>.json` → `fitbit.sleep[0]` (`minutes_asleep`, stage `DEEP`), `fitbit.hrv_rmssd`; `data/insights/meditations.jsonl`; `data/nutritionist/hunger.jsonl`.
- Produces:
  - `crossing(pairs: list[tuple[float, float]]) -> dict` → `{n, rho, label}`, con `rho` = Spearman (stdlib).
  - `build(days: int = 56) -> dict` — scrive `data/nutritionist/crossings.json` con almeno `cena_ora↔deep`, `cena_kcal↔deep`, `cena_kcal↔hrv_mattino`, `meditazione↔fame_testa`, `pre_seduta_kcal↔seduta` (quest'ultimo solo se `session_log.jsonl` dà una metrica leggibile; se no, assente con `reason`).
- Soglie in `config/crossings.json`: `{"n_min_trend": 7, "n_min_pattern": 21, "rho_min": 0.3}`. Etichette: `insufficiente` sotto `n_min_trend`, `tendenza da osservare` fino a `n_min_pattern`, poi `pattern` solo con |rho| ≥ `rho_min`.

- [ ] **Step 1: test** — `test_spearman_monotono_rho_1`; `test_label_insufficiente_sotto_7`; `test_label_tendenza_tra_7_e_20`; `test_pattern_richiede_rho_0_3`; `test_build_salta_giorni_senza_sonno`; `test_build_metrica_seduta_assente_con_reason`.
- [ ] **Step 2:** pytest → FAIL. **Step 3:** implementa. **Step 4:** PASS.
- [ ] **Step 5:** commit `nutritionist: incroci cibo-sonno-seduta-fame`.

### Task 3: Identità, skill, knowledge (A)

**Files:**
- Rewrite: `nutritionist/AGENT.md`
- Create: `nutritionist/skills/cuoco/SKILL.md` e `nutritionist/knowledge/` con `cucina-alpina.md`, `base-energetica.md`, `base-sportiva.md`, `base-precisione.md`, `stima-da-foto.md`
- Keep: `goal-philosophy.md` solo se coerente con «numeri sì, voti no» (altrimenti in `knowledge/archive/`).
- Modify: `nutritionist/.claude-plugin/plugin.json` (0.2.0 e descrizione), `.claude-plugin/marketplace.json` (descrizione), `README.md` (riga e nodo del diagramma), `specs/nutritionist.md` (`stato: conforme` e checklist compilata).

**Interfaces:**
- Produces: la skill `nutritionist:cuoco`, con frontmatter `description` che contiene «Cuoco, cosa mangio, foto del piatto, ricetta, spesa, frigo, menù, fame». I run_type sono quelli della spec: setup, taratura, pasto, proposta, foto speciali, sondaggio fame, ricetta, bussola, review. Sondaggio delle misure ogni 4 settimane dentro la review mensile (bottoni, giro vita facoltativo; andamento, mai traguardo). La skill chiama `meal_log.py` e `crossings.py` via `${CLAUDE_PLUGIN_ROOT}/scripts/`. Il testo restituito è firmato «🍲 Cuoco» e lo consegna Hṛdaya. Le foto si copiano da `data/telegram/photos/` a `data/nutritionist/photos/`. Sondaggio fame: i bottoni li manda Hṛdaya col meccanismo delle scelte esistente (`choices.py`, tool `telegram_send` con bottoni); la risposta torna in coda con `choice` e il Cuoco la scrive con `append_hunger`. Scheda ricetta: `telegram_send_card` con immagine generata da `maestro-sauna/scripts/rito_img.py` (Nano Banana), il piatto in `data/exports/`. Il player di cucina resta fuori da questo piano (ipotesi da mostrare prima a Francesco).

- [ ] **Step 1:** scrivere AGENT.md con:
  - P1-Pn e A1-An numerati;
  - il self-check;
  - la gerarchia della spec;
  - la tabella dati;
  - i guardrail del cibo.

  Le procedure stanno nella skill (modello: `maestro-sauna/skills/maestro-sauna/SKILL.md`).
- [ ] **Step 2:** scrivere la knowledge. Ogni numero ha la sua fonte. Dove le prove sono deboli si dichiara. Solfiti e salicilati sono domande per il medico.
- [ ] **Step 3: verifica.**
  - `wc -l nutritionist/AGENT.md` deve dare ≤ 250.
  - `grep -rn "Francesco\|Mondora\|Lucia\|Anna" nutritionist/` non deve trovare niente: nel plugin non c'è nulla di personale.
  - I 12 comportamenti attesi della spec devono avere ciascuno un punto della skill che li copre: elencarli nel messaggio di commit.
- [ ] **Step 4:** commit `nutritionist 0.2.0: il Cuoco`.

### Task 4: Foto in ingresso sul canale (B)

**Files:**
- Modify: `hridaya/scripts/tg_transport.py`, `hridaya/scripts/telegram_queue.py:91` (enqueue), `hridaya/scripts/telegram_bot.py:745` (process_update), `hridaya/skills/telegram/SKILL.md`
- Test: `hridaya/scripts/tests/test_bot.py`
- Modify (repo dati `~/wip/personal/lucia`): `.gitignore` (`data/telegram/photos/`, `data/nutritionist/photos/`), `config/council.json` (`nutritionist` in `extra_voices`)

**Interfaces:**
- Produces:
  - `tt.download_file(token: str, file_id: str, dest: Path, call=call) -> Path`. Fa `getFile` e poi scarica da `https://api.telegram.org/file/bot<token>/<file_path>`. Solleva `TelegramError` se il download fallisce.
  - `tq.enqueue(..., photos: list[str] | None = None, photo_error: str | None = None)`. La riga aggiunge `photos` con i path relativi al repo dati.
  - Nel bot: per `msg["photo"]` si prende la dimensione più grande e si salva in `data/telegram/photos/YYYY-MM-DD/<message_id>.jpg`. La didascalia vale come testo e passa da `check_red_flags`. Le foto con lo stesso `media_group_id` arrivate entro 3 s finiscono in una sola riga.
  - Nella skill `hridaya:telegram`: una riga con `photos` si guarda (Read dell'immagine). Se è cibo (piatto, frigo/dispensa, menù, etichetta) si convoca `nutritionist:cuoco` e si consegna il blocco firmato. Se non è cibo, si risponde come sempre.

- [ ] **Step 1: test**, con i fixture esistenti `data` e `fake_call`:
  - `test_foto_scaricata_e_in_coda_con_didascalia`
  - `test_foto_senza_didascalia_entra_lo_stesso`
  - `test_album_una_riga_sola`
  - `test_download_fallito_riga_con_photo_error`
  - `test_red_flag_nella_didascalia`
- [ ] **Step 2:** `cd hridaya/scripts && python3.12 -m pytest tests/test_bot.py -v` → FAIL.
- [ ] **Step 3:** implementa.
- [ ] **Step 4:** tutta la suite `python3.12 -m pytest tests -q` → PASS.
- [ ] **Step 5:** commit `hridaya: foto in ingresso e instradamento al Cuoco`, e commit separato nel repo dati per `.gitignore` e `council.json`.

### Task 5: Cue dei pasti e review del Cuoco (B)

**Files:**
- Modify: `hridaya/scripts/service_watch.py:55` (scheduled_cues, docstring), `hridaya/scripts/hridaya_calendar.py` (job settimanale `nutritionist-weekly`, domenica, sul modello dei job dei coach), `hridaya/skills/servizio/SKILL.md` (cosa fare con `PASTO`), versione di hridaya
- Test: test di service_watch/calendario esistenti (`test_setup_calendar.py` o un file nuovo `test_service_watch.py`)

**Interfaces:**
- Consumes: `data/nutritionist/setup.json` → `meal_times: {"pranzo": "13:00", "cena": "19:00"}`, cioè l'ora in cui parte la proposta.
- Produces: la riga `PASTO <data> <pasto>`, una volta al giorno per ciascun pasto (stato `cues["meal"]`). Non esce se la persona è in silenzio (`push_gate.is_silent`), né se il plugin `nutritionist` non è installato, né se il setup manca. Quando la sessione riceve `PASTO`, convoca il Cuoco in run_type `proposta` e invia passando dal cancello (`push_gate`).

- [ ] **Step 1: test**
  - `test_pasto_emesso_una_volta_al_giorno`
  - `test_pasto_assente_senza_setup`
  - `test_pasto_assente_in_silenzio`
  - `test_pasto_assente_senza_plugin`
  - `test_job_nutritionist_weekly_dovuto_la_domenica`
- [ ] **Step 2:** FAIL. **Step 3:** implementa. **Step 4:** suite intera PASS.
- [ ] **Step 5:** bump hridaya e commit `hridaya: cue dei pasti e review del Cuoco`. Ricordare a Francesco di aggiornare i due scope del plugin.

### Revisione avversariale (dopo A e B)

Un solo revisore, col modello più capace, sul diff di `main..HEAD` dei due repo, con spec e piano davanti. Il report va su file e la risposta è corta. Deve guardare soprattutto:
- la Review Focus;
- dati personali finiti nel plugin;
- scritture fuori da `data/nutritionist/`;
- numeri senza fonte;
- voti travestiti da numeri;
- il cancello aggirato.
