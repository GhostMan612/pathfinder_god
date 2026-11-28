# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Hermetic tests for the Ollama endpoint default and .env precedence."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.config import Settings


def _clear_pfgod_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("PFGOD_"):
            monkeypatch.delenv(key, raising=False)


def test_default_ollama_host_is_11450_without_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_pfgod_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    assert not (tmp_path / ".env").exists()
    assert Settings().ollama_host == "http://127.0.0.1:11450"


def test_environment_overrides_stale_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_pfgod_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "PFGOD_OLLAMA_HOST=http://127.0.0.1:11434\n", encoding="utf-8"
    )
    assert Settings().ollama_host == "http://127.0.0.1:11434"

    monkeypatch.setenv("PFGOD_OLLAMA_HOST", "http://127.0.0.1:11450")
    assert Settings().ollama_host == "http://127.0.0.1:11450"


def test_default_chat_model_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_pfgod_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    assert Settings().model_chat == "qwen2.5:3b"
