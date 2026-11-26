"""Incroci cibo↔sonno, ↔seduta, ↔fame: n e incertezza sempre dichiarati, etichette prudenti."""
import json
from datetime import date

import crossings as cx
import meal_log as ml
from conftest import write_log

ON = date(2026, 11, 26)
CFG = {"n_min_trend": 7, "n_min_pattern": 21, "rho_min": 0.3}


def dinner(day, hhmm="19:30", kcal_per100=100, grams=500):
    ml.append_meal({"at": f"{day}T{hhmm}", "type": "cena", "photo": None,
                    "items": [{"name": "minestra", "grams": grams,
                               "per100": {"kcal": kcal_per100, "protein_g": 4, "carb_g": 12, "fat_g": 3},
                               "source": "test", "confidence": 0.5}]})


def night(root, morning, deep=60, hrv=45.0):
    write_log(root, morning, {"sleep": [{"start": "22:30", "end": "06:30", "minutes_asleep": 420,
                                         "stages": [{"type": "LIGHT", "minutes": 250},
                                                    {"type": "DEEP", "minutes": deep}]}],
                              "hrv_rmssd": hrv})


def test_spearman_monotono_rho_1():
    pairs = [(x, x ** 3) for x in range(1, 10)]
    assert cx.spearman(pairs) == 1.0
    assert cx.spearman([(x, -x) for x in range(5)]) == -1.0
    assert cx.spearman([(1, 2), (2, 2), (3, 2)]) is None          # y costante: non calcolabile
    assert cx.crossing(pairs, CFG)["rho"] == 1.0


def test_label_insufficiente_sotto_7():
    c = cx.crossing([(x, x) for x in range(6)], CFG)
    assert c["n"] == 6 and c["label"] == "insufficiente"


def test_label_tendenza_tra_7_e_20():
    for n in (7, 20):
        c = cx.crossing([(x, x) for x in range(n)], CFG)
        assert c["label"] == "tendenza da osservare", n
        lo, hi = c["ci95"]
        assert lo < c["rho"] or c["rho"] == 1.0
    # la tendenza dichiara la sua incertezza: con n piccolo l'intervallo è largo
    c = cx.crossing([(1, 2), (2, 1), (3, 4), (4, 3), (5, 6), (6, 5), (7, 8), (8, 7)], CFG)
    assert c["label"] == "tendenza da osservare"
    assert c["ci95"][1] - c["ci95"][0] > 0.4


def test_pattern_richiede_rho_0_3():
    strong = [(x, x + (1 if x % 2 else -1)) for x in range(30)]
    assert cx.crossing(strong, CFG)["label"] == "pattern"
    weak = [(x, (x * 7) % 11) for x in range(30)]
    c = cx.crossing(weak, CFG)
    assert abs(c["rho"]) < 0.3 and c["label"] == "nessun pattern"


def test_build_salta_giorni_senza_sonno(data):
    for i in range(10):
        day = f"2026-11-{10 + i:02d}"
        dinner(day, hhmm=f"{19 + i % 3}:00", kcal_per100=80 + 10 * i)
        if i not in (3, 7):                             # due notti senza dati
            night(data, f"2026-11-{11 + i:02d}", deep=40 + 3 * i, hrv=40.0 + i)
    write_log(data, "2026-11-14", {"steps": 1000})      # c'è il log ma senza sonno (notte del 13)
    out = cx.build(days=56, on=ON)
    got = json.loads((data / "data" / "nutritionist" / "crossings.json").read_text(encoding="utf-8"))
    assert got == out
    c = out["crossings"]["cena_kcal↔deep"]
    assert c["n"] == 8
    assert {p[0] for p in c["pairs"]}.isdisjoint({"2026-11-13", "2026-11-17"})
    assert c["rho"] == 1.0 and c["label"] == "tendenza da osservare"
    assert out["crossings"]["cena_ora↔deep"]["n"] == 8
    assert out["crossings"]["cena_kcal↔hrv_mattino"]["n"] == 8
    assert out["thresholds"]["n_min_trend"] == 7


def test_correzione_del_pasto_usata_negli_incroci(data):
    dinner("2026-11-20", grams=500)
    first = ml.latest_meals()[0]
    ml.correct_meal(first["id"], [{"name": "minestra", "grams": 200,
                                   "per100": {"kcal": 100, "protein_g": 4, "carb_g": 12, "fat_g": 3},
                                   "source": "test", "confidence": 0.9}])
    night(data, "2026-11-21")
    c = cx.build(on=ON)["crossings"]["cena_kcal↔deep"]
    assert c["pairs"] == [["2026-11-20", 200.0, 60]]


def test_meditazione_e_fame_di_testa(data):
    med = data / "data" / "insights"
    med.mkdir(parents=True)
    rows = [{"id": f"m{i}", "date": f"2026-11-{10 + i:02d}", "declared": {"duration_min": 10 * i}} for i in range(8)]
    (med / "meditations.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    for i in range(8):
        ml.append_hunger({"at": f"2026-11-{10 + i:02d}T17:00", "moment": "pomeriggio",
                          "intensity": 8 - i, "kind": "testa"})
    ml.append_hunger({"at": "2026-11-18T17:00", "moment": "pomeriggio", "intensity": 5, "kind": "stomaco"})
    c = cx.build(on=ON)["crossings"]["meditazione↔fame_testa"]
    assert c["n"] == 9                     # il 18: nessuna meditazione (0′), fame di testa 0
    assert c["rho"] < 0


def test_build_metrica_seduta_assente_con_reason(data):
    coach = data / "data" / "coach-longevita"
    coach.mkdir(parents=True)
    (coach / "session_log.jsonl").write_text(json.dumps(
        {"date": "2026-11-20", "run_type": "debrief", "note": "Deadlift tutto touch and go"}) + "\n", encoding="utf-8")
    out = cx.build(on=ON)
    assert "pre_seduta_kcal↔seduta" not in out["crossings"]
    assert "rpe" in out["missing"]["pre_seduta_kcal↔seduta"]
    # senza file del coach: assente lo stesso, con la sua ragione
    (coach / "session_log.jsonl").unlink()
    assert "session_log.jsonl" in cx.build(on=ON)["missing"]["pre_seduta_kcal↔seduta"]


def test_build_metrica_seduta_presente(data):
    coach = data / "data" / "coach-longevita"
    coach.mkdir(parents=True)
    rows = []
    for i in range(3):
        day = f"2026-11-{17 + i:02d}"
        ml.append_meal({"at": f"{day}T07:00", "type": "colazione", "photo": None,
                        "items": [{"name": "pane", "grams": 50 + 50 * i,
                                   "per100": {"kcal": 250, "protein_g": 8, "carb_g": 50, "fat_g": 2},
                                   "source": "test", "confidence": 0.7}]})
        ml.append_meal({"at": f"{day}T13:00", "type": "pranzo", "photo": None,      # dopo: non conta
                        "items": [{"name": "riso", "grams": 300,
                                   "per100": {"kcal": 130, "protein_g": 3, "carb_g": 28, "fat_g": 0.3},
                                   "source": "test", "confidence": 0.7}]})
        rows.append({"date": day, "run_type": "debrief", "start": "09:30", "rpe": 5 + i})
    rows.append({"date": "2026-11-20", "run_type": "debrief", "rpe": 9})            # senza ora: saltata
    (coach / "session_log.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    c = cx.build(on=ON)["crossings"]["pre_seduta_kcal↔seduta"]
    assert c["pairs"] == [["2026-11-17", 125.0, 5], ["2026-11-18", 250.0, 6], ["2026-11-19", 375.0, 7]]
    assert c["label"] == "insufficiente"


def test_config_del_plugin():
    cfg = cx.load_config()
    assert (cfg["n_min_trend"], cfg["n_min_pattern"], cfg["rho_min"]) == (7, 21, 0.3)


def test_fame_di_testa_in_salita(data):
    # base: 21 giorni prima, 12 risposte di cui 3 «testa» (25%); ultimi 7: 6 risposte, 4 «testa» (67%)
    base = [f"2026-10-{d:02d}" for d in (30, 31)] + [f"2026-11-{d:02d}" for d in range(1, 11)]
    for i, d in enumerate(base):
        ml.append_hunger({"at": f"{d}T17:00", "moment": "pomeriggio", "intensity": 6,
                          "kind": "testa" if i % 4 == 0 else "stomaco"})
    for i, d in enumerate(("2026-11-20", "2026-11-21", "2026-11-22", "2026-11-23", "2026-11-24", "2026-11-25")):
        ml.append_hunger({"at": f"{d}T17:00", "moment": "pomeriggio", "intensity": 7,
                          "kind": "stomaco" if i in (1, 3) else "testa"})
    h = cx.build(on=ON)["head_hunger"]
    assert (h["count_recent"], h["count_base"], h["answers_base"]) == (4, 3, 12)
    assert h["rising"] is True


def test_fame_di_testa_senza_base_non_sale(data):
    # prime settimane: il sondaggio prima non c'era, la base è vuota
    for d in ("2026-11-21", "2026-11-23", "2026-11-25"):
        ml.append_hunger({"at": f"{d}T17:00", "moment": "pomeriggio", "intensity": 8, "kind": "testa"})
    assert cx.build(on=ON)["head_hunger"]["rising"] is False


def test_pattern_vuole_intervallo_lontano_da_zero():
    c = cx.crossing([(float(i), float(i)) for i in range(21)], CFG)
    assert c["label"] == "pattern"
    # n=21, rho ≈ 0.33: IC95 passa per lo zero → resta una tendenza
    import random
    rnd = random.Random(7)
    for _ in range(500):
        pairs = [(float(i), i * 0.3 + rnd.gauss(0, 6)) for i in range(21)]
        r = cx.spearman(pairs)
        if 0.3 <= r <= 0.36:
            break
    assert 0.3 <= r <= 0.36
    assert cx.crossing(pairs, CFG)["label"] == "tendenza da osservare"


def test_fame_di_testa_poche_risposte_non_sale(data):
    for d in ("2026-11-24", "2026-11-25"):
        ml.append_hunger({"at": f"{d}T17:00", "moment": "pomeriggio", "intensity": 9, "kind": "testa"})
    h = cx.build(on=ON)["head_hunger"]
    assert h["count_recent"] == 2 and h["rising"] is False      # sotto min_count: nessun segnale
