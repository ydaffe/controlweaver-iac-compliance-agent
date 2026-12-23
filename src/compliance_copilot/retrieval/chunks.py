"""Split controls into searchable chunks."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from ..catalog import Catalog, Control


class Strategy(StrEnum):
    STATEMENT = "statement"  # what the control requires, nothing else
    WHOLE = "whole"  # statement and guidance in one chunk
    SPLIT = "split"  # statement and guidance as two chunks


class Chunk(BaseModel):
    control_id: str
    text: str


def chunk_control(control: Control, strategy: Strategy) -> list[Chunk]:
    header = f"{control.title}\n"
    texts = {
        Strategy.STATEMENT: [control.statement],
        Strategy.WHOLE: [f"{control.statement}\n{control.guidance}"],
        Strategy.SPLIT: [control.statement, control.guidance],
    }[strategy]
    return [Chunk(control_id=control.id, text=header + t) for t in texts if t.strip()]


def chunk_catalog(catalog: Catalog, strategy: Strategy = Strategy.SPLIT) -> list[Chunk]:
    return [c for control in catalog.controls.values() for c in chunk_control(control, strategy)]
