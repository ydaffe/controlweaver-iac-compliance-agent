import pytest
from fakes import ScriptedModel, call
from helpers import scan_text
from langchain_core.messages import AIMessage

from compliance_copilot.agent.schema import Assessment, Citation
from compliance_copilot.catalog import load_catalog
from compliance_copilot.evals.judge import judge


def verdict(reply):
    finding = scan_text("FROM python:3.13.1\n", "Dockerfile")[0]
    assessment = Assessment(
        rule_id="DKR001",
        citations=[Citation(control_id="ac-6", quote="")],
        explanation="It runs as root.",
        source="model",
    )
    model = ScriptedModel(replies=[reply], sent=[])
    return judge(model, finding, assessment, load_catalog()), model


def test_scores_are_shares():
    result, model = verdict(call("SubmitVerdict", claims=4, supported=3, relevance=1))
    assert (result.faithfulness, result.relevance) == (0.75, 0.5)
    assert "AC-6 Least Privilege" in model.sent[0]


def test_a_missing_verdict_is_an_error_not_a_pass():
    with pytest.raises(ValueError, match="verdict"):
        verdict(AIMessage("Looks good!"))
