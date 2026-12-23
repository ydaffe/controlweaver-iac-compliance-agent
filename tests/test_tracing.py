import json

from fakes import ScriptedModel
from langchain_core.messages import AIMessage

from compliance_copilot.policy import Principal, Role
from compliance_copilot.service import Service, Settings
from compliance_copilot.tracing import Tracer


def test_a_run_leaves_a_trace_without_file_content(tmp_path):
    code = tmp_path / "code"
    code.mkdir()
    (code / "Dockerfile").write_text("FROM python:3.13.1\nENV API_KEY=abc123xyz\n")
    service = Service(Settings(state_dir=tmp_path / "state"))
    run = service.start(code, Principal(subject="ana", role=Role.OPERATOR))
    text = (tmp_path / "state/runs" / run.run_id / "trace.jsonl").read_text()
    steps = [json.loads(line)["step"] for line in text.splitlines()]
    assert {"scan", "retrieve", "assess", "verify", "fix"} <= set(steps)
    assert "abc123xyz" not in text


def test_counts_tokens(tmp_path):
    usage = {"input_tokens": 12, "output_tokens": 3, "total_tokens": 15}
    model = ScriptedModel(replies=[AIMessage("hi", usage_metadata=usage)], sent=[])
    model.invoke("x", config={"callbacks": [Tracer(tmp_path / "t.jsonl")]})
    event = json.loads((tmp_path / "t.jsonl").read_text())
    assert (event["step"], event["input_tokens"], event["output_tokens"]) == ("model", 12, 3)
