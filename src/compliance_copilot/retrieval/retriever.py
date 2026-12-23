"""Hybrid retrieval: keyword and vector rankings joined with reciprocal rank fusion."""

from __future__ import annotations

from collections import defaultdict
from enum import StrEnum
from functools import lru_cache

from pydantic import BaseModel

from ..catalog import Catalog, Control, load_catalog
from .bm25 import BM25
from .chunks import Strategy, chunk_catalog
from .embed import Embedder, LsaEmbedder
from .rerank import rerank
from .store import MemoryStore, VectorStore
from .vocabulary import translate

RRF_K = 60  # the constant from the original RRF paper
POOL = 50


class Mode(StrEnum):
    KEYWORD = "keyword"
    VECTOR = "vector"
    HYBRID = "hybrid"


class Evidence(BaseModel):
    """A retrieved control. The agent may only cite controls it was given as evidence."""

    control_id: str
    label: str
    title: str
    statement: str
    baselines: list[str]
    score: float

    @classmethod
    def of(cls, control: Control, score: float) -> Evidence:
        return cls(
            control_id=control.id,
            label=control.label,
            title=control.title,
            statement=control.statement,
            baselines=control.baselines,
            score=round(score, 5),
        )


def fuse(rankings: list[list[str]]) -> list[tuple[str, float]]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] += 1 / (RRF_K + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))


class Retriever:
    def __init__(
        self,
        catalog: Catalog,
        strategy: Strategy = Strategy.SPLIT,
        mode: Mode = Mode.HYBRID,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        use_vocabulary: bool = True,
        use_rerank: bool = True,
    ) -> None:
        self.catalog, self.mode, self.use_vocabulary = catalog, mode, use_vocabulary
        self.use_rerank = use_rerank
        self.chunks = chunk_catalog(catalog, strategy)
        texts = [c.text for c in self.chunks]
        self.bm25 = BM25(texts)
        self.embedder = embedder or LsaEmbedder(texts)
        self.store = store or MemoryStore()
        self.store.add(self.embedder.embed(texts))

    def _controls(self, hits: list[tuple[int, float]]) -> list[str]:
        """Rank controls by their best chunk."""
        return list(dict.fromkeys(self.chunks[index].control_id for index, _ in hits))

    def _rankings(self, query: str) -> list[list[str]]:
        found = []
        if self.mode is not Mode.VECTOR:
            found.append(self._controls(self.bm25.search(query, POOL)))
        if self.mode is not Mode.KEYWORD:
            found.append(self._controls(self.store.search(self.embedder.embed([query])[0], POOL)))
        return found

    def rank(self, query: str) -> list[tuple[str, float]]:
        rankings = self._rankings(query)
        if self.use_vocabulary and (terms := translate(query)):
            rankings += self._rankings(terms)
        fused = fuse(rankings)
        return rerank(fused, self.catalog) if self.use_rerank else fused

    def search(self, query: str, k: int = 8) -> list[Evidence]:
        return [Evidence.of(self.catalog.controls[i], s) for i, s in self.rank(query)[:k]]


@lru_cache(maxsize=1)
def default_retriever() -> Retriever:
    return Retriever(load_catalog())
