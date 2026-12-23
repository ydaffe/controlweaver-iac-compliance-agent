"""Embeddings from any OpenAI-compatible endpoint, such as a LiteLLM gateway or vLLM."""

from __future__ import annotations

import httpx
import numpy as np

from .embed import Matrix


class GatewayEmbedder:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        batch: int = 64,
        client: httpx.Client | None = None,
    ) -> None:
        self.name, self.url, self.batch = model, f"{base_url.rstrip('/')}/embeddings", batch
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client = client or httpx.Client(timeout=60)
        self.client.headers.update(headers)

    def embed(self, texts: list[str]) -> Matrix:
        rows: list[list[float]] = []
        for start in range(0, len(texts), self.batch):
            response = self.client.post(
                self.url, json={"model": self.name, "input": texts[start : start + self.batch]}
            )
            response.raise_for_status()
            data = sorted(response.json()["data"], key=lambda item: item["index"])
            rows += [item["embedding"] for item in data]
        matrix = np.asarray(rows, dtype=np.float32)
        return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
