"""Turn text into vectors."""

from __future__ import annotations

from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

Matrix = NDArray[np.float32]


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> Matrix: ...


class LsaEmbedder:
    """Latent semantic analysis fitted on the catalog itself.

    It needs no download, network or key, so tests and CI give the same result everywhere. It
    only knows words that appear in the catalog, so a hosted embedding model should beat it.
    """

    name = "lsa"

    def __init__(self, corpus: list[str], dimensions: int = 256) -> None:
        self.vectorizer = TfidfVectorizer(sublinear_tf=True, stop_words="english", min_df=2)
        weights = self.vectorizer.fit_transform(corpus)
        size = min(dimensions, min(weights.shape) - 1)
        self.svd = TruncatedSVD(n_components=size, random_state=0).fit(weights)

    def embed(self, texts: list[str]) -> Matrix:
        vectors = self.svd.transform(self.vectorizer.transform(texts))
        return np.asarray(normalize(vectors), dtype=np.float32)
