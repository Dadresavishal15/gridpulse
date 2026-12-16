"""Create private local credentials once and initialize runtime directories."""

import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    values = {
        "POSTGRES_PASSWORD": secrets.token_hex(24),
        "MINIO_ACCESS_KEY": "gridpulse-" + secrets.token_hex(8),
        "MINIO_SECRET_KEY": secrets.token_hex(24),
        "AIRFLOW_JWT_SECRET": secrets.token_hex(32),
        "AIRFLOW_UID": str(os.getuid()) if hasattr(os, "getuid") else "50000",
    }
    try:
        descriptor = os.open(ROOT / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            for row in template.splitlines():
                key, _, value = row.partition("=")
                stream.write(f"{key}={values.pop(key, value)}\n")
            for key, value in values.items():
                stream.write(f"{key}={value}\n")
    for folder in ("raw", "bronze", "silver", "quarantine", "exports", "state"):
        (ROOT / "data" / folder).mkdir(parents=True, exist_ok=True)
    print("Local GridPulse configuration is ready in .env.")


if __name__ == "__main__":
    main()
