"""Record how long each step took and how many tokens it used, as JSON lines.

LangGraph also sends traces to LangSmith when its environment variables are set. This local file
works in networks where that is not allowed. It never holds prompts or file content.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

STEPS = {"scan", "retrieve", "assess", "verify", "fix", "publish"}


class Tracer(BaseCallbackHandler):
    def __init__(self, path: Path) -> None:
        self.path = path
        self.started: dict[UUID, tuple[str, float]] = {}
        self.lock = threading.Lock()

    def _begin(self, run_id: UUID, name: str) -> None:
        self.started[run_id] = (name, time.perf_counter())

    def _finish(self, run_id: UUID, **extra: Any) -> None:
        if (begun := self.started.pop(run_id, None)) is None:
            return
        name, start = begun
        event = {"step": name, "ms": round((time.perf_counter() - start) * 1000, 1), **extra}
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event) + "\n")

    def on_chain_start(self, serialized: Any, inputs: Any, *, run_id: UUID, **kw: Any) -> None:
        if kw.get("name") in STEPS:
            self._begin(run_id, kw["name"])

    def on_chain_end(self, outputs: Any, *, run_id: UUID, **kw: Any) -> None:
        self._finish(run_id)

    def on_chain_error(self, error: BaseException, *, run_id: UUID, **kw: Any) -> None:
        self._finish(run_id, error=type(error).__name__)

    def on_chat_model_start(
        self, serialized: Any, messages: Any, *, run_id: UUID, **kw: Any
    ) -> None:
        self._begin(run_id, "model")

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kw: Any) -> None:
        message = getattr(response.generations[0][0], "message", None)
        usage = getattr(message, "usage_metadata", None) or {}
        self._finish(
            run_id,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
        )

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kw: Any) -> None:
        self._finish(run_id, error=type(error).__name__)
