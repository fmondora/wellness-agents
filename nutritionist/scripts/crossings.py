#!/usr/bin/env python3.12
"""Incroci del Cuoco: cibo↔sonno, ↔HRV, ↔seduta, meditazione↔fame di testa.

Legge (repo dati, WELLNESS_DATA o cwd):
  data/nutritionist/meals.jsonl        ultima versione di ogni pasto (meal_log.latest_meals)
  data/logs/<D+1>.json → fitbit        la notte dopo la cena del giorno D: sleep[0] DEEP, hrv_rmssd
  data/insights/meditations.jsonl      minuti di meditazione dichiarati per giorno
  data/nutritionist/hunger.jsonl       fame di testa (intensità media delle risposte «testa»)
  data/coach-longevita/session_log.jsonl  metrica numerica della seduta (config: session_metric)
Scrive solo data/nutritionist/crossings.json. Soglie in ../config/crossings.json.
Accanto agli incroci, `head_hunger`: la fame di testa è in salita? (segnale per Hṛdaya, mai a caldo)

Ogni incrocio dichiara n, rho di Spearman, intervallo al 95% e un'etichetta prudente:
  insufficiente (n < n_min_trend) · tendenza da osservare (n < n_min_pattern)
  · pattern (|rho| ≥ rho_min) · nessun pattern. Mai un verdetto: sono letture da raccontare in review.

Uso: python3.12 crossings.py [giorni=56]
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import meal_log as ml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "crossings.json"


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- statistica (stdlib) ----------------------------------------------------------------------

def _ranks(xs: list[float]) -> list[float]:
    """Ranghi con i pareggi alla media."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(pairs: list[tuple[float, float]]) -> float | None:
    """rho di Spearman = Pearson sui ranghi; None se n < 3 o una delle due è costante."""
    if len(pairs) < 3:
        return None
    rx, ry = _ranks([p[0] for p in pairs]), _ranks([p[1] for p in pairs])
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return round(sxy / math.sqrt(sxx * syy), 3)


def ci95(rho: float | None, n: int) -> list[float] | None:
    """Intervallo al 95% con la z di Fisher e var = 1.06/(n−3) per Spearman
    (Fieller, Hartley & Pearson, Biometrika 1957). None se n ≤ 3."""
    if rho is None or n <= 3:
        return None
    z = math.atanh(max(-0.9999, min(0.9999, rho)))
    se = math.sqrt(1.06 / (n - 3))
    return [round(math.tanh(z - 1.96 * se), 2), round(math.tanh(z + 1.96 * se), 2)]


def _excludes_zero(ci) -> bool:
    """Un pattern vuole l'intervallo tutto da una parte dello zero, non solo |rho| grande."""
    if not ci:
        return False
    lo, hi = (ci[0], ci[1]) if isinstance(ci, (list, tuple)) else (ci.get("lo"), ci.get("hi"))
    return lo is not None and hi is not None and (lo > 0 or hi < 0)


def crossing(pairs: list[tuple[float, float]], cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    n = len(pairs)
    rho = spearman(pairs)
    if n < cfg["n_min_trend"]:
        label = "insufficiente"
    elif rho is None:
        label = "non calcolabile"
    elif n < cfg["n_min_pattern"]:
        label = "tendenza da osservare"
    elif abs(rho) >= cfg["rho_min"] and _excludes_zero(ci95(rho, n)):
        label = "pattern"
    elif abs(rho) >= cfg["rho_min"]:
        label = "tendenza da osservare"       # effetto medio ma intervallo che passa per lo zero
    else:
        label = "nessun pattern"
    return {"n": n, "rho": rho, "ci95": ci95(rho, n), "label": label}


# --- letture ----------------------------------------------------------------------------------

def _night_after(root: Path, day: str) -> dict | None:
    """La notte che segue il giorno D sta nel log di D+1 (il sync attribuisce la notte al risveglio)."""
    nxt = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    fb = ml._read_json(root / "data" / "logs" / f"{nxt}.json").get("fitbit") or {}
    sleep = fb.get("sleep") or []
    deep = None
    blocks = [b for b in sleep if isinstance(b, dict)]
    if blocks:
        night = max(blocks, key=lambda b: ml._num(b.get("minutes_asleep")) or ml._num(b.get("duration_min")) or 0)
        deep = next((s.get("minutes") for s in night.get("stages") or []
                     if isinstance(s, dict) and s.get("type") == "DEEP"), None)
    return {"deep": ml._num(deep), "hrv": ml._num(fb.get("hrv_rmssd"))}


def _hours(at: str) -> float:
    t = datetime.fromisoformat(at)
    return round(t.hour + t.minute / 60, 2)


def _dinners(meals: list[dict], days: set[str]) -> dict[str, dict]:
    """Per giorno: ora dell'ultima cena e kcal di tutte le cene."""
    out: dict[str, dict] = {}
    for m in sorted(meals, key=lambda m: m.get("at", "")):
        d = str(m.get("at", ""))[:10]
        if m.get("type") != "cena" or d not in days:
            continue
        cur = out.setdefault(d, {"kcal": 0.0})
        cur["kcal"] = round(cur["kcal"] + (m.get("totals") or {}).get("kcal", 0), 1)
        cur["hour"] = _hours(m["at"])
    return out


def _sleep_crossings(root: Path, meals: list[dict], days: set[str], cfg: dict) -> dict:
    pairs = defaultdict(list)
    for d, c in sorted(_dinners(meals, days).items()):
        night = _night_after(root, d)
        if night["deep"] is not None:
            pairs["cena_ora↔deep"].append([d, c["hour"], night["deep"]])
            pairs["cena_kcal↔deep"].append([d, c["kcal"], night["deep"]])
        if night["hrv"] is not None:
            pairs["cena_kcal↔hrv_mattino"].append([d, c["kcal"], night["hrv"]])
    return {k: pairs.get(k, []) for k in ("cena_ora↔deep", "cena_kcal↔deep", "cena_kcal↔hrv_mattino")}


def _meditation_hunger(root: Path, days: set[str]):
    med_file = root / "data" / "insights" / "meditations.jsonl"
    if not med_file.exists():
        return None, "manca data/insights/meditations.jsonl"
    minutes = defaultdict(float)
    for r in ml._read_jsonl(med_file):
        v = ml._num((r.get("declared") or {}).get("duration_min"))
        if v is not None and r.get("date") in days:
            minutes[r["date"]] += v
    answers = defaultdict(list)
    for r in ml._read_jsonl(ml._nut_dir(root) / "hunger.jsonl"):
        d = str(r.get("at", ""))[:10]
        if d in days:
            answers[d].append(r)
    if not answers:
        return [], None
    pairs = []
    for d in sorted(answers):
        head = [ml._num(r.get("intensity")) for r in answers[d] if r.get("kind") == "testa"]
        head = [v for v in head if v is not None]
        pairs.append([d, minutes.get(d, 0.0), round(sum(head) / len(head), 1) if head else 0.0])
    return pairs, None


def _session_pairs(root: Path, meals: list[dict], days: set[str], cfg: dict):
    log = root / "data" / "coach-longevita" / "session_log.jsonl"
    metric = cfg.get("session_metric", "rpe")
    if not log.exists():
        return None, "manca data/coach-longevita/session_log.jsonl"
    rows = [r for r in ml._read_jsonl(log)
            if r.get("run_type") in cfg.get("session_run_types", ["debrief"]) and ml._num(r.get(metric)) is not None]
    if not rows:
        return None, (f"session_log.jsonl non ha una metrica numerica della seduta ({metric}) "
                      f"nelle righe {', '.join(cfg.get('session_run_types', ['debrief']))}")
    window = timedelta(hours=cfg.get("pre_session_window_h", 4))
    pairs = []
    for r in rows:
        d = str(r.get("date", ""))
        start = r.get("start") or r.get("started_at")
        if d not in days or not start:
            continue
        try:
            t0 = (datetime.fromisoformat(f"{d}T{start}") if len(str(start)) <= 5
                  else datetime.fromisoformat(str(start)).replace(tzinfo=None))
        except ValueError:
            continue
        kcal = sum((m.get("totals") or {}).get("kcal", 0) for m in meals
                   if t0 - window <= datetime.fromisoformat(m["at"]).replace(tzinfo=None) < t0)
        pairs.append([d, round(kcal, 1), ml._num(r[metric])])
    return sorted(pairs), None


def head_hunger(root: Path, on: date, cfg: dict) -> dict:
    """Fame di testa in salita: la QUOTA di risposte «testa» negli ultimi giorni contro quella delle
    settimane prima. Senza una base vera (abbastanza risposte prima) non c'è segnale: nelle prime
    settimane la base è vuota perché il sondaggio non c'era, non perché la fame di testa fosse bassa."""
    hc = {"recent_days": 7, "base_days": 21, "min_count": 3, "base_min_answers": 10,
          **cfg.get("head_hunger", {})}
    recent_from = (on - timedelta(days=hc["recent_days"])).isoformat()
    base_from = (on - timedelta(days=hc["recent_days"] + hc["base_days"])).isoformat()
    recent = base = recent_all = base_all = 0
    for r in ml._read_jsonl(ml._nut_dir(root) / "hunger.jsonl"):
        d = str(r.get("at", ""))[:10]
        if d >= on.isoformat() or d < base_from:
            continue
        head = r.get("kind") == "testa"
        if d >= recent_from:
            recent_all += 1
            recent += head
        else:
            base_all += 1
            base += head
    rising = False
    if recent >= hc["min_count"] and base_all >= hc["base_min_answers"] and recent_all:
        rising = recent / recent_all > base / base_all
    return {"recent_days": hc["recent_days"], "base_days": hc["base_days"],
            "count_recent": recent, "count_base": base, "answers_recent": recent_all,
            "answers_base": base_all, "rising": rising}


# --- build ------------------------------------------------------------------------------------

def build(days: int = 56, on: date | None = None, root=None) -> dict:
    root = ml.data_root(root)
    on = on or date.today()
    cfg = load_config()
    span = {(on - timedelta(days=k)).isoformat() for k in range(1, days + 1)}
    meals = ml.latest_meals(root)

    named: dict[str, list] = dict(_sleep_crossings(root, meals, span, cfg))
    missing: dict[str, str] = {}
    for name, (pairs, reason) in (("meditazione↔fame_testa", _meditation_hunger(root, span)),
                                  ("pre_seduta_kcal↔seduta", _session_pairs(root, meals, span, cfg))):
        if pairs is None:
            missing[name] = reason
        else:
            named[name] = pairs

    out = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "window": {"from": min(span), "to": max(span), "days": days},
        "thresholds": {k: cfg[k] for k in ("n_min_trend", "n_min_pattern", "rho_min")},
        "method": "Spearman; IC 95% con z di Fisher, var 1.06/(n−3) (Fieller, Hartley & Pearson 1957)",
        "crossings": {name: {**crossing([(p[1], p[2]) for p in pairs], cfg), "pairs": pairs}
                      for name, pairs in named.items()},
        "missing": missing,
        "head_hunger": head_hunger(root, on, cfg),
    }
    dest = ml._nut_dir(root) / "crossings.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 56
    res = build(days=n)
    for name, c in res["crossings"].items():
        print(f"{name}: n={c['n']} rho={c['rho']} ci95={c['ci95']} → {c['label']}")
    for name, why in res["missing"].items():
        print(f"{name}: assente — {why}")
    h = res["head_hunger"]
    print(f"fame di testa: {h['count_recent']} negli ultimi {h['recent_days']} giorni, "
          f"{h['count_base']} nei {h['base_days']} prima → {'in salita' if h['rising'] else 'nessun segnale'}")
