"""Parse Terraform with python-hcl2 and normalise its output."""

from __future__ import annotations

import re
from typing import Any

import hcl2

from ..models import Platform, Resource


def _clean(value: Any) -> Any:
    """Drop parser bookkeeping and the quotes python-hcl2 keeps around strings."""
    if isinstance(value, dict):
        return {str(_clean(k)): _clean(v) for k, v in value.items() if k != "__is_block__"}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def _line_of(text: str, kind: str, type_: str, name: str) -> int:
    pattern = rf'^\s*{kind}\s+"?{re.escape(type_)}"?\s+"?{re.escape(name)}"?\s*\{{'
    match = re.search(pattern, text, re.MULTILINE)
    if not match:
        return 1
    start = match.start() + len(match.group()) - len(match.group().lstrip())
    return text.count("\n", 0, start) + 1


def parse(path: str, text: str) -> list[Resource]:
    document = _clean(hcl2.loads(text if text.endswith("\n") else text + "\n"))
    resources = []
    for kind in ("resource", "data"):
        for block in document.get(kind, []):
            for type_, named in block.items():
                for name, body in named.items():
                    resources.append(
                        Resource(
                            platform=Platform.TERRAFORM,
                            type=type_ if kind == "resource" else f"data.{type_}",
                            name=name,
                            path=path,
                            line=_line_of(text, kind, type_, name),
                            body=body,
                        )
                    )
    return resources
