from compliance_copilot.evals.detection import CORPUS, score_detection
from compliance_copilot.rules import RULES
from compliance_copilot.scanner import scan


def test_no_misses_or_false_alarms():
    result = score_detection()
    assert (result.missed, result.false_alarms) == ([], [])


def test_the_corpus_exercises_every_rule():
    assert {f.rule_id for f in scan(CORPUS / "vulnerable").findings} == set(RULES)
