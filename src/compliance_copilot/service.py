"""Start, inspect and decide on runs. The CLI, API and MCP server all go through here."""

from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import BaseModel

from .agent.graph import RunState, Search, build
from .agent.model_fixer import ModelFixer
from .agent.tool_loop import ToolLoopAssessor
from .audit import AuditLog
from .catalog import load_catalog
from .llm import OFFLINE, load_model
from .policy import Denied, Principal, require_approve, require_start
from .publish import PublishError, create_branch, open_pull_request, write_files
from .retrieval.retriever import default_retriever
from .tracing import Tracer


class Settings(BaseModel):
    state_dir: Path = Path(".copilot")
    model: str = OFFLINE
    controls_mcp: str = ""  # MCP server to search instead of the built-in catalog
    publish_to: str = "files"  # files, branch or pull_request
    github_repository: str = ""
    allow_self_approval: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        names = {name: f"COPILOT_{name.upper()}" for name in cls.model_fields}
        return cls(**{k: os.environ[v] for k, v in names.items() if v in os.environ})  # type: ignore[arg-type]


class RunView(BaseModel):
    run_id: str
    status: str  # awaiting_approval, published, rejected, no_fixes or failed
    requested_by: str
    findings: int
    fixes: int
    needs_review: int
    report: str
    patch: str
    result: dict[str, Any] = {}


class NotFound(Exception):
    pass


class Service:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        settings.state_dir.mkdir(parents=True, exist_ok=True)
        self.audit = AuditLog(settings.state_dir / "audit.jsonl")
        connection = sqlite3.connect(settings.state_dir / "runs.db", check_same_thread=False)
        model = load_model(settings.model)
        search: Search = default_retriever().search
        if settings.controls_mcp:
            from .mcp_client import McpSearch

            search = McpSearch(settings.controls_mcp)
        self.graph = build(
            load_catalog(),
            search,
            self._publish,
            SqliteSaver(connection),
            ToolLoopAssessor(model, search) if model else None,
            ModelFixer(model) if model else None,
        )

    def _run_dir(self, run_id: str) -> Path:
        return self.settings.state_dir / "runs" / run_id

    def _config(self, run_id: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": run_id},
            "max_concurrency": 4,
            "callbacks": [Tracer(self._run_dir(run_id) / "trace.jsonl")],
        }

    def _publish(self, state: RunState) -> dict[str, Any]:
        result = write_files(state, self._run_dir(state["run_id"]))
        if self.settings.publish_to in ("branch", "pull_request"):
            result |= create_branch(state)
        if self.settings.publish_to == "pull_request":
            result |= open_pull_request(
                state,
                result["branch"],
                self.settings.github_repository,
                os.environ["GITHUB_TOKEN"],
            )
        return result

    def start(self, root: Path, principal: Principal) -> RunView:
        require_start(principal)
        if not root.is_dir():
            raise NotFound(f"{root} is not a directory")
        run_id = uuid.uuid4().hex[:12]
        self.audit.record(
            principal.subject, "start", run=run_id, root=str(root), model=self.settings.model
        )
        self.graph.invoke(
            {"run_id": run_id, "root": str(root.resolve()), "requested_by": principal.subject},
            self._config(run_id),
        )
        return self.get(run_id)

    def get(self, run_id: str) -> RunView:
        snapshot = self.graph.get_state(self._config(run_id))
        state: RunState = snapshot.values
        if not state:
            raise NotFound(f"no run {run_id}")
        fixes = state.get("fixes", {})
        return RunView(
            run_id=run_id,
            status=self._status(state, snapshot.next),
            requested_by=state["requested_by"],
            findings=len(state.get("scan", {}).get("findings", [])),
            fixes=len(fixes.get("fixes", [])),
            needs_review=sum(a["status"] != "grounded" for a in state.get("assessments", [])),
            report=state.get("report", ""),
            patch=fixes.get("patch", ""),
            result=state.get("result", {}),
        )

    @staticmethod
    def _status(state: RunState, pending: tuple[str, ...]) -> str:
        if pending == ("approval",):
            return "awaiting_approval"
        if pending:
            return "failed"
        if "result" in state:
            return "published"
        return "rejected" if "decision" in state else "no_fixes"

    def decide(
        self, run_id: str, principal: Principal, approved: bool, comment: str = ""
    ) -> RunView:
        run = self.get(run_id)
        if run.status != "awaiting_approval":
            raise Denied(f"run {run_id} is {run.status}, not awaiting approval")
        try:
            require_approve(principal, run.requested_by, self.settings.allow_self_approval)
        except Denied as error:
            self.audit.record(principal.subject, "denied", run=run_id, reason=str(error))
            raise
        action = "approve" if approved else "reject"
        self.audit.record(principal.subject, action, run=run_id, comment=comment)
        decision = {"approved": approved, "approver": principal.subject, "comment": comment}
        return self._resume(run_id, principal, Command(resume=decision))

    def retry(self, run_id: str, principal: Principal) -> RunView:
        """Finish an approved run whose publishing step failed. The approval still stands."""
        require_start(principal)
        if (run := self.get(run_id)).status != "failed":
            raise Denied(f"run {run_id} is {run.status}, only failed runs can be retried")
        self.audit.record(principal.subject, "retry", run=run_id)
        return self._resume(run_id, principal, None)

    def _resume(self, run_id: str, principal: Principal, value: Any) -> RunView:
        try:
            self.graph.invoke(value, self._config(run_id))
        except PublishError as error:
            self.audit.record(principal.subject, "publish_failed", run=run_id, reason=str(error))
            raise
        final = self.get(run_id)
        if final.status == "published":
            self.audit.record(principal.subject, "publish", run=run_id, result=final.result)
        return final
