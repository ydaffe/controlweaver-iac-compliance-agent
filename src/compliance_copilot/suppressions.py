"""Inline exceptions: `# copilot:ignore RULE_ID reason for the exception`.

A reason is required, and every exception stays visible in the report.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from .models import Finding

MARKER = re.compile(r"#\s*copilot:ignore\s+([A-Z0-9]+)(?:[ \t]+(\S.*))?")


class Suppressed(BaseModel):
    finding: Finding
    reason: str


def apply(findings: list[Finding], text: dict[str, str]) -> tuple[list[Finding], list[Suppressed]]:
    """A marker counts on the finding's own line or in the comment lines directly above it."""
    active: list[Finding] = []
    suppressed: list[Suppressed] = []
    for finding in findings:
        reason = _reason(finding, text.get(finding.path, "").splitlines())
        if reason:
            suppressed.append(Suppressed(finding=finding, reason=reason))
        else:
            active.append(finding)
    return active, suppressed


def _reason(finding: Finding, lines: list[str]) -> str | None:
    index = finding.line - 1
    candidates = [lines[index]] if 0 <= index < len(lines) else []
    index -= 1
    while 0 <= index < len(lines) and lines[index].lstrip().startswith("#"):
        candidates.append(lines[index])
        index -= 1
    for line in candidates:
        for rule_id, reason in MARKER.findall(line):
            if rule_id == finding.rule_id and reason:
                return str(reason).strip()
    return None
