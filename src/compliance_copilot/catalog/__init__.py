"""The NIST 800-53 Rev. 5 control catalog."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files

from pydantic import BaseModel


class Control(BaseModel):
    id: str
    title: str
    family: str
    statement: str
    guidance: str
    baselines: list[str]

    @property
    def label(self) -> str:
        """`ac-6.1` is written AC-6(1) in the publication."""
        base, _, enhancement = self.id.upper().partition(".")
        return f"{base}({enhancement})" if enhancement else base


class Catalog:
    def __init__(self, version: str, controls: list[Control]) -> None:
        self.version = version
        self.controls = {c.id: c for c in controls}

    def get(self, control_id: str) -> Control | None:
        return self.controls.get(normalise_id(control_id))

    def __len__(self) -> int:
        return len(self.controls)


def normalise_id(text: str) -> str:
    """Accept AC-6(1), ac-6.1, AC-06 (01) and similar spellings."""
    match = re.fullmatch(r"\s*([A-Za-z]{2})-0*(\d+)\s*(?:[.(]\s*0*(\d+)\s*\)?)?\s*", text)
    if not match:
        return text.strip().lower()
    family, number, enhancement = match.groups()
    return f"{family.lower()}-{number}" + (f".{enhancement}" if enhancement else "")


@lru_cache(maxsize=1)
def load_catalog() -> Catalog:
    raw = json.loads(
        files("compliance_copilot").joinpath("data/nist_800_53_r5.json").read_text("utf-8")
    )
    return Catalog(raw["version"], [Control(**c) for c in raw["controls"]])
