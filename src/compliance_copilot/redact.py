"""Remove likely secrets from text before it leaves the process."""

from __future__ import annotations

import re

MASK = "[REDACTED]"
PATTERNS = [
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
]
# name = "value", name: value, NAME=value. References such as var.x or ${X} are not secrets.
ASSIGNMENT = re.compile(
    r"""(?ix)
    ([\w-]*(?:password|passwd|secret|token|api_?key|private_?key|access_?key)["']?\s*[:=]\s*)
    (?!["']?(?:\$|var\.|local\.|data\.|module\.|true\b|false\b|null\b|\{|\[))
    (?:"[^"\n]+"|'[^'\n]+'|[^\s"',}]+)
    """
)
ENV_VALUE = re.compile(
    r"(?im)(name:\s*[\"']?\w*(?:password|passwd|secret|token|api_?key|access_?key)[\"']?\s*\n"
    r"\s*value:\s*)(\S.*)$"
)


def redact(text: str) -> str:
    for pattern in PATTERNS:
        text = pattern.sub(MASK, text)
    text = ASSIGNMENT.sub(rf"\1{MASK}", text)
    return ENV_VALUE.sub(rf"\1{MASK}", text)
