"""Build the compact control catalog from NIST's OSCAL release.

Usage: python scripts/build_catalog.py DIR
DIR holds the files named in FILES, from https://github.com/usnistgov/oscal-content
(nist.gov/SP800-53/rev5/json). NIST publications are in the public domain in the US.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

OUTPUT = Path(__file__).parent.parent / "src/compliance_copilot/data/nist_800_53_r5.json"
CATALOG = "NIST_SP-800-53_rev5_catalog-min.json"
BASELINE = "NIST_SP-800-53_rev5_{}-baseline_profile-min.json"
INSERT = re.compile(r"\{\{\s*insert:\s*param,\s*([^\s}]+)\s*\}\}")


def parameters(control: dict[str, Any]) -> dict[str, str]:
    found = {}
    for param in control.get("params", []):
        if "select" in param:
            choices = "; ".join(param["select"].get("choice", []))
            found[param["id"]] = f"[Selection: {choices}]"
        else:
            found[param["id"]] = f"[Assignment: {param.get('label', 'organization-defined value')}]"
    return found


def fill(text: str, params: dict[str, str]) -> str:
    for _ in range(4):  # selections can contain further parameters
        text = INSERT.sub(lambda m: params.get(m[1], "[Assignment]"), text)
    return text


def prose(part: dict[str, Any], params: dict[str, str]) -> list[str]:
    label = next((p["value"] for p in part.get("props", []) if p["name"] == "label"), "")
    lines = [f"{label} {fill(part['prose'], params)}".strip()] if part.get("prose") else []
    for child in part.get("parts", []):
        lines += prose(child, params)
    return lines


def convert(control: dict[str, Any], family: str, baselines: dict[str, set[str]]) -> dict[str, Any]:
    params = parameters(control)
    parts = {p["name"]: p for p in control.get("parts", [])}
    return {
        "id": control["id"],
        "title": control["title"],
        "family": family,
        "statement": "\n".join(prose(parts["statement"], params)),
        "guidance": "\n".join(prose(parts["guidance"], params)) if "guidance" in parts else "",
        "baselines": [name for name, ids in baselines.items() if control["id"] in ids],
    }


def main(source: Path) -> None:
    catalog = json.loads((source / CATALOG).read_text())["catalog"]
    baselines = {}
    for name in ("LOW", "MODERATE", "HIGH"):
        profile = json.loads((source / BASELINE.format(name)).read_text())["profile"]
        included = profile["imports"][0]["include-controls"]
        baselines[name.lower()] = {i for group in included for i in group["with-ids"]}

    controls = []
    for group in catalog["groups"]:
        for control in group["controls"]:
            for item in (control, *control.get("controls", [])):
                withdrawn = any(
                    p["name"] == "status" and p["value"] == "withdrawn"
                    for p in item.get("props", [])
                )
                if not withdrawn:
                    converted = convert(item, group["title"], baselines)
                    if item is not control:
                        converted["title"] = f"{control['title']} | {item['title']}"
                    controls.append(converted)
    OUTPUT.write_text(
        json.dumps(
            {
                "source": "NIST SP 800-53 Rev. 5, OSCAL release",
                "version": catalog["metadata"]["version"],
                "controls": controls,
            },
            indent=1,
        )
        + "\n"
    )
    print(f"{len(controls)} controls written to {OUTPUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
