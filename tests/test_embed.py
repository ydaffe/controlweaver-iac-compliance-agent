import numpy as np

from compliance_copilot.retrieval.embed import LsaEmbedder

CORPUS = [
    "encrypt data at rest with keys",
    "encrypt keys and data",
    "review audit logs",
    "audit logs are kept",
]


def test_vectors_are_unit_length_and_repeatable():
    one, two = LsaEmbedder(CORPUS, 2).embed(CORPUS), LsaEmbedder(CORPUS, 2).embed(CORPUS)
    assert np.allclose(np.linalg.norm(one, axis=1), 1)
    assert np.allclose(one, two)


def test_similar_texts_are_closer():
    a, b, other = LsaEmbedder(CORPUS, 2).embed(["encrypt data", "encrypt keys", "audit logs"])
    assert a @ b > a @ other
