from compliance_copilot.evals.suite import FLOORS, load_baseline, regressions


def test_small_changes_are_tolerated_and_drops_are_not():
    baseline = {**FLOORS, "retrieval.test.mrr": 0.80}
    assert regressions({**FLOORS, "retrieval.test.mrr": 0.79}, baseline) == []
    assert "fell from 0.800" in regressions({**FLOORS, "retrieval.test.mrr": 0.70}, baseline)[0]


def test_floors_hold_even_if_the_baseline_is_lowered():
    low = {name: 0.1 for name in FLOORS}
    assert len(regressions(low, low)) == len(FLOORS)


def test_a_metric_cannot_silently_disappear():
    assert "not measured" in regressions(dict(FLOORS), {"x": 1.0})[0]


def test_committed_baseline_meets_the_floors():
    assert regressions(load_baseline(), load_baseline()) == []
