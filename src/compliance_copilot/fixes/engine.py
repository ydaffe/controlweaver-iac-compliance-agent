"""Apply fixes one at a time and keep only those that a rescan confirms."""

from __future__ import annotations

import difflib
from collections.abc import Callable

from pydantic import BaseModel

from ..discovery import SourceFile
from ..models import Finding
from ..scanner import scan_files
from .templates import TEMPLATES


class Fix(BaseModel):
    finding_id: str
    rule_id: str
    path: str
    address: str
    source: str  # "template" or "model"
    caution: str = ""


class FixResult(BaseModel):
    fixes: list[Fix]
    unfixed: dict[str, str]  # finding id -> why
    changed: dict[str, str]  # path -> new text
    patch: str


# Receives the finding and the file's current text, returns the new text.
ModelFixer = Callable[[Finding, str], str | None]


def unified_diff(before: dict[str, str], after: dict[str, str]) -> str:
    """A patch that `git apply` accepts, including for files with no final newline."""
    parts: list[str] = []
    for path in sorted(after):
        if before[path] != after[path]:
            parts += difflib.unified_diff(
                before[path].splitlines(keepends=True),
                after[path].splitlines(keepends=True),
                f"a/{path}",
                f"b/{path}",
            )
    return "".join(
        part if part.endswith("\n") else f"{part}\n\\ No newline at end of file\n" for part in parts
    )


def _match_newlines(old: str, new: str) -> str:
    """Editors work with plain lines. Restore the file's own line endings."""
    if "\r\n" in old:
        new = new.replace("\r\n", "\n").replace("\n", "\r\n")
    return new if old.endswith("\n") else new.rstrip("\r\n")


def _rejection(files: dict[str, SourceFile], finding: Finding, new_text: str) -> str | None:
    """Why this change is not acceptable, or None if it is."""
    before = scan_files(list(files.values()))
    changed = {**files, finding.path: files[finding.path].model_copy(update={"text": new_text})}
    after = scan_files(list(changed.values()))
    if len(after.skipped) > len(before.skipped):
        return "the change breaks the file"
    if len(after.suppressed) > len(before.suppressed):
        return "the change silences the finding instead of fixing it"
    if after.resources < before.resources:
        return "the change removes a resource"
    remaining = {f.id for f in after.findings}
    if finding.id in remaining:
        return "the rescan still reports the finding"
    if remaining - {f.id for f in before.findings}:
        return "the change introduces a new finding"
    return None


def draft_fixes(
    files: list[SourceFile], findings: list[Finding], model_fixer: ModelFixer | None = None
) -> FixResult:
    original = {f.path: f.text for f in files}
    current = {f.path: f for f in files}
    fixes: list[Fix] = []
    unfixed: dict[str, str] = {}
    for finding in findings:
        if not finding.editable:
            unfixed[finding.id] = "rendered from a template, fix the source chart"
            continue
        text = current[finding.path].text
        template = TEMPLATES.get(finding.rule_id)
        new_text = template.edit(text, finding.address) if template else None
        source = "template"
        if new_text is None and model_fixer:
            new_text, source = model_fixer(finding, text), "model"
        if new_text is None:
            unfixed[finding.id] = "needs a decision from a person"
            continue
        new_text = _match_newlines(text, new_text)
        if reason := _rejection(current, finding, new_text):
            unfixed[finding.id] = f"rejected: {reason}"
            continue
        current[finding.path] = current[finding.path].model_copy(update={"text": new_text})
        fixes.append(
            Fix(
                finding_id=finding.id,
                rule_id=finding.rule_id,
                path=finding.path,
                address=finding.address,
                source=source,
                caution=template.caution if template and source == "template" else "",
            )
        )
    after = {path: file.text for path, file in current.items()}
    changed = {path: text for path, text in after.items() if text != original[path]}
    return FixResult(
        fixes=fixes, unfixed=unfixed, changed=changed, patch=unified_diff(original, after)
    )
