"""Generate the local DirectQuery edition without changing the import project."""

import argparse
import json
import shutil
from pathlib import Path

from build_project import MODEL, REPORT, ROOT, literal, properties


def write(path: Path, document: dict) -> None:
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(destination: Path, server: str, database: str) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for folder in (REPORT, MODEL):
        shutil.copytree(ROOT / folder, destination / folder, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "GridPulse.pbip", destination / "GridPulse-Live.pbip")

    path = destination / MODEL / "model.bim"
    document = json.loads(path.read_text(encoding="utf-8"))
    model = document["model"]
    model["defaultMode"] = "directQuery"
    model.pop("expressions")
    connection = f"PostgreSQL.Database({json.dumps(server)}, {json.dumps(database)})"
    for table in model["tables"]:
        name = table["name"]
        for column in table["columns"]:
            if column.get("type") == "calculated":
                column.pop("type")
                column.pop("expression")
                column["sourceColumn"] = column["name"]
        partition = table["partitions"][0]
        partition["mode"] = "directQuery"
        partition["source"]["expression"] = (
            f'{connection}{{[Schema="powerbi_live",Item="{name}"]}}[Data]'
        )
    write(path, document)

    for path in (destination / REPORT / "definition" / "pages").glob("*/page.json"):
        page = json.loads(path.read_text(encoding="utf-8"))
        page.setdefault("objects", {})["pageRefresh"] = properties(
            show=literal("true"), duration=literal("'PT1M'")
        )
        write(path, page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--server", default="127.0.0.1:15434")
    parser.add_argument("--database", default="gridpulse")
    options = parser.parse_args()
    build(options.destination, options.server, options.database)
