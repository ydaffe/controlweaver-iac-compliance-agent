"""Parse Dockerfiles into a list of instructions."""

from __future__ import annotations

import re

from ..models import Platform, Resource

INSTRUCTION = re.compile(r"^\s*([A-Za-z]+)\s+(.*)$", re.DOTALL)


def instructions(text: str) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    buffer: list[str] = []
    start = 0
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not buffer:
            start = number
        if line.rstrip().endswith("\\"):
            buffer.append(line.rstrip()[:-1])
            continue
        buffer.append(line)
        if match := INSTRUCTION.match(" ".join(part.strip() for part in buffer)):
            found.append({"op": match[1].upper(), "args": match[2].strip(), "line": start})
        buffer = []
    return found


def parse(path: str, text: str) -> list[Resource]:
    body = instructions(text)
    if not any(i["op"] == "FROM" for i in body):
        return []
    return [
        Resource(
            platform=Platform.DOCKERFILE, type="Dockerfile", name=path, path=path, line=1, body=body
        )
    ]
