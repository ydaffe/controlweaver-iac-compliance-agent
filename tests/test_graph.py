import pytest
from fakes import ScriptedModel, call
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from compliance_copilot.agent.graph import MAX_ATTEMPTS, build
from compliance_copilot.agent.tool_loop import ToolLoopAssessor
from compliance_copilot.catalog import load_catalog
from compliance_copilot.retrieval.retriever import default_retriever

KEY = 'resource "aws_kms_key" "k" {\n  description = "k"\n}\n'
CONFIG = {"configurable": {"thread_id": "t"}}
GOOD = call(
    "SubmitAssessment",
    citations=[{"control_id": "sc-12", "quote": "Establish and manage cryptographic keys"}],
    explanation="The key never rotates.",
)
BAD = call(
    "SubmitAssessment",
    citations=[{"control_id": "sc-12", "quote": "Rotate all keys every year"}],
    explanation="x",
)


@pytest.fixture
def start(tmp_path):
    def run(text=KEY, replies=None):
        (tmp_path / "main.tf").write_text(text)
        published = []
        assessor = None
        if replies is not None:
            model = ScriptedModel(replies=list(replies), sent=[])
            assessor = ToolLoopAssessor(model, default_retriever().search)
        graph = build(
            load_catalog(),
            default_retriever().search,
            lambda state: published.append(state["run_id"]) or {"ok": True},
            MemorySaver(),
            assessor,
        )
        state = graph.invoke({"run_id": "r1", "root": str(tmp_path)}, CONFIG)
        return graph, state, published

    return run


def test_pauses_for_approval_before_publishing(start):
    graph, state, published = start()
    assert "enable_key_rotation = true" in state["__interrupt__"][0].value["patch"]
    assert published == []
    final = graph.invoke(Command(resume={"approved": True}), CONFIG)
    assert (published, final["result"]) == (["r1"], {"ok": True})


@pytest.mark.parametrize("decision", [{"approved": False}, {"approved": "false"}, {"note": "ok"}])
def test_anything_but_a_clear_yes_publishes_nothing(start, decision):
    graph, _, published = start()
    graph.invoke(Command(resume=decision), CONFIG)
    assert published == []


def test_clean_code_finishes_without_approval(start):
    _, state, _ = start('resource "null_resource" "a" {}\n')
    assert "__interrupt__" not in state
    assert "0 findings" in state["report"]


def test_bad_citations_are_retried(start):
    _, state, _ = start(replies=[BAD, GOOD])
    answer = state["assessments"][0]
    assert (answer["status"], answer["attempts"], answer["source"]) == ("grounded", 2, "model")


def test_gives_up_and_asks_for_review(start):
    _, state, _ = start(replies=[BAD] * MAX_ATTEMPTS)
    answer = state["assessments"][0]
    assert (answer["status"], answer["citations"]) == ("needs_review", [])
    assert "Needs review" in state["report"]


def test_model_outage_falls_back_visibly(start):
    _, state, _ = start(replies=[TimeoutError()])
    answer = state["assessments"][0]
    assert (answer["source"], answer["status"]) == ("ranking", "needs_review")
    assert "TimeoutError" in answer["problems"][0]


def test_one_assessment_covers_every_finding_of_a_rule(start):
    _, state, _ = start(KEY + KEY.replace('"k" {', '"k2" {'), replies=[GOOD])
    assert len(state["scan"]["findings"]) == 2
    assert len(state["assessments"]) == 1
