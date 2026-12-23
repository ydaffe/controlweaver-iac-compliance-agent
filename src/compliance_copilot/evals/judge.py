"""Ask a model whether an explanation is faithful to its evidence.

Quotes are checked in code. The free-text explanation cannot be, so this uses a judge. Use a
different model from the one being judged, and read a sample yourself before trusting it.
"""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..agent.schema import Assessment
from ..catalog import Catalog
from ..models import Finding

SYSTEM = """You audit explanations of security findings. Split the explanation into claims. A
claim is supported only if the finding or a quoted control states it. General knowledge does not
count. Then rate how relevant the cited controls are to the finding: 0 unrelated, 1 loosely
related, 2 an assessor would cite them. Call SubmitVerdict."""


class SubmitVerdict(BaseModel):
    """Submit the verdict."""

    claims: int = Field(ge=1)
    supported: int = Field(ge=0)
    relevance: int = Field(ge=0, le=2)


class Verdict(BaseModel):
    faithfulness: float
    relevance: float


def judge(
    model: BaseChatModel, finding: Finding, assessment: Assessment, catalog: Catalog
) -> Verdict:
    controls = "\n\n".join(
        f"{c.label} {c.title}\n{c.statement}"
        for c in (catalog.get(i.control_id) for i in assessment.citations)
        if c
    )
    request = (
        f"Finding: {finding.title}. {finding.evidence}. {finding.rationale}\n\n"
        f"Cited controls:\n{controls}\n\nExplanation:\n{assessment.explanation}"
    )
    reply = model.bind_tools([SubmitVerdict]).invoke([SystemMessage(SYSTEM), HumanMessage(request)])
    calls = reply.tool_calls if isinstance(reply, AIMessage) else []
    if not calls:
        raise ValueError("the judge did not submit a verdict")
    verdict = SubmitVerdict(**calls[0]["args"])
    return Verdict(
        faithfulness=min(verdict.supported / verdict.claims, 1.0), relevance=verdict.relevance / 2
    )
