"""Resolve references to variables and locals whose values are literal in the same directory.

Anything that cannot be resolved stays an expression, and rules treat expressions as unknown.
"""

from __future__ import annotations

import re
from typing import Any

import hcl2

from .terraform import _clean

REFERENCE = re.compile(r"^\$\{\s*(var|local)\.([A-Za-z0-9_-]+)\s*\}$")


def collect(texts: list[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for text in texts:
        document = _clean(hcl2.loads(text if text.endswith("\n") else text + "\n"))
        for block in document.get("variable", []):
            for name, body in block.items():
                if "default" in body:
                    values[f"var.{name}"] = body["default"]
        for block in document.get("locals", []):
            for name, value in block.items():
                values[f"local.{name}"] = value
    return values


def resolve(value: Any, values: dict[str, Any], depth: int = 0) -> Any:
    if isinstance(value, dict):
        return {k: resolve(v, values, depth) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, values, depth) for v in value]
    if isinstance(value, str) and depth < 5 and (match := REFERENCE.match(value)):
        key = f"{match[1]}.{match[2]}"
        if key in values:
            return resolve(values[key], values, depth + 1)
    return value


def is_unknown(value: Any) -> bool:
    """True for an expression whose value is only known at plan time."""
    return isinstance(value, str) and "${" in value
