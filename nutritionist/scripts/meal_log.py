#!/usr/bin/env python3.12
"""Diario dei pasti e fabbisogno del Cuoco (plugin nutritionist).

Scrive solo in data/nutritionist/ del repo dati (WELLNESS_DATA o cwd), sempre in append:
  meals.jsonl   un pasto per riga; una correzione è una riga nuova con `corrects`
  hunger.jsonl  risposte al sondaggio della fame
  body.jsonl    misure del corpo dal sondaggio mensile

Ogni cifra porta la sua fonte: le stime dalle foto la `confidence`, il fabbisogno da dove viene.

Uso:
  python3.12 meal_log.py add '<json pasto>'
  python3.12 meal_log.py correct <id> '<json lista alimenti>'
  python3.12 meal_log.py day YYYY-MM-DD
  python3.12 meal_log.py needs [YYYY-MM-DD]      # legge data/nutritionist/setup.json e data/profile.json
  python3.12 meal_log.py hunger '<json>'
  python3.12 meal_log.py body '<json>'
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo(os.environ.get("WELLNESS_TZ") or "Europe/Rome")   # l'ora dei pasti è sempre locale
# blocchi dei dispositivi nei log giornalieri: solo questi danno consumo, peso e altezza
DEVICE_KEYS = ("fitbit", "google_health", "garmin", "oura", "withings", "apple_health", "polar", "whoop")
BODY_SYNC_MAX_DAYS = 90               # un peso del sync più vecchio di così non vince su un dato fresco
MEAL_TYPES = ("colazione", "pranzo", "cena", "spuntino")
NUTRIENTS = ("kcal", "protein_g", "carb_g", "fat_g")
HUNGER_MOMENTS = ("prima", "dopo", "pomeriggio")
HUNGER_KINDS = ("stomaco", "testa")
CLOTHES = ("larghi", "uguali", "stretti")

# Proteine per chi fa forza: 1.6 g/kg/die. Morton RW et al., «A systematic review, meta-analysis and
# meta-regression of the effect of protein supplementation on resistance training-induced gains in
# muscle mass and strength in healthy adults», Br J Sports Med 2018;52:376-384 (punto di flesso
# 1.62 g/kg/die; IC 95% fino a 2.2).
PROTEIN_G_PER_KG = 1.6
PROTEIN_SOURCE = "teorico: 1.6 g/kg/die per chi fa forza (Morton 2018, Br J Sports Med)"

# Metabolismo basale: Mifflin MD, St Jeor ST et al., «A new predictive equation for resting energy
# expenditure in healthy individuals», Am J Clin Nutr 1990;51:241-247.
#   10·kg + 6.25·cm − 5·anni + 5 (M) / −161 (F)
# Fattore di attività (metodo fattoriale): default 1.55, «moderatamente attivo» nella tabella d'uso
# comune 1.2-1.9 (origine della tabella: da verificare). Per confronto, FAO/WHO/UNU 2004 «Human
# energy requirements» dà PAL 1.40-1.69 per stile sedentario/leggero e 1.70-1.99 per attivo.
DEFAULT_ACTIVITY_FACTOR = 1.55

# Consumo dal polso: errore non piccolo (Shcherbina A et al., J Pers Med 2017;7(2):3 — errore
# mediano del consumo energetico dal 27% in su nei dispositivi da polso testati). Il Cuoco lo usa
# come più personale del teorico, non come misura esatta.
WEARABLE_WINDOW_DAYS = 7
WEARABLE_MIN_DAYS = 4
# Un giorno conta solo se il dispositivo è stato indossato quasi tutto: almeno 20 ore di FC oraria
# (scelta di implementazione: un giorno a metà, es. sync interrotto, dà un totale falso).
WEARABLE_MIN_HOURS = 20
WEARABLE_NOTE = ("consumo stimato dal polso: errore mediano dal 27% in su (Shcherbina 2017), "
                 "più personale del teorico ma non una misura esatta")


# --- repo dati ------------------------------------------------------------------------------

def data_root(root: str | Path | None = None) -> Path:
    return Path(root or os.environ.get("WELLNESS_DATA") or os.getcwd())


def _nut_dir(root=None) -> Path:
    return data_root(root) / "data" / "nutritionist"


def _read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue            # una riga rotta non ferma il diario
    return out


def _append_jsonl(p: Path, row: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read_json(p: Path) -> dict:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _num(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _local(dt: datetime) -> datetime:
    """Un'ora con fuso (es. `created_at` UTC della coda) diventa ora locale; senza fuso è già locale."""
    return dt.astimezone(LOCAL_TZ) if dt.tzinfo else dt


def _iso(v, what: str) -> datetime:
    try:
        return datetime.fromisoformat(str(v))
    except ValueError:
        raise ValueError(f"{what}: data/ora ISO non valida ({v!r})") from None


# --- pasti ----------------------------------------------------------------------------------

def item_nutrients(item: dict) -> dict:
    """grams · per100 / 100, un decimale."""
    g = _num(item.get("grams"))
    per = item.get("per100") or {}
    return {k: round(g * (_num(per.get(k)) or 0.0) / 100, 1) for k in NUTRIENTS}


def _check_items(items) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError("items: serve almeno un alimento")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict) or not str(it.get("name") or "").strip():
            raise ValueError(f"items[{i}]: manca il nome")
        g = _num(it.get("grams"))
        if g is None or g <= 0:
            raise ValueError(f"items[{i}] {it.get('name')}: grams deve essere > 0")
        c = _num(it.get("confidence"))
        if c is None or not 0 <= c <= 1:
            raise ValueError(f"items[{i}] {it.get('name')}: confidence fuori [0,1]")
        per = it.get("per100")
        if not isinstance(per, dict) or any(_num(per.get(k)) is None or per[k] < 0 for k in NUTRIENTS):
            raise ValueError(f"items[{i}] {it.get('name')}: per100 vuole {', '.join(NUTRIENTS)} ≥ 0")
        if not str(it.get("source") or "").strip():
            raise ValueError(f"items[{i}] {it.get('name')}: manca la fonte della composizione")
        out.append({**it, "nutrients": item_nutrients(it)})
    return out


def _totals(items: list[dict]) -> tuple[dict, float]:
    tot = {k: round(sum(it["nutrients"][k] for it in items), 1) for k in NUTRIENTS}
    # pesata sulle kcal: l'olio invisibile conta per quello che pesa nel totale, l'acqua niente
    w = [(float(it["confidence"]), it["nutrients"]["kcal"]) for it in items]
    if sum(k for _, k in w) <= 0:
        w = [(float(it["confidence"]), float(it["grams"])) for it in items]
    conf = round(sum(c * k for c, k in w) / sum(k for _, k in w), 2)
    return tot, conf


def _meals(root=None) -> list[dict]:
    return _read_jsonl(_nut_dir(root) / "meals.jsonl")


def _new_id(at: datetime, mtype: str, taken: set[str]) -> str:
    base = f"meal-{at:%Y-%m-%d-%H%M}-{mtype}"
    mid, k = base, 1
    while mid in taken:
        k += 1
        mid = f"{base}-{k}"
    return mid


def _build(meal: dict, taken: set[str]) -> dict:
    if meal.get("type") not in MEAL_TYPES:
        raise ValueError(f"type: uno fra {', '.join(MEAL_TYPES)} (non {meal.get('type')!r})")
    at = _local(_iso(meal.get("at"), "at"))
    photo = meal.get("photo")
    if photo is not None and not isinstance(photo, str):
        raise ValueError("photo: path (stringa) o null")
    items = _check_items(meal.get("items"))
    totals, conf = _totals(items)
    row = {k: v for k, v in meal.items() if k not in ("id", "totals", "confidence")}
    row.update({"id": _new_id(at, meal["type"], taken), "at": at.isoformat(timespec="minutes"),
                "photo": photo, "items": items, "totals": totals, "confidence": conf})
    return row


def append_meal(meal: dict, root=None) -> dict:
    """Valida, calcola totali e confidence (media pesata sulle kcal), scrive una riga."""
    row = _build(dict(meal), {m.get("id") for m in _meals(root)})
    _append_jsonl(_nut_dir(root) / "meals.jsonl", row)
    return row


def correct_meal(meal_id: str, items: list[dict], root=None) -> dict:
    """Riga nuova con `corrects: meal_id` (append-only): stesso pasto, alimenti corretti."""
    meals = _meals(root)
    orig = next((m for m in reversed(meals) if m.get("id") == meal_id), None)
    if orig is None:
        raise KeyError(f"pasto {meal_id} non trovato in meals.jsonl")
    base = {k: v for k, v in orig.items() if k not in ("items", "totals", "confidence", "corrects")}
    row = _build({**base, "items": items}, {m.get("id") for m in meals})
    row["corrects"] = meal_id
    _append_jsonl(_nut_dir(root) / "meals.jsonl", row)
    return row


def latest_meals(root=None) -> list[dict]:
    """L'ultima versione di ogni pasto (le correzioni sostituiscono, anche a catena)."""
    meals = _meals(root)
    by_id = {m.get("id"): m for m in meals}

    def origin(m: dict) -> str:
        seen = set()
        while m.get("corrects") in by_id and m.get("id") not in seen:
            seen.add(m.get("id"))
            m = by_id[m["corrects"]]
        return m.get("id")

    last: dict[str, dict] = {}
    for m in meals:                      # in ordine di file: l'ultima riga vince
        last[origin(m)] = m
    return list(last.values())


def day_totals(day: str, root=None) -> dict:
    """Somma dell'ultima versione di ogni pasto del giorno."""
    ms = [m for m in latest_meals(root) if str(m.get("at", ""))[:10] == day]
    tot = {k: round(sum((m.get("totals") or {}).get(k, 0) for m in ms), 1) for k in NUTRIENTS}
    return {"date": day, "meals": len(ms), **tot,
            "confidence": _day_conf(ms)}


def _day_conf(ms: list[dict]):
    """Pesata sulle kcal dei pasti: un caffè non conta quanto una cena."""
    if not ms:
        return None
    w = [(m["confidence"], (m.get("totals") or {}).get("kcal", 0)) for m in ms]
    if sum(k for _, k in w) <= 0:
        return round(statistics.fmean(c for c, _ in w), 2)
    return round(sum(c * k for c, k in w) / sum(k for _, k in w), 2)


# --- sondaggi ---------------------------------------------------------------------------------

def append_hunger(rec: dict, root=None) -> dict:
    _iso(rec.get("at"), "at")
    if rec.get("moment") not in HUNGER_MOMENTS:
        raise ValueError(f"moment: uno fra {', '.join(HUNGER_MOMENTS)}")
    if rec.get("kind") not in HUNGER_KINDS:
        raise ValueError(f"kind: uno fra {', '.join(HUNGER_KINDS)}")
    for k, required in (("intensity", True), ("satiety", False)):
        v = rec.get(k)
        if v is None and not required:
            continue
        if _num(v) is None or not 0 <= v <= 10:
            raise ValueError(f"{k}: da 0 a 10")
    row = dict(rec)
    _append_jsonl(_nut_dir(root) / "hunger.jsonl", row)
    return row


def waist_to_height(waist_cm: float, height_cm: float) -> float:
    return round(float(waist_cm) / float(height_cm), 2)


def append_body(rec: dict, root=None) -> dict:
    _iso(rec.get("at"), "at")
    if rec.get("clothes") not in CLOTHES:
        raise ValueError(f"clothes: uno fra {', '.join(CLOTHES)}")
    # domini di plausibilità dell'input (non soglie cliniche)
    for k, lo, hi in (("waist_cm", 50, 200), ("weight_kg", 25, 300), ("height_cm", 100, 250)):
        v = rec.get(k)
        if v is None:
            continue
        if _num(v) is None or not lo <= v <= hi:
            raise ValueError(f"{k}: fuori dominio ({lo}-{hi})")
    row = {"source": "sondaggio", **rec}
    _append_jsonl(_nut_dir(root) / "body.jsonl", row)
    return row


# --- fabbisogno -------------------------------------------------------------------------------

def _logs_before(root: Path, on: date, inclusive: bool) -> list[tuple[str, dict]]:
    """[(giorno, log)] dal più recente, giorni ≤ on (o < on)."""
    d = root / "data" / "logs"
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("????-??-??.json"), reverse=True):
        day = p.stem
        if day > on.isoformat() or (day == on.isoformat() and not inclusive):
            continue
        out.append((day, _read_json(p)))
    return out


def _device_blocks(log: dict):
    """I blocchi dei dispositivi in un log (fitbit per primo, poi gli altri)."""
    for k in DEVICE_KEYS:
        if not isinstance(log.get(k), dict):
            continue
        yield k, log[k]


def _wearable_kcal(root: Path, on: date):
    start = (on - timedelta(days=WEARABLE_WINDOW_DAYS)).isoformat()
    vals, sources = [], []
    for day, log in _logs_before(root, on, inclusive=False):
        if day < start:
            break
        for key, block in _device_blocks(log):
            total = _num((block.get("calories") or {}).get("total")) if isinstance(block.get("calories"), dict) else None
            if total is None or total <= 0:
                continue
            hourly = block.get("heart_rate_hourly")
            if isinstance(hourly, list) and len(hourly) < WEARABLE_MIN_HOURS:
                continue
            vals.append(total)
            sources.append(key)
            break
    if len(vals) < WEARABLE_MIN_DAYS:
        return None
    src = max(set(sources), key=sources.count)
    return round(statistics.median(vals)), f"wearable:{src}", len(vals)


def _first(d: dict, keys, nested=("identity", "body", "anthropometrics")):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    for n in nested:
        sub = d.get(n)
        if isinstance(sub, dict):
            for k in keys:
                if sub.get(k) not in (None, ""):
                    return sub[k]
    return None


def _body(root: Path, setup: dict, profile: dict, on: date) -> tuple[dict, dict]:
    """Peso e altezza: il dato datato più recente fra sync del dispositivo (ultimi
    BODY_SYNC_MAX_DAYS giorni) e body.jsonl; se non c'è, setup.json e poi profile.json."""
    want = {"weight": "weight_kg", "height": "height_cm"}
    cand: dict[str, list[tuple[str, float, str]]] = {w: [] for w in want}
    oldest = (on - timedelta(days=BODY_SYNC_MAX_DAYS)).isoformat()
    for day, log in _logs_before(root, on, inclusive=True):
        if day < oldest:
            break
        for key, block in _device_blocks(log):
            for w, k in want.items():
                if _num(block.get(k)) is not None:
                    cand[w].append((day, _num(block[k]), f"sync:{block.get('body_source') or key} {day}"))
    for r in _read_jsonl(_nut_dir(root) / "body.jsonl"):
        day = str(r.get("at", ""))[:10]
        if day > on.isoformat():
            continue
        for w, k in want.items():
            if _num(r.get(k)) is not None:
                cand[w].append((day, _num(r[k]), f"body.jsonl {day}"))
    found, src = {}, {}
    for w, lst in cand.items():
        if lst:
            day, v, s_ = max(lst, key=lambda t: t[0])     # a parità di giorno vince il sync
            found[w], src[w] = v, s_
    for name, d in (("setup", setup or {}), ("profile", profile or {})):
        for w, k in want.items():
            v = _num(_first(d, (k,)))
            if w not in found and v is not None:
                found[w] = v
                src[w] = name
    return found, src


def _age(profile: dict, on: date) -> int | None:
    raw = _first(profile or {}, ("birth_date", "date_of_birth", "dob"))
    try:
        b = date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None
    return on.year - b.year - ((on.month, on.day) < (b.month, b.day))


def _sex(profile: dict) -> str | None:
    raw = str(_first(profile or {}, ("sex", "biological_sex", "gender")) or "").strip().lower()
    if raw in ("m", "male", "maschio", "uomo"):
        return "M"
    if raw in ("f", "female", "femmina", "donna"):
        return "F"
    return None


def mifflin(weight_kg: float, height_cm: float, age: int, sex: str) -> float:
    return round(10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if sex == "M" else -161), 1)


def needs(setup: dict, profile: dict, on: date, root=None) -> dict | None:
    """Fabbisogno del giorno con la fonte di ogni cifra; None se non c'è niente su cui contare."""
    root = data_root(root)
    body, body_src = _body(root, setup, profile, on)
    w, h = body.get("weight"), body.get("height")
    age, sex = _age(profile, on), _sex(profile)
    factor = _num((setup or {}).get("activity_factor")) or DEFAULT_ACTIVITY_FACTOR
    bmr = mifflin(w, h, age, sex) if None not in (w, h, age, sex) else None

    wear = _wearable_kcal(root, on)
    if wear:
        kcal, kcal_source, kcal_days = wear
        note = WEARABLE_NOTE
    elif bmr is not None:
        kcal, kcal_source, kcal_days = round(bmr * factor, 1), "teorico:mifflin", 0
        note = f"Mifflin-St Jeor 1990 × fattore di attività {factor}"
    else:
        return None
    return {
        "kcal": kcal, "kcal_source": kcal_source, "kcal_days": kcal_days, "kcal_note": note,
        "bmr": bmr, "activity_factor": factor,
        "protein_g": round(w * PROTEIN_G_PER_KG, 1) if w is not None else None,
        "protein_source": PROTEIN_SOURCE,
        "weight_kg": w, "height_cm": h, "age": age, "body_source": body_src,
    }


# --- CLI --------------------------------------------------------------------------------------

def _main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "add" and len(args) == 1:
            out = append_meal(json.loads(args[0]))
        elif cmd == "correct" and len(args) == 2:
            out = correct_meal(args[0], json.loads(args[1]))
        elif cmd == "day" and len(args) == 1:
            out = day_totals(args[0])
        elif cmd == "needs" and len(args) <= 1:
            root = data_root()
            on = date.fromisoformat(args[0]) if args else date.today()
            out = needs(_read_json(_nut_dir() / "setup.json"), _read_json(root / "data" / "profile.json"), on)
        elif cmd == "hunger" and len(args) == 1:
            out = append_hunger(json.loads(args[0]))
        elif cmd == "body" and len(args) == 1:
            out = append_body(json.loads(args[0]))
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except (ValueError, KeyError) as e:      # json.JSONDecodeError è un ValueError
        print(f"meal_log: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
