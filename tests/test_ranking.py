from helpers import scan_text

from compliance_copilot.agent.ranking import assess, first_quote, query_for
from compliance_copilot.agent.verify import verify
from compliance_copilot.catalog import load_catalog
from compliance_copilot.retrieval.retriever import default_retriever


def test_offline_assessments_are_always_grounded():
    text = 'resource "aws_db_instance" "d" {\n  password = "x"\n  publicly_accessible = true\n}\n'
    for finding in scan_text(text, "main.tf"):
        evidence = default_retriever().search(query_for(finding))
        result = verify(assess(finding, evidence), {e.control_id for e in evidence}, load_catalog())
        assert result.status == "grounded", result.problems


def test_every_control_has_a_quotable_sentence():
    for control in load_catalog().controls.values():
        assert first_quote(control.statement) in control.statement


def test_quotes_do_not_stop_inside_a_parameter():
    for control in load_catalog().controls.values():
        quote = first_quote(control.statement)
        # SC-30(3) has a stray bracket in NIST's own text, so only count unclosed ones.
        assert quote.count("[") <= quote.count("]"), (control.label, quote)
