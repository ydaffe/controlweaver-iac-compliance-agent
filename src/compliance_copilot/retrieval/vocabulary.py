"""Bridge the gap between how engineers and NIST name the same thing.

An engineer writes "plain http". The catalog says "transmission confidentiality and integrity".
Without help neither keyword search nor an embedding fitted on the catalog can connect the two.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files


@lru_cache(maxsize=1)
def _entries() -> list[tuple[re.Pattern[str], str]]:
    path = files("compliance_copilot").joinpath("retrieval/vocabulary.json")
    raw: dict[str, str] = json.loads(path.read_text("utf-8"))
    return [(re.compile(rf"\b(?:{p})\b", re.IGNORECASE), terms) for p, terms in raw.items()]


def translate(query: str) -> str:
    """The catalog's own terms for what the query talks about, or an empty string."""
    return " ".join(terms for pattern, terms in _entries() if pattern.search(query))
