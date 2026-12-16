"""Load project settings and resolve paths relative to the project root."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    root: Path
    pipeline: dict
    regions: dict

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def backend(self) -> str:
        return os.getenv("STORAGE_BACKEND", "local")

    def organize(self) -> None:
        for name in ("raw", "bronze", "silver", "quarantine", "exports", "state"):
            (self.data / name).mkdir(parents=True, exist_ok=True)


def load_settings(root: Path | None = None) -> Settings:
    root = (root or Path(os.getenv("GRIDPULSE_HOME", "."))).resolve()
    load_dotenv(root / ".env")
    with (root / "config/pipeline.yml").open(encoding="utf-8") as stream:
        pipeline = yaml.safe_load(stream)
    with (root / "config/regions.yml").open(encoding="utf-8") as stream:
        regions = yaml.safe_load(stream)
    if not 1 <= pipeline["page_size"] <= 5000 or pipeline["chunk_days"] < 1:
        raise ValueError("Configure a page size from 1 to 5000 and a positive chunk size")
    return Settings(root, pipeline, regions)


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Set {name} in the local .env file")
    return value
