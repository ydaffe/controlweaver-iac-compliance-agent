from compliance_copilot.catalog import load_catalog
from compliance_copilot.evals.retrieval import load_cases, score
from compliance_copilot.retrieval.rerank import rerank
from compliance_copilot.retrieval.retriever import Retriever


def test_parent_overtakes_a_crowd_of_enhancements():
    ranked = [("ra-5.10", 0.030), ("ra-5.3", 0.029), ("ra-5", 0.020)]
    assert rerank(ranked, load_catalog())[0][0] == "ra-5"


def test_parent_is_added_when_only_enhancements_matched():
    assert "ac-17" in dict(rerank([("ac-17.3", 0.03)], load_catalog()))


def test_reranking_improves_the_dev_split():
    def run(enabled: bool) -> float:
        retriever = Retriever(load_catalog(), use_rerank=enabled)
        return score(lambda q: [i for i, _ in retriever.rank(q)], load_cases("dev")).mrr

    assert run(True) > run(False)
