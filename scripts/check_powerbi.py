"""Validate project wiring and optionally check published Power BI JSON schemas."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

import requests
from jsonschema import validators
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1] / "powerbi"
PBIP_SCHEMA = (
    "https://raw.githubusercontent.com/microsoft/powerbi-desktop-samples/main/"
    "item-schemas/common/pbip-1.0.json"
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_wiring():
    project = read(ROOT / "GridPulse.pbip")
    report = ROOT / project["artifacts"][0]["report"]["path"]
    binding = read(report / "definition.pbir")
    model = read(report / binding["datasetReference"]["byPath"]["path"] / "model.bim")["model"]
    tables = {
        table["name"]: {
            "Column": {column["name"] for column in table["columns"]},
            "Measure": {measure["name"] for measure in table["measures"]},
        }
        for table in model["tables"]
    }
    for relation in model["relationships"]:
        for end in ("from", "to"):
            assert relation[end + "Column"] in tables[relation[end + "Table"]]["Column"]
    pages = report / "definition/pages"
    order = read(pages / "pages.json")["pageOrder"]
    visual_count = 0
    for page in order:
        metadata = read(pages / page / "page.json")
        paths = sorted((pages / page / "visuals").glob("*/visual.json"))
        assert len(paths) >= 8
        visual_count += len(paths)
        for path in paths:
            item = read(path)
            assert item["name"] == path.parent.name
            pos = item["position"]
            assert pos["x"] + pos["width"] <= metadata["width"]
            assert pos["y"] + pos["height"] <= metadata["height"]
            visual = item["visual"]
            if visual["visualType"] == "textbox":
                assert visual["objects"]["general"][0]["properties"]["paragraphs"]
                continue
            for role in visual["query"]["queryState"].values():
                for projection in role["projections"]:
                    for kind, field in projection["field"].items():
                        table = field["Expression"]["SourceRef"]["Entity"]
                        assert field["Property"] in tables[table][kind]
    measure_count = sum(len(table["Measure"]) for table in tables.values())
    print(
        f"{len(order)} pages, {visual_count} visuals, {len(tables)} tables, {measure_count} measures"
    )


@lru_cache
def schema(url):
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    return response.json()


def check_schemas():
    registry = Registry(retrieve=lambda url: Resource.from_contents(schema(url)))
    checked = 0
    for path in sorted(ROOT.rglob("*")):
        if path.suffix not in {".json", ".pbir", ".pbip", ".pbism", ".bim"}:
            continue
        item = read(path)
        schema_url = PBIP_SCHEMA if path.suffix == ".pbip" else item.get("$schema")
        if not schema_url:
            continue
        document = schema(schema_url)
        validator = validators.validator_for(document)(document, registry=registry)
        failure = next(validator.iter_errors(item), None)
        if failure:
            raise ValueError(f"{path.relative_to(ROOT)} {failure.json_path}: {failure.message}")
        checked += 1
    print(f"{checked} Power BI files passed their declared JSON schemas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online-schemas", action="store_true")
    options = parser.parse_args()
    check_wiring()
    if options.online_schemas:
        check_schemas()
