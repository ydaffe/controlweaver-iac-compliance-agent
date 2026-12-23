import pytest

from compliance_copilot.evals.metrics import hit_at, ndcg_at, recall_at, reciprocal_rank

RANKED = ["x", "a", "y", "b"]


def test_recall_and_hit():
    assert recall_at(RANKED, {"a", "b"}, 2) == 0.5
    assert hit_at(RANKED, {"b"}, 3) == 0
    assert hit_at(RANKED, {"b"}, 4) == 1


def test_reciprocal_rank():
    assert reciprocal_rank(RANKED, {"a", "b"}) == 0.5
    assert reciprocal_rank(RANKED, {"z"}) == 0


def test_ndcg_is_one_for_a_perfect_ranking():
    assert ndcg_at(["a", "b", "x"], {"a", "b"}, 3) == pytest.approx(1)
    assert 0 < ndcg_at(RANKED, {"a", "b"}, 4) < 1
