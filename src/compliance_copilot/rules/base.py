"""Rule registry.

Rules are deterministic, so detection never depends on a model. They deliberately do not name
NIST controls: choosing controls is the agent's job, and the expected answers live in the evals.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from ..models import Finding, Platform, Resource, Severity


@dataclass(frozen=True)
class Hit:
    evidence: str
    part: str = ""
    line: int | None = None


@dataclass(frozen=True)
class Context:
    """Every resource in the scan, for rules that look at more than one."""

    resources: list[Resource] = field(default_factory=list)

    def of_type(self, *types: str) -> list[Resource]:
        return [r for r in self.resources if r.type in types]


Check = Callable[[Resource, Context], Iterable[Hit]]


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: Severity
    platform: Platform
    types: frozenset[str]
    rationale: str
    check: Check

    def run(self, resource: Resource, context: Context) -> list[Finding]:
        if resource.platform is not self.platform or resource.type not in self.types:
            return []
        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                platform=self.platform,
                address=f"{resource.address}/{hit.part}" if hit.part else resource.address,
                path=resource.path,
                line=hit.line or resource.line,
                evidence=hit.evidence,
                rationale=self.rationale,
                editable=resource.editable,
            )
            for hit in self.check(resource, context)
        ]


RULES: dict[str, Rule] = {}


def rule(
    id: str,
    title: str,
    severity: Severity,
    platform: Platform,
    types: Iterable[str],
    rationale: str,
) -> Callable[[Check], Check]:
    def register(check: Check) -> Check:
        if id in RULES:
            raise ValueError(f"duplicate rule id {id}")
        RULES[id] = Rule(id, title, severity, platform, frozenset(types), rationale, check)
        return check

    return register
