from compliance_copilot.agent.schema import Assessment, Citation
from compliance_copilot.agent.verify import verify
from compliance_copilot.catalog import load_catalog

QUOTE = "Employ the principle of least privilege"


def run(*citations: tuple[str, str], seen=("ac-6",)) -> Assessment:
    assessment = Assessment(
        rule_id="R",
        citations=[Citation(control_id=i, quote=q) for i, q in citations],
        explanation="",
        source="model",
    )
    return verify(assessment, set(seen), load_catalog())


def test_exact_quote_from_evidence_is_grounded():
    result = run(("AC-6", QUOTE))
    assert (result.status, result.citations[0].control_id) == ("grounded", "ac-6")


def test_invented_controls_are_dropped():
    result = run(("AC-6", QUOTE), ("AC-99", QUOTE))
    assert [c.control_id for c in result.citations] == ["ac-6"]
    assert "not a NIST" in result.problems[0]


def test_real_controls_that_were_not_retrieved_are_dropped():
    assert "not in the retrieved evidence" in run(("AC-6", QUOTE), seen=()).problems[0]


def test_paraphrased_quotes_are_dropped():
    result = run(("AC-6", "Always use the principle of least privilege"))
    assert result.citations == []
    assert "not in the control statement" in result.problems[0]


def test_short_quotes_prove_nothing():
    assert "too short" in run(("AC-6", "the")).problems[0]


def test_an_empty_answer_needs_review():
    assert run().status == "needs_review"
