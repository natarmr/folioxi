"""The local CAS runner reads its password file without echoing it."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("local_cas_runner", ROOT / "scripts" / "run_local_cas.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def test_env_file_is_loaded_without_printing(tmp_path, monkeypatch, capsys):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nCAS_PASSWORD='file-value'\n", encoding="utf-8")
    monkeypatch.delenv("CAS_PASSWORD", raising=False)

    runner._load_env_file(env_file)

    assert runner.os.environ["CAS_PASSWORD"] == "file-value"
    assert capsys.readouterr().out == ""


def test_existing_environment_wins(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("CAS_PASSWORD=file-value\n", encoding="utf-8")
    monkeypatch.setenv("CAS_PASSWORD", "shell-value")

    runner._load_env_file(env_file)

    assert runner.os.environ["CAS_PASSWORD"] == "shell-value"
