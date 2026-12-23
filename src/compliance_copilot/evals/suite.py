"""Run every eval, compare with the committed baseline, and fail on a regression."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..agent.graph import RunState
from ..agent.schema import Assessment
from ..agent.tool_loop import ToolLoopAssessor
from ..catalog import load_catalog
from ..llm import load_model
from ..models import Finding
from ..retrieval.retriever import default_retriever
from .detection import score_detection
from .judge import judge
from .mapping import score_agent
from .metrics import mean
from .retrieval import load_cases, score

BASELINE = Path(__file__).parent / "data/baseline.json"
TOLERANCE = 0.02

# Hard floors. Unlike the baseline, these do not move when someone records new results.
FLOORS = {"detection.recall": 1.0, "detection.precision": 1.0, "mapping.grounded": 0.95}


def run(model_spec: str = "offline", judge_spec: str = "") -> dict[str, float]:
    retriever = default_retriever()
    model = load_model(model_spec)
    assessor = ToolLoopAssessor(model, retriever.search) if model else None
    detection = score_detection()
    mapping, fixes, state = score_agent(assessor)
    results = {
        "detection.precision": detection.precision,
        "detection.recall": detection.recall,
        "mapping.first_correct": mapping.first_correct,
        "mapping.any_correct": mapping.any_correct,
        "mapping.precision": mapping.precision,
        "mapping.grounded": mapping.grounded,
        "fixes.fixed": fixes.fixed,
    }
    for split in ("dev", "test"):
        scores = score(lambda q: [i for i, _ in retriever.rank(q)], load_cases(split))
        for name, value in scores.model_dump(exclude={"cases"}).items():
            results[f"retrieval.{split}.{name}"] = value
    if judge_spec and (judge_model := load_model(judge_spec)):
        results |= _judge(judge_model, state)
    return results


def _judge(model: Any, state: RunState) -> dict[str, float]:
    findings = {f["rule_id"]: Finding.model_validate(f) for f in state["scan"]["findings"]}
    verdicts = [
        judge(model, findings[a["rule_id"]], Assessment(**a), load_catalog())
        for a in state["assessments"]
    ]
    return {
        "judge.faithfulness": round(mean([v.faithfulness for v in verdicts]), 3),
        "judge.relevance": round(mean([v.relevance for v in verdicts]), 3),
    }


def regressions(results: dict[str, float], baseline: dict[str, float]) -> list[str]:
    problems = [
        f"{name} is {results[name]:.3f}, below the floor of {floor}"
        for name, floor in FLOORS.items()
        if results[name] < floor
    ]
    for name, old in baseline.items():
        if name not in results:
            problems.append(f"{name} was not measured")
        elif results[name] < old - TOLERANCE:
            problems.append(f"{name} fell from {old:.3f} to {results[name]:.3f}")
    return problems


def load_baseline() -> dict[str, float]:
    data: dict[str, float] = json.loads(BASELINE.read_text("utf-8"))
    return data
