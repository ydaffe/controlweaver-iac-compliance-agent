import pytest

from compliance_copilot.models import Platform, Resource, Severity
from compliance_copilot.rules.base import RULES, Context, Hit, Rule, rule


def make_rule() -> Rule:
    return Rule(
        "X1",
        "t",
        Severity.LOW,
        Platform.TERRAFORM,
        frozenset({"a"}),
        "why",
        lambda r, c: [Hit("e")],
    )


def resource(type_: str) -> Resource:
    return Resource(platform=Platform.TERRAFORM, type=type_, name="n", path="m.tf", line=4, body={})


def test_rule_only_runs_on_its_types():
    assert make_rule().run(resource("b"), Context()) == []
    assert make_rule().run(resource("a"), Context())[0].line == 4


def test_duplicate_ids_are_rejected():
    register = rule("DUP", "t", Severity.LOW, Platform.TERRAFORM, ["a"], "why")
    try:
        register(lambda r, c: [])
        with pytest.raises(ValueError, match="duplicate"):
            register(lambda r, c: [])
    finally:
        RULES.pop("DUP", None)
