"""Score the agent's choice of controls, and how well its answers are grounded.

`data/mapping.json` lists every control that an assessor could reasonably cite for a rule. These
labels are one person's judgment and have not been reviewed by an assessor.
"""

from __future__ import annotations

import json
from importlib.resources import files

from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from ..agent.graph import RunState, Search, build
from ..agent.schema import Assessment
from ..agent.tool_loop import ToolLoopAssessor
from ..catalog import load_catalog
from ..fixes.engine import FixResult
from ..retrieval.retriever import default_retriever
from .detection import CORPUS
from .metrics import mean


class MappingScore(BaseModel):
    rules: int
    first_correct: float  # the first citation is acceptable
    any_correct: float  # at least one citation is acceptable
    precision: float  # share of citations that are acceptable
    grounded: float  # share of answers where every citation passed verification
    wrong: list[str]


class FixScore(BaseModel):
    findings: int
    fixed: float  # share of all findings with a verified fix
    rejected: int  # fixes that the rescan refused


def labels() -> dict[str, set[str]]:
    path = files("compliance_copilot").joinpath("evals/data/mapping.json")
    return {k: set(v) for k, v in json.loads(path.read_text("utf-8")).items()}


def score_mapping(assessments: list[Assessment]) -> MappingScore:
    expected = labels()
    cited = {a.rule_id: [c.control_id for c in a.citations] for a in assessments}
    first = [float(bool(expected[r] & set(ids[:1]))) for r, ids in cited.items()]
    shares = [mean([float(c in expected[r]) for c in ids]) for r, ids in cited.items()]
    return MappingScore(
        rules=len(cited),
        first_correct=round(mean(first), 3),
        any_correct=round(mean([float(s > 0) for s in shares]), 3),
        precision=round(mean(shares), 3),
        grounded=round(mean([float(a.status == "grounded") for a in assessments]), 3),
        wrong=sorted(f"{r}: {', '.join(i)}" for r, i in cited.items() if not expected[r] & set(i)),
    )


def score_agent(
    assessor: ToolLoopAssessor | None = None, search: Search | None = None
) -> tuple[MappingScore, FixScore, RunState]:
    """Run the real agent over the vulnerable corpus, up to the approval step."""
    graph = build(
        load_catalog(),
        search or default_retriever().search,
        lambda state: {},  # the run never gets past approval
        MemorySaver(),
        assessor,
    )
    state = graph.invoke(
        {"run_id": "eval", "root": str(CORPUS / "vulnerable")},
        {"configurable": {"thread_id": "eval"}, "max_concurrency": 4},
    )
    fixes = FixResult(**state["fixes"])
    total = len(state["scan"]["findings"])
    fix_score = FixScore(
        findings=total,
        fixed=round(len(fixes.fixes) / total, 3),
        rejected=sum(reason.startswith("rejected") for reason in fixes.unfixed.values()),
    )
    return score_mapping([Assessment(**a) for a in state["assessments"]]), fix_score, state
