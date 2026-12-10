"""_plugins: la cache dei plugin segue CLAUDE_CONFIG_DIR (secondo account Claude), se no ~/.claude."""
from pathlib import Path

import _plugins


def _cache(root: Path, name: str, ver: str) -> Path:
    d = root / "plugins/cache/wellness-agents" / name / ver / "scripts"
    d.mkdir(parents=True)
    return d


def test_config_di_default(monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    assert _plugins.claude_config_dir() == Path("~/.claude").expanduser()


def test_config_da_variabile(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert _plugins.claude_config_dir() == tmp_path


def test_trova_il_plugin_nella_cache_della_config(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("WELLNESS_PLUGIN_ZZ_FINTO", raising=False)
    _cache(tmp_path, "zz-finto", "0.1.0")
    nuovo = _cache(tmp_path, "zz-finto", "0.2.0")
    assert _plugins.plugin_scripts("zz-finto") == nuovo
