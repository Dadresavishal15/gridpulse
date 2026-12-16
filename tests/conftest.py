import shutil
from pathlib import Path

import pytest

from gridpulse.config import load_settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    return load_settings(tmp_path)
