"""API tokens. The file holds SHA-256 hashes, so reading it does not reveal a token.

    [{"subject": "ana", "role": "approver", "sha256": "..."}]

Create an entry with: python -m compliance_copilot.auth ana approver
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sys
from pathlib import Path

from pydantic import BaseModel

from .policy import Principal, Role


class TokenEntry(BaseModel):
    subject: str
    role: Role
    sha256: str


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class TokenStore:
    def __init__(self, entries: list[TokenEntry]) -> None:
        self.entries = entries

    @classmethod
    def load(cls, path: Path) -> TokenStore:
        return cls([TokenEntry(**e) for e in json.loads(path.read_text("utf-8"))])

    def authenticate(self, token: str) -> Principal | None:
        """Compare against every entry in constant time."""
        presented, match = digest(token), None
        for entry in self.entries:
            if hmac.compare_digest(entry.sha256, presented):
                match = Principal(subject=entry.subject, role=entry.role)
        return match


if __name__ == "__main__":
    new = secrets.token_urlsafe(32)
    entry = TokenEntry(subject=sys.argv[1], role=Role(sys.argv[2]), sha256=digest(new))
    print(f"Token, shown once: {new}\nEntry: {entry.model_dump_json()}")
