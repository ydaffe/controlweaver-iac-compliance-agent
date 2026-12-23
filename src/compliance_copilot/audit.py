"""An append-only audit log. Each entry includes the hash of the one before it.

Editing or removing an entry breaks the chain. Someone who can rewrite the whole file can still
rebuild it, so ship entries to separate storage for real protection.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

START = "0" * 64


def _digest(entry: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text("utf-8").splitlines()]

    def record(self, actor: str, action: str, **details: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            handle.seek(0)
            lines = handle.read().splitlines()
            entry = {
                "time": datetime.now(UTC).isoformat(timespec="seconds"),
                "actor": actor,
                "action": action,
                "details": details,
                "previous": json.loads(lines[-1])["hash"] if lines else START,
            }
            handle.write(json.dumps({**entry, "hash": _digest(entry)}) + "\n")

    def verify(self) -> int | None:
        """The number of the first bad entry, or None if the chain is intact."""
        previous = START
        for number, stored in enumerate(self.entries(), 1):
            entry = {k: v for k, v in stored.items() if k != "hash"}
            if entry["previous"] != previous or stored["hash"] != _digest(entry):
                return number
            previous = stored["hash"]
        return None
