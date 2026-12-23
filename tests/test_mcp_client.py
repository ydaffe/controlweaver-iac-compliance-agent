import sys

from compliance_copilot.mcp_client import McpSearch
from compliance_copilot.policy import Principal, Role
from compliance_copilot.retrieval.retriever import default_retriever
from compliance_copilot.service import Service, Settings

SERVER = f"{sys.executable} -m compliance_copilot.mcp_server"


def test_a_real_server_process_gives_the_same_answer():
    assert McpSearch(SERVER)("encrypt stored data", 4) == default_retriever().search(
        "encrypt stored data", 4
    )


def test_the_agent_can_run_on_an_mcp_server(tmp_path):
    (tmp_path / "Dockerfile").write_text("FROM python:3.13.1\n")
    service = Service(Settings(state_dir=tmp_path / "state", controls_mcp=SERVER))
    run = service.start(tmp_path, Principal(subject="ana", role=Role.OPERATOR))
    assert (run.status, run.needs_review) == ("awaiting_approval", 0)
