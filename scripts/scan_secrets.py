"""Scan shareable files for local credential values and common token formats."""

import os
import re
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
IGNORE = {
    ".git",
    ".venv",
    ".tools",
    ".pbi",
    ".pytest_cache",
    ".ruff_cache",
    "data",
    "target",
    "__pycache__",
    "artifacts",
    "logs",
}
CONFIGURED_NAMES = (
    "EIA_API_KEY",
    "POSTGRES_PASSWORD",
    "MINIO_SECRET_KEY",
    "AIRFLOW_JWT_SECRET",
    "POWERBI_DB_PASSWORD",
)
PATTERNS = (
    re.compile(rb"(?i)api[_-]?key\s*[=:]\s*['\"]?[a-z0-9]{32,}(?![a-z0-9])"),
    re.compile(rb"(?i)postgres(?:ql)?://[^\s:/]+:[^@\s]+@"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def main() -> int:
    config = dotenv_values(ROOT / ".env")
    values = [config.get(name) for name in CONFIGURED_NAMES]
    known = [value.encode() for value in values if value and len(value) >= 8]
    checked = 0
    findings = []
    for dirpath, folders, files in os.walk(ROOT):
        folders[:] = [
            folder
            for folder in folders
            if folder not in IGNORE and not folder.endswith(".egg-info")
        ]
        for name in files:
            path = Path(dirpath) / name
            if name.startswith(".env") and name != ".env.example":
                continue
            if path.suffix in {".pyc", ".log", ".pbix", ".abf"}:
                continue
            body = path.read_bytes()
            checked += 1
            if any(secret in body for secret in known) or any(
                pattern.search(body) for pattern in PATTERNS
            ):
                findings.append(path.relative_to(ROOT))
    for path in findings:
        print(f"Potential credential in {path}")
    print(f"Scanned {checked} shareable working-tree files. Findings: {len(findings)}.")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
