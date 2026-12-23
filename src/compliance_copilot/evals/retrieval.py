"""Score the retriever on plain-language questions.

Tune on the `dev` split only. The `test` split is for reporting.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from importlib.resources import files

from pydantic import BaseModel

from .metrics import hit_at, mean, ndcg_at, recall_at, reciprocal_rank


class Case(BaseModel):
    split: str
    query: str
    controls: set[str]


class RetrievalScore(BaseModel):
    cases: int
    hit_at_5: float
    recall_at_10: float
    mrr: float
    ndcg_at_10: float


def load_cases(split: str) -> list[Case]:
    text = files("compliance_copilot").joinpath("evals/data/retrieval.jsonl").read_text("utf-8")
    return [c for c in (Case(**json.loads(line)) for line in text.splitlines()) if c.split == split]


def score(rank: Callable[[str], list[str]], cases: list[Case]) -> RetrievalScore:
    rows = [(rank(c.query), c.controls) for c in cases]
    return RetrievalScore(
        cases=len(rows),
        hit_at_5=round(mean([hit_at(r, c, 5) for r, c in rows]), 3),
        recall_at_10=round(mean([recall_at(r, c, 10) for r, c in rows]), 3),
        mrr=round(mean([reciprocal_rank(r, c) for r, c in rows]), 3),
        ndcg_at_10=round(mean([ndcg_at(r, c, 10) for r, c in rows]), 3),
    )
