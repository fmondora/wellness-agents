#!/usr/bin/env python3.12
"""Mobilità del Coach Longevità, deterministica: i player.json del test e delle sedute, lo stato dei risultati.

    mobility.py test 1|2 [--date YYYY-MM-DD]                 test FMS in due parti → daily/<data>.mobility-test-<n>.player.json
    mobility.py session <slug>... [--date] [--title T] [--allow]   seduta breve → daily/<data>.mobility.player.json
    mobility.py ingest <session.json>                        seduta registrata dal bot → data/coach-longevita/mobility.json
    mobility.py record <id=valore>... [--source gowod] [--date]   risultati a mano (es. screenshot GOWOD)
    mobility.py list [--archetype A] [--fms F] [--type T] [--zone Z]   voci proponibili del catalogo

Repo dati: cwd o WELLNESS_DATA. Fonte: knowledge/mobility-catalog.json.

Regole fisse (spec «Mobilità» in specs/longevity.md):
- Test parte 1 «a terra» (ASLR, Shoulder Mobility, Rotary Stability, Trunk Stability Push-up) e parte 2 «in piedi»
  (Deep Squat, Hurdle Step, Inline Lunge, archetipi overhead e front-rack): un blocco `timed` per parte, un esercizio
  per test senza `time_s` («Fatto»), `section: "Test"`. Il validatore del player vuole `time_s`/`duration_s` su un
  timed con un solo esercizio: per questo i test stanno insieme in un blocco per parte e non uno per test.
- Seduta: un blocco `timed`, `time_s` 120 a esercizio. Una voce è «per lato» se la sua dose dice «/lato», «/braccio»,
  «/gamba», «/piede», «/polso»: allora due esercizi (— left, — right), altrimenti uno. Mai voci `described: false`;
  `asthma_caution` e `partner` solo con --allow.
- Punteggio finale di un test = lato peggiore; `dolore` = 0; asimmetria = lati diversi.
- Titoli «Mobilità — …» / «Test di mobilità n/2 — …»: li riconosce workout_fitbit (MOBILITY_TITLES).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CATALOG = HERE.parent / "knowledge" / "mobility-catalog.json"
IMG = HERE.parent / "assets" / "img"
TZ = ZoneInfo(os.environ.get("WELLNESS_TZ", "Europe/Rome"))

# Costante unica: un titolo che comincia così è una seduta di mobilità (non un allenamento).
MOBILITY_TITLES = ("Mobilità", "Test di mobilità")
SESSION_S = 120
RETEST_DAYS = 28
FMS_OPTIONS = ["dolore", "1", "2", "3"]
ARCH_OPTIONS = ["ok", "limitato", "dolore"]
SIDES = {"L": "sinistra", "R": "destra"}
PER_SIDE = re.compile(r"/\s*(lato|braccio|gamba|piede|polso)\b|per lato", re.I)
PARTS = {
    1: {"title": "Test di mobilità 1/2 — a terra", "block": "Test a terra", "equipment": ["Tappetino"],
        "tests": ["aslr", "shoulder-mobility", "rotary-stability", "trunk-stability-pushup"]},
    2: {"title": "Test di mobilità 2/2 — in piedi", "block": "Test in piedi",
        "equipment": ["Bastone o manico di scopa", "Elastico all'altezza della tuberosità tibiale",
                      "Rialzo basso per i talloni"],
        "tests": ["deep-squat", "hurdle-step", "inline-lunge", "arch-overhead", "arch-front-rack"]},
}
# Ordine dei pattern, dal più primitivo (priority_rules del catalogo: punteggio più basso, poi pattern, poi asimmetria)
ORDER = ["shoulder-mobility", "aslr", "rotary-stability", "trunk-stability-pushup",
         "inline-lunge", "hurdle-step", "deep-squat"]
# stop_loading del catalogo, per test: (pattern, regola); gli altri test: il pattern stesso, non caricato
STOP = {
    "shoulder-mobility": ("overhead", "niente overhead pesante"),
    "deep-squat": ("squat", "niente squat caricati"),
    "hurdle-step": ("single-leg", "niente lavoro su una gamba né corsa"),
    "aslr": ("hinge", "niente carichi pesanti"),
}


def is_mobility_title(title: str | None) -> bool:
    return str(title or "").strip().startswith(MOBILITY_TITLES)


def root() -> Path:
    return Path(os.environ.get("WELLNESS_DATA") or Path.cwd())


def daily() -> Path:
    return root() / "data" / "coach-longevita" / "daily"


def state_path() -> Path:
    return root() / "data" / "coach-longevita" / "mobility.json"


def today() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d")


def catalog() -> dict:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def has_fig(slug: str) -> bool:
    return any((IMG / f"{slug}-frame-1.{ext}").exists() for ext in ("svg", "webp"))


# --- validazione ------------------------------------------------------------------

def validate(w: dict) -> list[str]:
    """Validatore del player (hridaya) + workout_guard sul repo dati."""
    from _plugins import import_from
    try:
        wp = import_from("hridaya", "workout_player")
    except ImportError as e:
        return [f"validatore del player non trovato ({e}): installa il plugin hridaya"]
    errs = wp.validate_workout(w)
    if not errs:
        import workout_guard
        errs = workout_guard.check(w, root())
    if not errs and len(w.get("debrief") or []) > 8:
        errs = ["debrief: al massimo 8 domande"]
    return errs


def write_player(w: dict, name: str, day: str) -> Path:
    errs = validate(w)
    if errs:
        raise SystemExit("Seduta non valida:\n  " + "\n  ".join(errs))
    d = daily()
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{day}.{name}.player.json"
    path.write_text(json.dumps(w, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


# --- test -------------------------------------------------------------------------

def _test_entry(c: dict, key: str) -> tuple[dict, list[dict]]:
    """(esercizio, [domande]) per un test FMS o un archetipo (`arch-<slug>`)."""
    if key.startswith("arch-"):
        a = next(x for x in c["archetypes"] if x["slug"] == key[5:])
        ex = {"name": a["slug"].replace("-", " ").title() + " Position Test", "img": key,
              "note": a["test"] + ". Se fa male: dolore."}
        return ex, [{"id": key, "q": f"{a['slug'].replace('-', ' ').title()}: com'è?", "options": ARCH_OPTIONS}]
    t = next(x for x in c["screen"]["tests"] if x["slug"] == key)
    note = f"{t['self_check']}. Occhio: {t['lowers_score']}."
    if t["per_side"]:
        note += " Fai entrambi i lati."
    if t.get("clearing"):
        note += f" Clearing: {t['clearing']}."
    note += " Nel dubbio, il punteggio più basso."
    ex = {"name": t["name"], "img": "fms-" + key, "note": note}
    if t["per_side"]:
        qs = [{"id": f"{key}-{s}", "q": f"{t['name']}, lato {SIDES[s]}: punteggio?", "options": FMS_OPTIONS}
              for s in ("L", "R")]
    else:
        qs = [{"id": key, "q": f"{t['name']}: punteggio?", "options": FMS_OPTIONS}]
    return ex, qs


def build_test(n: int, day: str) -> dict:
    c = catalog()
    part = PARTS[n]
    exs, debrief = [], []
    for key in part["tests"]:
        ex, qs = _test_entry(c, key)
        exs.append(ex)
        debrief += qs
    return {"v": 1, "date": day, "title": part["title"],
            "blocks": [{"type": "timed", "name": part["block"], "section": "Test", "equipment": part["equipment"],
                        "exercises": exs}],
            "debrief": debrief}


# --- seduta -----------------------------------------------------------------------

def eligible(e: dict, allow: bool = False) -> bool:
    return bool(e.get("described")) and (allow or not (e.get("asthma_caution") or e.get("partner")))


def is_per_side(e: dict) -> bool:
    return bool(PER_SIDE.search(e.get("dose") or ""))


def build_session(slugs: list[str], day: str, title: str | None = None, allow: bool = False) -> dict:
    by = {e["slug"]: e for e in catalog()["exercises"]}
    errs = []
    for s in slugs:
        e = by.get(s)
        if e is None:
            errs.append(f"{s}: non è nel catalogo")
        elif not e["described"]:
            errs.append(f"{s}: voce non descritta, non si propone")
        elif not eligible(e, allow):
            errs.append(f"{s}: " + ("asthma_caution" if e["asthma_caution"] else "partner") + " (--allow per forzare)")
    if errs or not slugs:
        raise SystemExit("Voci rifiutate:\n  " + "\n  ".join(errs or ["nessuna voce"]))
    exs, gear = [], []
    for s in slugs:
        e = by[s]
        note = e["how"] + (f" Attenzione: {e['cautions']}." if e.get("cautions") else "")
        sides = [" — left", " — right"] if is_per_side(e) else [""]
        for sfx in sides:
            x = {"name": e["name"] + sfx, "time_s": SESSION_S, "note": note}
            if has_fig(s):
                x["img"] = s
            exs.append(x)
        if e["equipment"].lower() not in ("nessuno", "none", "") and e["equipment"] not in gear:
            gear.append(e["equipment"])
    minutes = round(len(exs) * SESSION_S / 60)
    block = {"type": "timed", "name": "Mobilità", "section": "Mobilità", "exercises": exs}
    if gear:
        block["equipment"] = gear
    return {"v": 1, "date": day, "title": title or f"Mobilità — {len(slugs)} voci, {minutes}′",
            "blocks": [block],
            "debrief": [{"id": "sciolto", "q": "Ti senti più sciolto?", "options": ["meno", "uguale", "più"]},
                        {"id": "dolore", "q": "Hai sentito dolore?", "options": ["no", "sì"]}]}


# --- stato ------------------------------------------------------------------------

def empty_state() -> dict:
    return {"tests": [], "limits": {"score_1": [], "asymmetric": [], "pain": [], "archetypes_limited": []},
            "priority": [], "stop_loading": [], "routine": {}, "next_retest": None}


def load_state() -> dict:
    p = state_path()
    if not p.exists():
        return empty_state()
    return {**empty_state(), **json.loads(p.read_text(encoding="utf-8"))}


def parse_score(v: str) -> int:
    v = str(v).strip().lower()
    if v in ("dolore", "0"):
        return 0
    if v in ("1", "2", "3"):
        return int(v)
    raise ValueError(f"punteggio non valido: {v!r}")


def apply_answers(state: dict, day: str, source: str, answers: dict[str, str]) -> list[str]:
    """Mette le risposte (id → valore) nel test del giorno e fonte (se c'è, le unisce). Torna gli id usati."""
    c = catalog()
    tests = {t["slug"]: t for t in c["screen"]["tests"]}
    archs = {a["slug"] for a in c["archetypes"]}
    entry = next((t for t in state["tests"] if t["date"] == day and t["source"] == source), None)
    if entry is None:
        entry = {"date": day, "source": source, "scores": {}, "archetypes": {}}
        state["tests"].append(entry)
    used = []
    for k, v in answers.items():
        if k.startswith("arch-") and k[5:] in archs:
            val = str(v).strip().lower()
            if val not in ARCH_OPTIONS:
                raise ValueError(f"{k}: {v!r} non tra {ARCH_OPTIONS}")
            entry["archetypes"][k[5:]] = val
            used.append(k)
            continue
        m = re.fullmatch(r"(.+)-([LR])", k)
        if m and m[1] in tests and tests[m[1]]["per_side"]:
            entry["scores"].setdefault(m[1], {})[m[2]] = parse_score(v)
            used.append(k)
        elif k in tests and not tests[k]["per_side"]:
            entry["scores"].setdefault(k, {})["score"] = parse_score(v)
            used.append(k)
    for sc in entry["scores"].values():
        vals = [sc[s] for s in ("L", "R") if s in sc] or [sc.get("score")]
        sc["final"] = min(v for v in vals if v is not None)
        if "L" in sc and "R" in sc:
            sc["asymmetric"] = sc["L"] != sc["R"]
        sc.pop("score", None)
    state["tests"].sort(key=lambda t: (t["date"], t["source"]))
    return used


def derive(state: dict) -> None:
    """limits, priority, stop_loading, next_retest dall'ultimo risultato di ogni test (il più recente vince)."""
    latest: dict[str, dict] = {}
    arch: dict[str, str] = {}
    for t in state["tests"]:
        latest.update(t["scores"])
        arch.update(t["archetypes"])
    pain = [k for k, s in latest.items() if s["final"] == 0] + [f"arch-{k}" for k, v in arch.items() if v == "dolore"]
    one = [k for k, s in latest.items() if s["final"] == 1]
    asym = [k for k, s in latest.items() if s.get("asymmetric") and s["final"] >= 1]
    limited = [f"arch-{k}" for k, v in arch.items() if v == "limitato"]
    state["limits"] = {"score_1": one, "asymmetric": asym, "pain": pain, "archetypes_limited": limited}
    # priorità: punteggio più basso, poi pattern più primitivo, poi asimmetria; il dolore va al medico
    prob = [k for k in latest if k in one or k in asym]
    prob.sort(key=lambda k: (latest[k]["final"], ORDER.index(k) if k in ORDER else 99, not latest[k].get("asymmetric")))
    state["priority"] = prob + limited
    stop = []
    for k, s in latest.items():
        why = "dolore" if s["final"] == 0 else "1" if s["final"] == 1 else "asimmetria" if s.get("asymmetric") else None
        if why:
            pat, rule = STOP.get(k, (k, "pattern non caricato finché è 1 o asimmetrico"))
            stop.append({"test": k, "pattern": pat, "rule": rule + (" (dolore: al medico)" if why == "dolore" else ""),
                         "why": why})
    for k, v in arch.items():
        if v == "dolore":
            stop.append({"test": f"arch-{k}", "pattern": k, "rule": "dolore: pattern non allenato, al medico",
                         "why": "dolore"})
    state["stop_loading"] = stop
    state["next_retest"] = ((date.fromisoformat(max(t["date"] for t in state["tests"]))
                             + timedelta(days=RETEST_DAYS)).isoformat() if state["tests"] else None)


def save_state(state: dict) -> Path:
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def ingest(session_path: Path) -> str:
    s = json.loads(session_path.read_text(encoding="utf-8"))
    title = s.get("title")
    if not is_mobility_title(title):
        raise SystemExit(f"{session_path.name}: «{title}» non è una seduta di mobilità")
    answers = (s.get("debrief") or {}).get("answers") or {}
    if not answers:
        raise SystemExit("Nessuna risposta nel debrief: niente da registrare")
    day = s.get("workout_date") or str(s["started_at"])[:10]
    state = load_state()
    if str(title).startswith("Test di mobilità"):
        used = apply_answers(state, day, "fms-self", answers)
        if not used:
            raise SystemExit("Nessuna risposta riconosciuta (id del test)")
        msg = f"Test del {day}: {len(used)} risposte registrate"
    else:
        state["routine"] = {**state.get("routine", {}), "last_debrief": {"date": day, **answers}}
        msg = f"Seduta del {day}: debrief registrato"
        if answers.get("dolore") == "sì":
            msg += " — DOLORE segnalato: il tuo medico può confermare, niente forzature su quelle voci"
    derive(state)
    save_state(state)
    return msg


# --- cli --------------------------------------------------------------------------

def cmd_list(a) -> int:
    for e in catalog()["exercises"]:
        if not eligible(e):
            continue
        if a.archetype and a.archetype not in e["archetypes"]:
            continue
        if a.fms and a.fms not in e["fms"]:
            continue
        if a.type and not set(a.type) & set(e["type"]):
            continue
        if a.zone and e["zone"] != a.zone:
            continue
        print(f"{e['slug']} | {e['equipment']} | {','.join(e['type'])} | {e['dose']}"
              + (" | per lato" if is_per_side(e) else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("test")
    p.add_argument("n", type=int, choices=[1, 2])
    p.add_argument("--date", default=None)
    p = sub.add_parser("session")
    p.add_argument("slugs", nargs="+")
    p.add_argument("--date", default=None)
    p.add_argument("--title")
    p.add_argument("--allow", action="store_true", help="ammetti voci con asthma_caution o partner")
    p = sub.add_parser("ingest")
    p.add_argument("session_json")
    p = sub.add_parser("record")
    p.add_argument("pairs", nargs="+", metavar="id=valore")
    p.add_argument("--source", default="gowod", choices=["gowod", "fms-self"])
    p.add_argument("--date", default=None)
    p = sub.add_parser("list")
    p.add_argument("--archetype")
    p.add_argument("--fms")
    p.add_argument("--type", action="append")
    p.add_argument("--zone")
    a = ap.parse_args()
    day = getattr(a, "date", None) or today()
    if a.cmd == "test":
        path = write_player(build_test(a.n, day), f"mobility-test-{a.n}", day)
    elif a.cmd == "session":
        path = write_player(build_session(a.slugs, day, a.title, a.allow), "mobility", day)
        state = load_state()
        state["routine"] = {**state.get("routine", {}), "date": day, "slugs": a.slugs}
        save_state(state)
    elif a.cmd == "ingest":
        print(ingest(Path(a.session_json)))
        return 0
    elif a.cmd == "record":
        answers = dict(x.split("=", 1) for x in a.pairs)
        state = load_state()
        used = apply_answers(state, day, a.source, answers)
        if not used:
            raise SystemExit("Nessun id riconosciuto")
        derive(state)
        save_state(state)
        print(f"{len(used)} risultati registrati ({a.source}, {day})")
        return 0
    else:
        return cmd_list(a)
    print(path.relative_to(root()) if path.is_relative_to(root()) else path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
