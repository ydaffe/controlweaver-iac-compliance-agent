import pytest
from fakes import ScriptedModel, call
from helpers import scan_text

from compliance_copilot.agent.model_fixer import Edit, ModelFixer, apply_edits
from compliance_copilot.redact import MASK

TEXT = "a: 1\nb: 2\nb: 2\n"


@pytest.mark.parametrize(
    "edit",
    [
        Edit(old="b: 2", new="b: 3"),  # matches twice
        Edit(old="z", new="y"),  # matches nothing
        Edit(old="", new="y"),
        Edit(old="a: 1", new=f"a: {MASK}"),  # would write the mask into the file
        Edit(old="a: 1", new="x\n" * 50),  # far too large
    ],
)
def test_unsafe_edits_are_refused(edit):
    assert apply_edits(TEXT, [edit]) is None


def test_exact_edits_apply():
    assert apply_edits(TEXT, [Edit(old="a: 1", new="a: 2")]) == TEXT.replace("a: 1", "a: 2")


def fixer_result(reply) -> str | None:
    finding = scan_text("FROM python\nUSER app\n", "Dockerfile")[0]
    return ModelFixer(ScriptedModel(replies=[reply], sent=[]))(finding, "FROM python\nUSER app\n")


def test_uses_the_submitted_edits():
    reply = call("SubmitEdits", edits=[{"old": "FROM python", "new": "FROM python:3.13.1"}])
    assert fixer_result(reply) == "FROM python:3.13.1\nUSER app\n"


def test_an_outage_means_no_fix():
    assert fixer_result(TimeoutError()) is None
