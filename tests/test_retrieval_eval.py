from compliance_copilot.catalog import load_catalog
from compliance_copilot.evals.retrieval import load_cases, score


def test_every_label_is_a_real_control():
    catalog = load_catalog()
    for split in ("dev", "test"):
        for case in load_cases(split):
            assert case.controls <= set(catalog.controls), case.query


def test_splits_do_not_overlap():
    dev, test = load_cases("dev"), load_cases("test")
    assert len(dev) == len(test) == 25
    assert not {c.query for c in dev} & {c.query for c in test}


def test_a_perfect_ranker_scores_one():
    answers = {c.query: sorted(c.controls) for c in load_cases("dev")}
    result = score(lambda q: answers[q], load_cases("dev"))
    assert (result.hit_at_5, result.mrr, result.ndcg_at_10) == (1, 1, 1)
