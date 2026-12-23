"""The offline assessor: cite the top-ranked controls. It is also the baseline to beat."""

from __future__ import annotations

import re

from ..models import Finding
from ..retrieval.retriever import Evidence
from .schema import Assessment, Citation
from .verify import MIN_QUOTE

TOP = 3


def query_for(finding: Finding) -> str:
    return f"{finding.title}. {finding.rationale}"


def first_quote(statement: str) -> str:
    """The first sentence long enough to verify."""
    for sentence in re.split(r"(?<=[.;:])\s+", statement):
        if len(sentence) >= MIN_QUOTE:
            return sentence
    return statement


def assess(finding: Finding, evidence: list[Evidence]) -> Assessment:
    top = evidence[:TOP]
    return Assessment(
        rule_id=finding.rule_id,
        citations=[Citation(control_id=e.control_id, quote=first_quote(e.statement)) for e in top],
        explanation=finding.rationale,
        source="ranking",
    )
