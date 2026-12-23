from compliance_copilot.retrieval.bm25 import BM25, tokenize


def test_tokenizer_matches_word_forms():
    assert tokenize("The backups") == tokenize("backup")


def test_rare_terms_outrank_common_ones():
    index = BM25(["access policy", "access encryption", "access review"])
    assert index.search("access encryption", 3)[0][0] == 1


def test_no_match_returns_nothing():
    assert BM25(["one", "two"]).search("zebra", 5) == []
