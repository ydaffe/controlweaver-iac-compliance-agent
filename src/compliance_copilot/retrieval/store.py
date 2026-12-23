"""Vector search back ends."""

from __future__ import annotations

from typing import Protocol

import numpy as np

from .embed import Matrix


class VectorStore(Protocol):
    def add(self, vectors: Matrix) -> None: ...

    def search(self, vector: Matrix, k: int) -> list[tuple[int, float]]: ...


class MemoryStore:
    """Exact cosine search. About 2,000 chunks need nothing more."""

    def __init__(self) -> None:
        self.vectors: Matrix | None = None

    def add(self, vectors: Matrix) -> None:
        self.vectors = vectors if self.vectors is None else np.vstack([self.vectors, vectors])

    def search(self, vector: Matrix, k: int) -> list[tuple[int, float]]:
        if self.vectors is None:
            return []
        scores = self.vectors @ vector
        return [(int(i), float(scores[i])) for i in np.argsort(-scores, kind="stable")[:k]]
