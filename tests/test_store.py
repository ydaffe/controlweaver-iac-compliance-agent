import numpy as np

from compliance_copilot.retrieval.store import MemoryStore


def test_nearest_first_across_batches():
    store = MemoryStore()
    store.add(np.array([[1, 0]], dtype=np.float32))
    store.add(np.array([[0, 1]], dtype=np.float32))
    assert store.search(np.array([0.1, 0.9], dtype=np.float32), 2)[0][0] == 1


def test_empty_store():
    assert MemoryStore().search(np.zeros(2, dtype=np.float32), 3) == []
