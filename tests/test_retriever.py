from compliance_copilot.retrieval.retriever import default_retriever, fuse


def test_fusion_rewards_agreement():
    assert fuse([["a", "b"], ["b", "c"]])[0][0] == "b"


def test_finds_the_obvious_control():
    found = [e.label for e in default_retriever().search("protect information at rest", 5)]
    assert "SC-28" in found


def test_results_are_unique():
    found = [e.control_id for e in default_retriever().search("audit records", 20)]
    assert len(found) == len(set(found)) == 20
