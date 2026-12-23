"""The offline assessor: cite the top-ranked controls. It is also the baseline to beat."""

from __future__ import annotations

from ..models import Finding
from ..retrieval.retriever import Evidence
from .schema import Assessment, Citation
from .verify import MIN_QUOTE

TOP = 3


def query_for(finding: Finding) -> str:
    return f"{finding.title}. {finding.rationale}"


def first_quote(statement: str) -> str:
    """The first sentence long enough to verify, never cut inside an [Assignment: ...]."""
    start = depth = 0
    for index, character in enumerate(statement):
        depth = max(depth + (character == "[") - (character == "]"), 0)
        ends = character == "\n" or statement[index : index + 2] in (". ", "; ")
        if ends and depth == 0:
            sentence = statement[start : index + 1].strip()
            if len(sentence) >= MIN_QUOTE:
                return sentence
            start = index + 1
    return statement[start:].strip() or statement


def assess(finding: Finding, evidence: list[Evidence]) -> Assessment:
    top = evidence[:TOP]
    return Assessment(
        rule_id=finding.rule_id,
        citations=[Citation(control_id=e.control_id, quote=first_quote(e.statement)) for e in top],
        explanation=finding.rationale,
        source="ranking",
    )
