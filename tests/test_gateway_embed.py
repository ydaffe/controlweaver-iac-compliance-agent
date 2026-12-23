import json

import httpx
import numpy as np

from compliance_copilot.retrieval.gateway_embed import GatewayEmbedder


def test_batches_and_restores_order():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        calls.append((request.headers["authorization"], len(texts)))
        data = [{"index": i, "embedding": [len(t), 1.0]} for i, t in enumerate(texts)]
        return httpx.Response(200, json={"data": data[::-1]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    embedder = GatewayEmbedder("http://gw/v1/", "m", "key", batch=2, client=client)
    vectors = embedder.embed(["a", "bbb", "cc"])
    assert calls == [("Bearer key", 2), ("Bearer key", 1)]
    assert np.allclose(vectors[:, 0] / vectors[:, 1], [1, 3, 2])
