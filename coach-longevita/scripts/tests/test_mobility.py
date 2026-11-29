"""Mobilità del Coach: player.json di test e seduta (validati dal validatore di hridaya), stato dei risultati."""
import json

import pytest

import mobility
import workout_guard
from _plugins import import_from

wp = import_from("hridaya", "workout_player")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("WELLNESS_DATA", str(tmp_path))
    return tmp_path


def run(*argv):
    import sys
    from unittest import mock
    with mock.patch.object(sys, "argv", ["mobility.py", *argv]):
        return mobility.main()


def test_test_1_e_2_secondo_la_spec(repo):
    for n, ids, title in ((1, ["aslr-L", "aslr-R", "shoulder-mobility-L", "shoulder-mobility-R", "rotary-stability-L",
                               "rotary-stability-R", "trunk-stability-pushup"], "Test di mobilità 1/2 — a terra"),
                          (2, ["deep-squat", "hurdle-step-L", "hurdle-step-R", "inline-lunge-L", "inline-lunge-R",
                               "arch-overhead", "arch-front-rack"], "Test di mobilità 2/2 — in piedi")):
        assert run("test", str(n), "--date", "2026-11-30") == 0
        w = json.loads((repo / "data/coach-longevita/daily" / f"2026-11-30.mobility-test-{n}.player.json").read_text())
        assert wp.validate_workout(w) == [] and workout_guard.check(w, repo) == []
        assert w["title"] == title
        assert [q["id"] for q in w["debrief"]] == ids and len(ids) <= 8
        (b,) = w["blocks"]
        assert b["type"] == "timed" and b["section"] == "Test"
        assert all("time_s" not in e and e["note"] and e["img"] for e in b["exercises"])
    opts = {q["id"]: q["options"] for q in w["debrief"]}
    assert opts["deep-squat"] == ["dolore", "1", "2", "3"] and opts["arch-overhead"] == ["ok", "limitato", "dolore"]
    assert [e["img"] for e in b["exercises"]][-2:] == ["arch-overhead", "arch-front-rack"]


def test_il_glob_di_allenamento_non_vede_i_file_mobilita(repo):
    run("test", "1", "--date", "2026-11-30")
    run("session", "banded-overhead-distraction", "--date", "2026-11-30")
    assert list((repo / "data/coach-longevita/daily").glob("????-??-??.player.json")) == []


def test_seduta_per_lato_e_no(repo):
    run("session", "banded-overhead-distraction", "double-leg-plantarflexion", "--date", "2026-11-30")
    w = json.loads((repo / "data/coach-longevita/daily/2026-11-30.mobility.player.json").read_text())
    assert wp.validate_workout(w) == [] and w["title"].startswith("Mobilità — ")
    (b,) = w["blocks"]
    assert b["section"] == "Mobilità" and [e["name"] for e in b["exercises"]] == [
        "Banded Overhead Distraction — left", "Banded Overhead Distraction — right", "Double-Leg Plantarflexion"]
    assert {e["time_s"] for e in b["exercises"]} == {120}
    assert [q["id"] for q in w["debrief"]] == ["sciolto", "dolore"]
    assert json.loads((repo / "data/coach-longevita/mobility.json").read_text())["routine"]["slugs"][0] \
        == "banded-overhead-distraction"


def test_seduta_rifiuta(repo):
    cat = mobility.catalog()["exercises"]
    nodesc = next(e["slug"] for e in cat if not e["described"])
    asthma = next(e["slug"] for e in cat if e["described"] and e["asthma_caution"])
    partner = next(e["slug"] for e in cat if e["described"] and e["partner"] and not e["asthma_caution"])
    for s in ("non-esiste", nodesc, asthma, partner):
        with pytest.raises(SystemExit):
            run("session", s, "--date", "2026-11-30")
    with pytest.raises(SystemExit):
        run("session", nodesc, "--allow")           # described: false non si forza
    assert run("session", partner, "--allow", "--date", "2026-11-30") == 0


def test_figure_solo_se_esistono(repo):
    w = mobility.build_session(["banded-overhead-distraction"], "2026-11-30")
    assert "img" not in w["blocks"][0]["exercises"][0]          # figura non ancora generata
    assert mobility.has_fig("arch-rock") and not mobility.has_fig("fms-aslr")


def _session(repo, title, answers, day="2026-11-30", n=1):
    f = repo / f"s{n}.session.json"
    f.write_text(json.dumps({"title": title, "workout_date": day, "started_at": day + "T07:00:00+01:00",
                             "debrief": {"answers": answers, "note": ""}}))
    return str(f)


def test_ingest_peggiore_asimmetria_priorita_e_stop(repo):
    run("ingest", _session(repo, "Test di mobilità 1/2 — a terra",
                           {"aslr-L": "3", "aslr-R": "2", "shoulder-mobility-L": "1", "shoulder-mobility-R": "3",
                            "rotary-stability-L": "2", "rotary-stability-R": "2", "trunk-stability-pushup": "dolore"}))
    st = json.loads((repo / "data/coach-longevita/mobility.json").read_text())
    (t,) = st["tests"]
    assert t["source"] == "fms-self" and t["date"] == "2026-11-30"
    assert t["scores"]["aslr"] == {"L": 3, "R": 2, "final": 2, "asymmetric": True}
    assert t["scores"]["shoulder-mobility"]["final"] == 1
    assert t["scores"]["rotary-stability"]["asymmetric"] is False
    assert t["scores"]["trunk-stability-pushup"] == {"final": 0}
    assert st["limits"] == {"score_1": ["shoulder-mobility"], "asymmetric": ["aslr", "shoulder-mobility"],
                            "pain": ["trunk-stability-pushup"], "archetypes_limited": []}
    assert st["priority"] == ["shoulder-mobility", "aslr"]              # il dolore va al medico, non in lista
    stops = {s["test"]: s for s in st["stop_loading"]}
    assert stops["shoulder-mobility"]["rule"] == "niente overhead pesante"
    assert stops["aslr"]["pattern"] == "hinge" and stops["trunk-stability-pushup"]["why"] == "dolore"
    assert "rotary-stability" not in stops
    assert st["next_retest"] == "2026-12-28"


def test_seconda_parte_si_unisce_alla_prima(repo):
    run("ingest", _session(repo, "Test di mobilità 1/2 — a terra", {"aslr-L": "3", "aslr-R": "3"}))
    run("ingest", _session(repo, "Test di mobilità 2/2 — in piedi",
                           {"deep-squat": "1", "hurdle-step-L": "2", "hurdle-step-R": "3", "arch-overhead": "limitato",
                            "arch-front-rack": "dolore"}, n=2))
    st = json.loads((repo / "data/coach-longevita/mobility.json").read_text())
    assert len(st["tests"]) == 1 and set(st["tests"][0]["scores"]) == {"aslr", "deep-squat", "hurdle-step"}
    assert st["tests"][0]["archetypes"] == {"overhead": "limitato", "front-rack": "dolore"}
    assert st["limits"]["archetypes_limited"] == ["arch-overhead"] and "arch-front-rack" in st["limits"]["pain"]
    assert st["priority"][:2] == ["deep-squat", "hurdle-step"] and st["priority"][-1] == "arch-overhead"
    assert {s["pattern"] for s in st["stop_loading"]} >= {"squat", "single-leg", "front-rack"}


def test_record_gowod_e_ritest_piu_recente_vince(repo):
    run("ingest", _session(repo, "Test di mobilità 1/2 — a terra", {"aslr-L": "1", "aslr-R": "1"}, day="2026-10-01"))
    run("record", "aslr-L=3", "aslr-R=3", "--source", "gowod", "--date", "2026-11-30")
    st = json.loads((repo / "data/coach-longevita/mobility.json").read_text())
    assert [t["source"] for t in st["tests"]] == ["fms-self", "gowod"]
    assert st["limits"]["score_1"] == [] and st["priority"] == [] and st["stop_loading"] == []
    assert st["next_retest"] == "2026-12-28"


def test_ingest_seduta_e_rifiuti(repo):
    out = mobility.ingest(__import__("pathlib").Path(
        _session(repo, "Mobilità — 3 voci, 12′", {"sciolto": "più", "dolore": "sì"})))
    assert "DOLORE" in out and "medico" in out
    st = json.loads((repo / "data/coach-longevita/mobility.json").read_text())
    assert st["routine"]["last_debrief"]["dolore"] == "sì" and st["tests"] == []
    with pytest.raises(SystemExit):
        run("ingest", _session(repo, "Giorno C — Deadlift", {"rir": "2"}))


def test_titoli_riconosciuti():
    assert mobility.is_mobility_title("Mobilità — 3 voci") and mobility.is_mobility_title("Test di mobilità 2/2 — in piedi")
    assert not mobility.is_mobility_title("Giorno A — Mobilità e forza") and not mobility.is_mobility_title(None)


def test_esercizio_img_vede_i_frames_di_mobilita():
    import esercizio_img
    slugs = {e["slug"]: e for e in esercizio_img.catalog()}
    for s in ("fms-deep-squat", "fms-aslr", "fms-rotary-stability", "arch-overhead", "arch-front-rack",
              "banded-overhead-distraction"):
        assert slugs[s]["frames"] and not esercizio_img.has_img(s)
    assert "Equipment" not in esercizio_img.prompt(slugs["fms-aslr"])
    assert "Equipment: banda" in esercizio_img.prompt(slugs["banded-overhead-distraction"])
    mob = [e for e in esercizio_img.mobility_entries()]
    assert len(mob) == 24 and all(len(e["frames"]) == 2 for e in mob)
