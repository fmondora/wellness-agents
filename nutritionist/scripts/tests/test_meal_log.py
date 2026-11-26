"""Diario dei pasti e fabbisogno: stime dichiarate, append-only, fonte per ogni cifra."""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

import meal_log as ml
from conftest import full_day, write_log

SCRIPT = Path(__file__).resolve().parents[1] / "meal_log.py"
# persona di fantasia: 46 anni il 2026-11-26 → Mifflin (80 kg, 180 cm, M) = 1700.0
PROFILE = {"identity": {"date_of_birth": "1980-01-15", "biological_sex": "M"}}
ON = date(2026, 11, 26)


def item(name="pizzoccheri", grams=150, kcal=130, protein=5.0, carb=20.0, fat=4.0, conf=0.6):
    return {"name": name, "grams": grams,
            "per100": {"kcal": kcal, "protein_g": protein, "carb_g": carb, "fat_g": fat},
            "source": "USDA FDC (esempio di test)", "confidence": conf}


def meal(**over):
    m = {"at": "2026-11-26T19:30", "type": "cena", "photo": "data/nutritionist/photos/2026-11-26/1.jpg",
         "items": [item()]}
    m.update(over)
    return m


def lines(root, name):
    p = root / "data" / "nutritionist" / name
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


# --- diario ---------------------------------------------------------------------------------

def test_item_nutrients():
    assert ml.item_nutrients(item(grams=150, kcal=130)) == {
        "kcal": 195.0, "protein_g": 7.5, "carb_g": 30.0, "fat_g": 6.0}


def test_append_meal_scrive_e_calcola(data):
    row = ml.append_meal(meal(items=[item(grams=200, kcal=100, conf=0.8),
                                     item(name="olio", grams=10, kcal=884, protein=0, carb=0, fat=100, conf=0.2)]))
    assert row["id"]
    assert row["totals"] == {"kcal": 288.4, "protein_g": 10.0, "carb_g": 40.0, "fat_g": 18.0}
    # media pesata sulle kcal: (0.8·200 + 0.2·88.4) / 288.4
    assert row["confidence"] == 0.62
    assert lines(data, "meals.jsonl") == [row]


def test_append_meal_rifiuta_grammi_zero(data):
    with pytest.raises(ValueError):
        ml.append_meal(meal(items=[item(grams=0)]))
    with pytest.raises(ValueError):
        ml.append_meal(meal(items=[item(conf=1.2)]))
    with pytest.raises(ValueError):
        ml.append_meal(meal(type="merenda"))
    assert not (data / "data" / "nutritionist" / "meals.jsonl").exists()


def test_pasto_senza_foto_valido(data):
    row = ml.append_meal(meal(photo=None, type="pranzo"))
    assert row["photo"] is None and row["totals"]["kcal"] == 195.0


def test_correzione_vince_nel_totale_del_giorno(data):
    first = ml.append_meal(meal())
    ml.append_meal(meal(at="2026-11-26T08:00", type="colazione", items=[item(grams=100, kcal=100)]))
    fixed = ml.correct_meal(first["id"], [item(grams=300, kcal=130)])
    assert fixed["corrects"] == first["id"] and fixed["id"] != first["id"]
    assert fixed["type"] == "cena" and fixed["at"] == first["at"]
    assert len(lines(data, "meals.jsonl")) == 3          # append-only
    tot = ml.day_totals("2026-11-26")
    assert tot["meals"] == 2
    assert tot["kcal"] == 390.0 + 100.0
    # una correzione della correzione vince ancora
    ml.correct_meal(fixed["id"], [item(grams=100, kcal=130)])
    assert ml.day_totals("2026-11-26")["kcal"] == 130.0 + 100.0
    assert ml.day_totals("2026-11-25")["meals"] == 0


def test_correzione_di_un_pasto_che_non_esiste(data):
    with pytest.raises(KeyError):
        ml.correct_meal("nessuno", [item()])


# --- fabbisogno -----------------------------------------------------------------------------

def test_needs_proteine_1_6_g_kg(data):
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["protein_g"] == 128.0
    assert "Morton 2018" in n["protein_source"]


def test_needs_kcal_da_wearable_mediana_7_giorni(data):
    totals = [2900, 3000, 3100, 3150, 2800, 3200, 3050]
    for i, t in enumerate(totals):
        write_log(data, f"2026-11-{19 + i:02d}", full_day(t))
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["kcal"] == 3050
    assert n["kcal_source"] == "wearable:fitbit"
    assert n["kcal_days"] == 7
    assert n["bmr"] == 1700.0                    # il teorico c'è lo stesso, come confronto


def test_needs_ignora_il_giorno_in_corso(data):
    for i in range(7):
        write_log(data, f"2026-11-{19 + i:02d}", full_day(2800))
    write_log(data, "2026-11-26", full_day(900))          # oggi: parziale, non conta
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["kcal"] == 2800 and n["kcal_days"] == 7


def test_needs_salta_giorni_indossati_a_meta(data):
    for i in range(6):
        write_log(data, f"2026-11-{19 + i:02d}", full_day(2800))
    half = full_day(640)
    half["heart_rate_hourly"] = half["heart_rate_hourly"][:8]
    write_log(data, "2026-11-25", half)
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["kcal"] == 2800 and n["kcal_days"] == 6


def test_needs_wearable_con_meno_di_4_giorni_passa_al_teorico(data):
    for i in range(3):
        write_log(data, f"2026-11-{23 + i:02d}", full_day(3000))
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["kcal_source"] == "teorico:mifflin"
    assert n["kcal"] == 2635.0


def test_needs_kcal_mifflin(data):
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["bmr"] == 1700.0
    assert n["kcal"] == 2635.0
    assert n["kcal_source"] == "teorico:mifflin"
    assert n["kcal_days"] == 0
    assert ml.needs({"weight_kg": 80, "height_cm": 180, "activity_factor": 1.2}, PROFILE, ON)["kcal"] == 2040.0


def test_needs_none_senza_peso_ne_wearable(data):
    assert ml.needs({}, PROFILE, ON) is None
    assert ml.needs({"height_cm": 180}, {}, ON) is None


def test_needs_wearable_senza_peso_proteine_senza_confronto(data):
    for i in range(7):
        write_log(data, f"2026-11-{19 + i:02d}", full_day(2800))
    n = ml.needs({}, {}, ON)
    assert n["kcal"] == 2800 and n["kcal_source"] == "wearable:fitbit"
    assert n["protein_g"] is None and n["bmr"] is None


def test_peso_dal_sync_vince_sul_setup(data):
    write_log(data, "2026-11-20", {"weight_kg": 78.4, "body_source": "Bilancia", "height_cm": 181})
    n = ml.needs({"weight_kg": 85, "height_cm": 175}, PROFILE, ON)
    assert n["weight_kg"] == 78.4 and n["height_cm"] == 181
    assert n["body_source"]["weight"].startswith("sync")
    assert n["protein_g"] == 125.4


def test_append_hunger_rifiuta_intensita_11(data):
    ok = ml.append_hunger({"at": "2026-11-26T12:50", "moment": "prima", "intensity": 6, "kind": "stomaco"})
    assert lines(data, "hunger.jsonl") == [ok]
    for bad in ({"intensity": 11}, {"kind": "cuore"}, {"moment": "notte"}, {"satiety": 12}):
        with pytest.raises(ValueError):
            ml.append_hunger({"at": "2026-11-26T12:50", "moment": "prima", "intensity": 6,
                              "kind": "testa", **bad})
    assert len(lines(data, "hunger.jsonl")) == 1


def test_append_body_e_rapporto_vita_altezza(data):
    row = ml.append_body({"at": "2026-11-26", "clothes": "uguali", "waist_cm": 94})
    assert lines(data, "body.jsonl") == [row]
    assert ml.waist_to_height(94, 180) == 0.52
    with pytest.raises(ValueError):
        ml.append_body({"at": "2026-11-26", "clothes": "uguali", "waist_cm": 30})
    with pytest.raises(ValueError):
        ml.append_body({"at": "2026-11-26", "clothes": "piccoli"})


def test_peso_da_body_usato_se_manca_il_sync(data):
    ml.append_body({"at": "2026-10-29", "clothes": "uguali", "weight_kg": 81})
    ml.append_body({"at": "2026-11-26", "clothes": "larghi", "weight_kg": 79, "height_cm": 180})
    n = ml.needs({"weight_kg": 85, "height_cm": 175}, PROFILE, ON)
    assert n["weight_kg"] == 79 and n["height_cm"] == 180
    assert n["body_source"] == {"weight": "body.jsonl 2026-11-26", "height": "body.jsonl 2026-11-26"}


# --- CLI ------------------------------------------------------------------------------------

def test_cli_add_e_day(data):
    run = lambda *a: subprocess.run([sys.executable, str(SCRIPT), *a], capture_output=True, text=True,
                                    cwd=data, env={"WELLNESS_DATA": str(data), "PATH": "/usr/bin:/bin"})
    r = run("add", json.dumps(meal()))
    assert r.returncode == 0, r.stderr
    mid = json.loads(r.stdout)["id"]
    r = run("correct", mid, json.dumps([item(grams=300)]))
    assert r.returncode == 0, r.stderr
    r = run("day", "2026-11-26")
    assert r.returncode == 0 and json.loads(r.stdout)["kcal"] == 390.0
    r = run("add", json.dumps(meal(type="merenda")))
    assert r.returncode == 2 and "type" in r.stderr


# --- dalla revisione avversariale -----------------------------------------------------------

def test_confidence_pesata_sulle_kcal_l_olio_conta(data):
    row = ml.append_meal(meal(items=[
        item(name="pasta", grams=100, kcal=158, conf=0.6),
        item(name="olio", grams=20, kcal=884, protein=0, carb=0, fat=100, conf=0.2),
        item(name="acqua", grams=500, kcal=0, protein=0, carb=0, fat=0, conf=0.9)]))
    assert row["confidence"] < 0.5          # pesata sui grammi verrebbe 0.83


def test_ora_utc_della_coda_diventa_locale(data):
    row = ml.append_meal(meal(at="2026-11-26T23:40:00+00:00", type="spuntino"))
    assert row["at"].startswith("2026-11-27T00:40")
    assert ml.day_totals("2026-11-27")["meals"] == 1 and ml.day_totals("2026-11-26")["meals"] == 0


def test_peso_vecchio_del_sync_non_vince_sul_dato_fresco(data):
    write_log(data, "2025-11-01", {"weight_kg": 95})
    ml.append_body({"at": "2026-11-25", "clothes": "uguali", "weight_kg": 80})
    n = ml.needs({"height_cm": 180}, PROFILE, ON)
    assert n["weight_kg"] == 80 and n["protein_g"] == 128.0


def test_sync_recente_vince_su_body_piu_vecchio(data):
    ml.append_body({"at": "2026-11-01", "clothes": "uguali", "weight_kg": 82})
    write_log(data, "2026-11-20", {"weight_kg": 79})
    assert ml.needs({"height_cm": 180}, PROFILE, ON)["weight_kg"] == 79


def test_blocchi_non_dispositivo_non_danno_consumo(data):
    from datetime import timedelta
    for i in range(1, 8):
        d = (ON - timedelta(days=i)).isoformat()
        p = data / "data" / "logs" / f"{d}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"nutrition": {"calories": {"total": 2100}}}), encoding="utf-8")
    n = ml.needs({"weight_kg": 80, "height_cm": 180}, PROFILE, ON)
    assert n["kcal_source"].startswith("teorico")
