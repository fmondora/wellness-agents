"""Test del Cuoco: ogni test ha il suo repo dati finto (WELLNESS_DATA su tmp_path)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def data(tmp_path, monkeypatch):
    """Repo dati vuoto: data/logs, data/nutritionist; WELLNESS_DATA punta qui."""
    (tmp_path / "data" / "logs").mkdir(parents=True)
    (tmp_path / "data" / "nutritionist").mkdir(parents=True)
    monkeypatch.setenv("WELLNESS_DATA", str(tmp_path))
    return tmp_path


def write_log(root: Path, day: str, fitbit: dict | None = None, **extra) -> Path:
    """Scrive data/logs/<day>.json con il blocco fitbit dato (formato del sync di health)."""
    log = {"date": day, **extra}
    if fitbit is not None:
        log["fitbit"] = fitbit
    p = root / "data" / "logs" / f"{day}.json"
    p.write_text(json.dumps(log), encoding="utf-8")
    return p


def full_day(total: int, **more) -> dict:
    """Blocco fitbit di un giorno indossato tutto (24 ore di FC)."""
    return {"calories": {"total": total, "active": 500, "resting": total - 500},
            "heart_rate_hourly": [{"hour": f"{h:02d}:00", "bpm": 60.0} for h in range(24)], **more}
