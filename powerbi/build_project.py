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
INK = "#142640"
MUTED = "#506682"
CANVAS = "#EDF3F9"
EDGE = "#D7E3EF"
ACCENTS = {
    "Executive Overview": ("#087E81", "#E2F5F2"),
    "Demand Analysis": ("#245ACA", "#EAF1FF"),
    "Renewable & Generation": ("#197447", "#E7F6EC"),
    "Weather & Demand": ("#9B4D1E", "#FFF1E4"),
    "Forecast Performance": ("#623EB6", "#F1EBFD"),
}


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


def text(value: str) -> dict:
    return literal("'" + value.replace("'", "''") + "'")


def color(value: str) -> dict:
    return {"solid": {"color": text(value)}}


def properties(**values) -> list:
    return [{"properties": values}]


def heading(page: str, title: str, accent: str) -> None:
    name = identifier(f"{page}/masthead")
    lines = [
        ("GRIDPULSE  /  U.S. ELECTRICITY", "11pt", accent),
        (title, "29pt", "#FFFFFF"),
    ]
    paragraphs = [
        {
            "textRuns": [
                {
                    "value": value,
                    "textStyle": {
                        "fontFamily": "Segoe UI Semibold",
                        "fontSize": size,
                        "color": foreground,
                    },
                }
            ]
        }
        for value, size, foreground in lines
    ]
    report_part(
        f"pages/{page}/visuals/{name}/visual.json",
        "visualContainer/2.5.0",
        {
            "name": name,
            "position": dict(x=24, y=20, width=1392, height=105, z=0, tabOrder=0),
            "visual": {
                "visualType": "textbox",
                "objects": {"general": properties(paragraphs=paragraphs)},
                "visualContainerObjects": {
                    "title": properties(show=literal("false")),
                    "background": properties(
                        show=literal("true"), color=color(INK), transparency=literal("0D")
                    ),
                    "border": properties(
                        show=literal("true"), color=color(INK), radius=literal("14D")
                    ),
                },
            },
        },
    )


def visual(
    page: str, kind: str, title: str, references: tuple, position: dict, palette: tuple
) -> None:
    accent, tint = palette
    types = {"card": "card", "bar": "clusteredBarChart", "line": "lineChart", "slicer": "slicer"}
    if kind in {"slicer", "card"}:
        roles = {"Values": references}
    else:
        roles = {"Category": references[:1], "Y": references[1:]}
    container = {
        "title": properties(
            show=literal("true"),
            text=text(title),
            fontColor=color(INK),
            fontSize=literal("12D"),
            fontFamily=text("Segoe UI Semibold"),
        ),
        "background": properties(
            show=literal("true"),
            color=color(tint if kind == "card" else "#FFFFFF"),
            transparency=literal("0D"),
        ),
        "border": properties(show=literal("true"), color=color(EDGE), radius=literal("12D")),
    }
    objects = {}
    if kind == "card":
        objects = {
            "labels": properties(
                color=color(accent), fontSize=literal("30D"), fontFamily=text("Segoe UI Semibold")
            ),
            "categoryLabels": properties(show=literal("false")),
        }
    if kind == "slicer":
        mode = "Between" if references[0] == "calendar.date_utc" else "Dropdown"
        objects = {"data": properties(mode=text(mode)), "header": properties(show=literal("false"))}
    if kind == "bar":
        objects = {"dataPoint": properties(defaultColor=color(accent))}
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
                "objects": objects,
                "visualContainerObjects": container,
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
        palette = ACCENTS[title]
        height = 881 if title == "Executive Overview" else 1012
        report_part(
            f"pages/{page}/page.json",
            "page/2.0.0",
            {
                "name": page,
                "displayName": title,
                "displayOption": "FitToPage",
                "width": 1440,
                "height": height,
                "objects": {
                    "background": properties(color=color(CANVAS), transparency=literal("0D")),
                },
            },
        )
        heading(page, title, palette[1])
        slicers = [
            ("slicer", "Region", "region.name"),
            ("slicer", "Date (UTC)", "calendar.date_utc"),
        ]
        slicers.extend(spec for spec in specs if spec[0] == "slicer")
        for index, (kind, label, *refs) in enumerate(slicers, start=1):
            visual(
                page,
                kind,
                label,
                tuple(refs),
                dict(
                    x=24 + (index - 1) * 354, y=140, width=336, height=86, z=index, tabOrder=index
                ),
                palette,
            )
        index = len(slicers) + 1
        cards = [spec for spec in specs if spec[0] == "card"]
        for card, (kind, label, *refs) in enumerate(cards):
            visual(
                page,
                kind,
                label,
                tuple(refs),
                dict(
                    x=24 + card * (1408 // len(cards)),
                    y=242,
                    width=(1408 // len(cards)) - 16,
                    height=104,
                    z=index,
                    tabOrder=index,
                ),
                palette,
            )
            index += 1
        charts = [spec for spec in specs if spec[0] in {"bar", "line"}]
        if title == "Executive Overview":
            charts[0], charts[1] = charts[1], charts[0]
        for chart, (kind, label, *refs) in enumerate(charts):
            if title == "Executive Overview" and chart < 2:
                x, width = ((24, 836), (876, 540))[chart]
            elif chart == len(charts) - 1 and chart % 2 == 0:
                x, width = 24, 1392
            else:
                x, width = 24 + 704 * (chart % 2), 688
            visual(
                page,
                kind,
                label,
                tuple(refs),
                dict(
                    x=x,
                    y=(362 + 253 * (chart // 2))
                    if title == "Executive Overview"
                    else (362 + 214 * (chart // 2)),
                    width=width,
                    height=237 if title == "Executive Overview" else 198,
                    z=index,
                    tabOrder=index,
                ),
                palette,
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
            "foreground": INK,
            "background": "#FFFFFF",
            "tableAccent": "#087E81",
            "good": "#197447",
            "neutral": "#9B4D1E",
            "bad": "#AE334F",
            "dataColors": ["#087E81", "#623EB6", "#245ACA", "#C45B27", "#278450", "#BA4474"],
            "textClasses": {
                "label": {"fontFace": "Segoe UI", "color": MUTED},
                "title": {"fontFace": "Segoe UI Semibold", "color": INK},
            },
        },
    )
    pages()


if __name__ == "__main__":
    main()
