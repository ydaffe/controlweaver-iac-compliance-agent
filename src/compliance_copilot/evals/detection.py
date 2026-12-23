"""Score the scanner on a small labeled corpus: one vulnerable system and one hardened one.

The corpus was written together with the rules, so this guards against regressions. It says
little about accuracy on other people's code.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from ..scanner import scan

CORPUS = Path(__file__).parent / "data/corpus"


class DetectionScore(BaseModel):
    precision: float
    recall: float
    missed: list[str]
    false_alarms: list[str]


def score_detection() -> DetectionScore:
    raw = json.loads((CORPUS / "expected.json").read_text("utf-8"))
    expected = {(path, rule) for path, rules in raw.items() for rule in rules}
    found = {(f.path, f.rule_id) for f in scan(CORPUS / "vulnerable").findings}
    noise = {(f"hardened/{f.path}", f.rule_id) for f in scan(CORPUS / "hardened").findings}
    correct = expected & found
    reported = len(found) + len(noise)
    return DetectionScore(
        precision=round(len(correct) / reported, 3) if reported else 0.0,
        recall=round(len(correct) / len(expected), 3),
        missed=sorted(f"{p} {r}" for p, r in expected - found),
        false_alarms=sorted(f"{p} {r}" for p, r in (found - expected) | noise),
    )
