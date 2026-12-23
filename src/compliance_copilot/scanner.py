"""Run every rule over every file in a directory."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import BaseModel

from .discovery import Skipped, SourceFile, discover
from .models import Finding, Platform, Resource
from .parsers import dockerfile, kubernetes, terraform, variables
from .rules import RULES, Context
from .suppressions import Suppressed
from .suppressions import apply as apply_suppressions


class ScanResult(BaseModel):
    findings: list[Finding]
    suppressed: list[Suppressed]
    skipped: list[Skipped]
    files: int
    resources: int


def _parse(file: SourceFile) -> list[Resource]:
    parser = {
        Platform.TERRAFORM: terraform.parse,
        Platform.KUBERNETES: kubernetes.parse,
        Platform.DOCKERFILE: dockerfile.parse,
    }[file.platform]
    return parser(file.path, file.text)


def _resolve_variables(files: list[SourceFile], resources: list[Resource]) -> None:
    """Terraform variables are scoped to a directory, so resolve them per directory."""
    texts: dict[str, list[str]] = defaultdict(list)
    for file in files:
        if file.platform is Platform.TERRAFORM:
            texts[str(PurePosixPath(file.path).parent)].append(file.text)
    values: dict[str, dict[str, Any]] = {d: variables.collect(t) for d, t in texts.items()}
    for resource in resources:
        if resource.platform is Platform.TERRAFORM:
            directory = str(PurePosixPath(resource.path).parent)
            resource.body = variables.resolve(resource.body, values[directory])


def scan_files(files: list[SourceFile], skipped: list[Skipped] | None = None) -> ScanResult:
    skipped = list(skipped or [])
    resources: list[Resource] = []
    parsed: list[SourceFile] = []
    for file in files:
        try:
            resources.extend(_parse(file))
            parsed.append(file)
        except Exception as error:  # a broken file must not stop the scan
            reason = f"could not parse: {type(error).__name__}"
            skipped.append(Skipped(path=file.path, reason=reason))
    _resolve_variables(parsed, resources)
    context = Context(resources)
    findings = [f for r in resources for rule in RULES.values() for f in rule.run(r, context)]
    findings.sort(key=lambda f: (-f.severity.rank, f.path, f.line, f.rule_id, f.address))
    findings, suppressed = apply_suppressions(findings, {f.path: f.text for f in files})
    return ScanResult(
        findings=findings,
        suppressed=suppressed,
        skipped=skipped,
        files=len(parsed),
        resources=len(resources),
    )


def scan(root: Path) -> ScanResult:
    return scan_files(*discover(root))
