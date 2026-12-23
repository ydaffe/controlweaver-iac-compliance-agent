"""The agent as two LangGraph graphs.

    run:   scan -> assess (one branch per rule, in parallel) -> fix -> approval -> publish
    rule:  retrieve -> assess -> verify -> back to assess if a citation failed

One assessment covers every finding of a rule, so 40 containers that run as root cost one model
call. The run stops at `approval` until someone decides. Nothing is written before that.
"""

from __future__ import annotations

import operator
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt

from ..catalog import Catalog
from ..discovery import SourceFile, discover
from ..fixes.engine import FixResult, ModelFixer, draft_fixes
from ..models import Finding
from ..report import markdown
from ..retrieval.retriever import Evidence
from ..scanner import ScanResult, scan_files
from . import ranking
from .schema import Assessment
from .tool_loop import ToolLoopAssessor
from .verify import verify

MAX_ATTEMPTS = 3

Search = Callable[[str, int], list[Evidence]]
Publish = Callable[["RunState"], dict[str, Any]]


class RuleState(TypedDict, total=False):
    finding: dict[str, Any]
    source: str
    evidence: list[dict[str, Any]]
    seen: list[str]
    assessment: dict[str, Any]
    attempts: int


class RunState(TypedDict, total=False):
    """Plain JSON values, so any checkpointer can store a paused run."""

    run_id: str
    root: str
    requested_by: str
    files: list[dict[str, Any]]
    scan: dict[str, Any]
    assessments: Annotated[list[dict[str, Any]], operator.add]
    fixes: dict[str, Any]
    report: str
    decision: dict[str, Any]
    result: dict[str, Any]


class RuleGraph:
    def __init__(self, catalog: Catalog, search: Search, assessor: ToolLoopAssessor | None) -> None:
        self.catalog, self.search, self.assessor = catalog, search, assessor
        graph = StateGraph(RuleState)
        graph.add_node("retrieve", self.retrieve)
        graph.add_node("assess", self.assess)
        graph.add_node("verify", self.verify)
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "assess")
        graph.add_edge("assess", "verify")
        graph.add_conditional_edges("verify", self.after_verify, ["assess", END])
        self.graph = graph.compile()

    def retrieve(self, state: RuleState) -> RuleState:
        found = self.search(ranking.query_for(Finding.model_validate(state["finding"])), 8)
        return {
            "evidence": [e.model_dump() for e in found],
            "seen": [e.control_id for e in found],
            "attempts": 0,
        }

    def assess(self, state: RuleState) -> RuleState:
        finding = Finding.model_validate(state["finding"])
        evidence = [Evidence(**e) for e in state["evidence"]]
        attempts = state["attempts"] + 1
        seen = set(state["seen"])
        fallback = ""
        if self.assessor:
            problems = state["assessment"]["problems"] if "assessment" in state else []
            try:
                answer, shown = self.assessor.assess(finding, evidence, state["source"], problems)
                return {
                    "assessment": answer.model_copy(update={"attempts": attempts}).model_dump(),
                    "seen": sorted(seen | shown),
                    "attempts": attempts,
                }
            except Exception as error:  # an outage must not lose the run, but must be visible
                fallback = f"the model failed ({type(error).__name__}), so ranking was used"
        answer = ranking.assess(finding, evidence)
        answer = answer.model_copy(
            update={"attempts": attempts, "problems": [fallback] if fallback else []}
        )
        return {"assessment": answer.model_dump(), "attempts": attempts}

    def verify(self, state: RuleState) -> RuleState:
        before = Assessment(**state["assessment"])
        after = verify(before, set(state["seen"]), self.catalog)
        if before.problems:  # keep the note about a failed model
            after = after.model_copy(
                update={"problems": before.problems + after.problems, "status": "needs_review"}
            )
        return {"assessment": after.model_dump()}

    def after_verify(self, state: RuleState) -> str:
        answer = state["assessment"]
        retry = answer["source"] == "model" and answer["status"] == "needs_review"
        return "assess" if retry and state["attempts"] < MAX_ATTEMPTS else END


def build(
    catalog: Catalog,
    search: Search,
    publish: Publish,
    checkpointer: BaseCheckpointSaver[Any],
    assessor: ToolLoopAssessor | None = None,
    model_fixer: ModelFixer | None = None,
) -> Any:
    rule_graph = RuleGraph(catalog, search, assessor).graph

    def scan(state: RunState) -> RunState:
        files, skipped = discover(Path(state["root"]))
        result = scan_files(files, skipped)
        return {
            "files": [f.model_dump(mode="json") for f in files],
            "scan": result.model_dump(mode="json"),
        }

    def fan_out(state: RunState) -> list[Send] | str:
        texts = {f["path"]: f["text"] for f in state["files"]}
        first: dict[str, dict[str, Any]] = {}
        for finding in state["scan"]["findings"]:
            first.setdefault(finding["rule_id"], finding)
        if not first:
            return "fix"
        return [Send("assess", {"finding": f, "source": texts[f["path"]]}) for f in first.values()]

    def assess(state: RuleState) -> dict[str, Any]:
        return {"assessments": [rule_graph.invoke(state)["assessment"]]}

    def fix(state: RunState) -> RunState:
        files = [SourceFile(**f) for f in state["files"]]
        result = ScanResult(**state["scan"])
        fixes = draft_fixes(files, result.findings, model_fixer)
        assessments = {a["rule_id"]: Assessment(**a) for a in state.get("assessments", [])}
        report = markdown(result, assessments, fixes, catalog)
        return {"fixes": fixes.model_dump(mode="json"), "report": report}

    def after_fix(state: RunState) -> str:
        return "approval" if state["fixes"]["patch"] else END

    def approval(state: RunState) -> Command[Any]:
        decision = interrupt({"patch": state["fixes"]["patch"], "report": state["report"]})
        goto = "publish" if decision.get("approved") is True else END
        return Command(update={"decision": decision}, goto=goto)

    def publish_node(state: RunState) -> RunState:
        return {"result": publish(state)}

    graph = StateGraph(RunState)
    graph.add_node("scan", scan)
    graph.add_node("assess", assess, input_schema=RuleState)
    graph.add_node("fix", fix)
    graph.add_node("approval", approval, destinations=("publish", END))
    graph.add_node("publish", publish_node)
    graph.add_edge(START, "scan")
    graph.add_conditional_edges("scan", fan_out, ["assess", "fix"])
    graph.add_edge("assess", "fix")
    graph.add_conditional_edges("fix", after_fix, ["approval", END])
    graph.add_edge("publish", END)
    return graph.compile(checkpointer=checkpointer)


def fix_result(state: RunState) -> FixResult:
    return FixResult(**state["fixes"])
