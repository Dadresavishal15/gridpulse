"""Generate the PBIP entry point, TMSL model, and enhanced PBIR report files."""

import hashlib
import json
from pathlib import Path

from measures import MEASURES
from model import semantic_model
from views import PAGES

ROOT = Path(__file__).resolve().parent
REPORT = "GridPulse.Report"
MODEL = "GridPulse.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item"


def write(path: str, value: dict) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def report_part(path: str, schema_path: str, value: dict) -> None:
    write(
        f"{REPORT}/definition/{path}",
        {
            "$schema": f"{SCHEMA}/report/definition/{schema_path}/schema.json",
            **value,
        },
    )


def identifier(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def field(reference: str) -> dict:
    if reference in MEASURES:
        table, prop, kind = MEASURES[reference][0], reference, "Measure"
    else:
        table, prop = reference.split(".", 1)
        kind = "Column"
    return {
        "field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}},
        "queryRef": f"{table}.{prop}",
        "nativeQueryRef": prop,
    }


def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def visual(page: str, kind: str, title: str, references: tuple, position: dict) -> None:
    types = {"card": "card", "bar": "clusteredBarChart", "line": "lineChart", "slicer": "slicer"}
    if kind in {"slicer", "card"}:
        roles = {"Values": references}
    else:
        roles = {"Category": references[:1], "Y": references[1:]}
    title_properties = {
        "show": literal("true"),
        "text": literal("'" + title.replace("'", "''") + "'"),
    }
    name = identifier(f"{page}/{title}")
    report_part(
        f"pages/{page}/visuals/{name}/visual.json",
        "visualContainer/2.5.0",
        {
            "name": name,
            "position": position,
            "visual": {
                "visualType": types[kind],
                "query": {
                    "queryState": {
                        role: {"projections": [field(value) for value in items]}
                        for role, items in roles.items()
                    }
                },
                "visualContainerObjects": {"title": [{"properties": title_properties}]},
                "drillFilterOtherVisuals": True,
            },
        },
    )


def pages() -> None:
    ordered = [identifier(title) for title in PAGES]
    report_part(
        "pages/pages.json",
        "pagesMetadata/1.0.0",
        {"pageOrder": ordered, "activePageName": ordered[0]},
    )
    for (title, specs), page in zip(PAGES.items(), ordered, strict=True):
        report_part(
            f"pages/{page}/page.json",
            "page/2.0.0",
            {
                "name": page,
                "displayName": title,
                "displayOption": "FitToPage",
                "width": 1440,
                "height": 1060,
            },
        )
        slicers = [
            ("slicer", "Region", "region.name"),
            ("slicer", "Date (UTC)", "calendar.date_utc"),
        ]
        slicers.extend(spec for spec in specs if spec[0] == "slicer")
        for index, (kind, heading, *refs) in enumerate(slicers):
            visual(
                page,
                kind,
                heading,
                tuple(refs),
                dict(x=24 + index * 354, y=20, width=336, height=86, z=index, tabOrder=index),
            )
        index = len(slicers)
        cards = [spec for spec in specs if spec[0] == "card"]
        for card, (kind, heading, *refs) in enumerate(cards):
            visual(
                page,
                kind,
                heading,
                tuple(refs),
                dict(
                    x=24 + card * (1408 // len(cards)),
                    y=122,
                    width=(1408 // len(cards)) - 16,
                    height=104,
                    z=index,
                    tabOrder=index,
                ),
            )
            index += 1
        charts = [spec for spec in specs if spec[0] in {"bar", "line"}]
        for chart, (kind, heading, *refs) in enumerate(charts):
            if chart == len(charts) - 1 and chart % 2 == 0:
                x, width = 24, 1392
            else:
                x, width = 24 + 704 * (chart % 2), 688
            visual(
                page,
                kind,
                heading,
                tuple(refs),
                dict(
                    x=x,
                    y=242 + 268 * (chart // 2),
                    width=width,
                    height=252,
                    z=index,
                    tabOrder=index,
                ),
            )
            index += 1


def main() -> None:
    write(
        "GridPulse.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": REPORT}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    write(
        f"{MODEL}/definition.pbism",
        {
            "$schema": f"{SCHEMA}/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "1.0",
            "settings": {},
        },
    )
    write(f"{MODEL}/model.bim", semantic_model())
    write(
        f"{REPORT}/definition.pbir",
        {
            "$schema": f"{SCHEMA}/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": f"../{MODEL}"}},
        },
    )
    report_part("version.json", "versionMetadata/1.0.0", {"version": "2.0.0"})
    versions = {"visual": "2.5.0", "report": "3.1.0", "page": "2.0.0"}
    report_part(
        "report.json",
        "report/3.1.0",
        {
            "themeCollection": {
                "baseTheme": {
                    "name": "CY25SU12",
                    "reportVersionAtImport": versions,
                    "type": "SharedResources",
                },
                "customTheme": {
                    "name": "GridPulse",
                    "reportVersionAtImport": versions,
                    "type": "RegisteredResources",
                },
            },
            "resourcePackages": [
                {
                    "name": "SharedResources",
                    "type": "SharedResources",
                    "items": [
                        {
                            "name": "CY25SU12",
                            "path": "BaseThemes/CY25SU12.json",
                            "type": "BaseTheme",
                        },
                    ],
                },
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [
                        {"name": "GridPulse", "path": "GridPulse.json", "type": "CustomTheme"},
                    ],
                },
            ],
        },
    )
    write(
        f"{REPORT}/StaticResources/RegisteredResources/GridPulse.json",
        {
            "name": "GridPulse",
            "foreground": "#132442",
            "background": "#F3F6F8",
            "tableAccent": "#087975",
            "dataColors": ["#087975", "#1D3D70", "#23844B", "#B35221", "#59658E", "#666666"],
        },
    )
    pages()


if __name__ == "__main__":
    main()
