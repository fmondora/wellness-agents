"""Servizio: cue dei pasti del Cuoco (PASTO) e review del Cuoco nel calendario."""
import json
from datetime import datetime

import channel_config as cc
import hridaya_calendar as hc
import push_gate as pg
import service_watch as sw

NUTRI = {"nutritionist"}


def setup_meals(data, meal_times={"pranzo": "13:00", "cena": "19:00"}):
    d = data / "data" / "nutritionist"
    d.mkdir(parents=True, exist_ok=True)
    (d / "setup.json").write_text(json.dumps({"meal_times": meal_times} if meal_times is not None else {}))


def at(day, hhmm):
    return datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=cc.tz())


def pasti(lines):
    return [x for x in lines if x.startswith("PASTO")]


def test_pasto_emesso_una_volta_al_giorno(data):
    setup_meals(data)
    cues = {}
    assert pasti(sw.scheduled_cues(at("2026-11-26", "12:59"), cues, plugins=NUTRI)) == []
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), cues, plugins=NUTRI)) == ["PASTO 2026-11-26 pranzo"]
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:05"), cues, plugins=NUTRI)) == []
    assert pasti(sw.scheduled_cues(at("2026-11-26", "19:01"), cues, plugins=NUTRI)) == ["PASTO 2026-11-26 cena"]
    assert cues["meal"] == {"pranzo": "2026-11-26", "cena": "2026-11-26"}
    # il giorno dopo di nuovo; a pasto passato da più di un'ora la proposta non serve più
    assert pasti(sw.scheduled_cues(at("2026-11-27", "13:10"), cues, plugins=NUTRI)) == ["PASTO 2026-11-27 pranzo"]
    assert pasti(sw.scheduled_cues(at("2026-11-27", "20:30"), cues, plugins=NUTRI)) == []


def test_pasto_assente_senza_setup(data):
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=NUTRI)) == []
    setup_meals(data, meal_times=None)                        # setup senza meal_times
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=NUTRI)) == []
    setup_meals(data, meal_times={"pranzo": "mezzogiorno"})   # orario illeggibile: ignorato
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=NUTRI)) == []
    (data / "data" / "nutritionist" / "setup.json").write_text("{rotto")
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=NUTRI)) == []


def test_pasto_assente_in_silenzio(data, monkeypatch):
    setup_meals(data)
    cues = {}
    monkeypatch.setattr(pg, "is_silent", lambda now, cfg, st: True)
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), cues, plugins=NUTRI)) == []
    assert "meal" not in cues or "pranzo" not in cues["meal"]     # non bruciato: esce a silenzio finito
    monkeypatch.setattr(pg, "is_silent", lambda now, cfg, st: False)
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:20"), cues, plugins=NUTRI)) == ["PASTO 2026-11-26 pranzo"]


def test_pasto_assente_senza_plugin(data, monkeypatch, tmp_path):
    setup_meals(data)
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=set())) == []
    # plugins=None (elenco non noto): lo cerca da sé
    monkeypatch.setenv("WELLNESS_PLUGIN_NUTRITIONIST", str(tmp_path / "manca"))
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=None)) == []
    (tmp_path / "scripts").mkdir()
    monkeypatch.setenv("WELLNESS_PLUGIN_NUTRITIONIST", str(tmp_path / "scripts"))
    assert pasti(sw.scheduled_cues(at("2026-11-26", "13:00"), {}, plugins=None)) == ["PASTO 2026-11-26 pranzo"]


def test_job_nutritionist_weekly_dovuto_la_domenica(data):
    sun, mon = datetime(2026, 11, 29, 18, 30), datetime(2026, 11, 30, 18, 30)
    ids = lambda now: {j["id"] for j in hc.due(now, plugins=NUTRI)}          # noqa: E731
    assert ids(sun) == set()                                  # senza setup del Cuoco: niente review
    setup_meals(data)
    assert ids(sun) == set()                                  # primo giro dopo il setup: parte solo il conto
    assert hc.load()["jobs"]["nutritionist:weekly_review"]["last_run"] == "2026-11-29"
    assert hc.load()["jobs"]["nutritionist:monthly_review"]["last_run"] == "2026-11-29"
    assert "nutritionist:weekly_review" not in ids(mon)
    nxt = datetime(2026, 12, 6, 18, 30)
    job = next(j for j in hc.due(nxt, plugins=NUTRI) if j["id"] == "nutritionist:weekly_review")
    assert (job["skill"], job["run_type"]) == ("cuoco", "weekly_review")
    assert ids(sun) == set()
    assert ids(datetime(2026, 12, 6, 18, 30)) == {"nutritionist:weekly_review"}
    assert ids(datetime(2026, 12, 27, 18, 30)) == {"nutritionist:weekly_review", "nutritionist:monthly_review"}
    # il servizio la emette come quelle dei coach
    got = sw.scheduled_cues(datetime(2026, 12, 6, 18, 30, tzinfo=cc.tz()), {}, plugins=NUTRI)
    assert "REVIEW nutritionist:weekly_review" in got
