from compliance_copilot.agent.schema import Assessment, Citation
from compliance_copilot.catalog import load_catalog
from compliance_copilot.evals.mapping import labels, score_agent, score_mapping
from compliance_copilot.rules import RULES


def test_labels_cover_every_rule_with_real_controls():
    assert set(labels()) == set(RULES)
    assert set().union(*labels().values()) <= set(load_catalog().controls)


def test_wrong_answers_lower_the_score():
    def answer(rule: str, *controls: str) -> Assessment:
        citations = [Citation(control_id=c, quote="") for c in controls]
        return Assessment(
            rule_id=rule, citations=citations, explanation="", source="model", status="grounded"
        )

    result = score_mapping([answer("TF006", "sc-28", "pe-1"), answer("TF011", "pe-1")])
    assert (result.any_correct, result.precision) == (0.5, 0.25)
    assert result.wrong == ["TF011: pe-1"]


def test_offline_agent_only_gives_grounded_answers():
    mapping, fixes, _ = score_agent()
    assert mapping.rules == len(RULES)
    assert mapping.grounded == 1
    assert fixes.rejected == 0
