"""What the agent produces for each rule that fired."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    control_id: str = Field(description="Control ID exactly as retrieved, for example ac-6")
    quote: str = Field(description="Words copied exactly from that control's statement")


class Assessment(BaseModel):
    rule_id: str
    citations: list[Citation]
    explanation: str
    source: Literal["ranking", "model"]
    status: Literal["grounded", "needs_review"] = "needs_review"
    problems: list[str] = []
    attempts: int = 1
