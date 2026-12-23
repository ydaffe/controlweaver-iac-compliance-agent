"""Small text edits to Dockerfiles."""

from __future__ import annotations

from ..parsers.dockerfile import instructions


def add_user(text: str, _address: str) -> str | None:
    """Switch to an unprivileged user just before the final stage starts its process."""
    body = instructions(text)
    last_from = max(i for i, item in enumerate(body) if item["op"] == "FROM")
    stage = body[last_from:]
    if any(item["op"] == "USER" for item in stage):
        return None  # someone chose root on purpose, so ask them
    lines = text.splitlines()
    start = next((int(str(i["line"])) for i in stage if i["op"] in ("CMD", "ENTRYPOINT")), None)
    lines.insert(len(lines) if start is None else start - 1, "USER 65532:65532")
    return "\n".join(lines) + "\n"
