from compliance_copilot.catalog import load_catalog
from compliance_copilot.evals.retrieval import load_cases, score
from compliance_copilot.retrieval.retriever import Retriever
from compliance_copilot.retrieval.vocabulary import translate


def test_translates_engineering_terms():
    assert "transmission confidentiality" in translate("the site uses plain http")


def test_matches_whole_words_only():
    assert "remote access" not in translate("sshd_config_backup_x")


def test_unknown_topics_are_left_alone():
    assert translate("zebra") == ""


def test_vocabulary_improves_the_dev_split():
    def run(enabled: bool) -> float:
        retriever = Retriever(load_catalog(), use_vocabulary=enabled)
        return score(lambda q: [i for i, _ in retriever.rank(q)], load_cases("dev")).hit_at_5

    assert run(True) > run(False) + 0.2
