"""Check that every citation is real. This is plain code, so a model cannot argue with it."""

from __future__ import annotations

import re

from ..catalog import Catalog
from .schema import Assessment, Citation

MIN_QUOTE = 15


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def check_citation(citation: Citation, seen: set[str], catalog: Catalog) -> str | None:
    control = catalog.get(citation.control_id)
    if control is None:
        return f"{citation.control_id} is not a NIST 800-53 Rev. 5 control"
    if control.id not in seen:
        return f"{control.label} was not in the retrieved evidence"
    quote = _plain(citation.quote)
    if len(quote) < MIN_QUOTE:
        return f"the quote for {control.label} is too short to verify"
    if quote not in _plain(control.statement):
        return f"the quote for {control.label} is not in the control statement"
    return None


def verify(assessment: Assessment, seen: set[str], catalog: Catalog) -> Assessment:
    """Drop citations that fail. Grounded means every citation passed and at least one exists."""
    problems = []
    valid: dict[str, Citation] = {}
    for citation in assessment.citations:
        if problem := check_citation(citation, seen, catalog):
            problems.append(problem)
        else:
            control = catalog.get(citation.control_id)
            assert control is not None  # noqa: S101 - check_citation proved it
            valid.setdefault(control.id, citation.model_copy(update={"control_id": control.id}))
    if not assessment.citations:
        problems.append("no controls were cited")
    return assessment.model_copy(
        update={
            "citations": list(valid.values()),
            "problems": problems,
            "status": "needs_review" if problems else "grounded",
        }
    )
