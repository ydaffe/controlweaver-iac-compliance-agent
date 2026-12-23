import subprocess
from pathlib import Path

import pytest

from compliance_copilot.policy import Denied, Principal, Role
from compliance_copilot.publish import PublishError
from compliance_copilot.service import NotFound, Service, Settings

ANA = Principal(subject="ana", role=Role.APPROVER)
BEN = Principal(subject="ben", role=Role.APPROVER)


@pytest.fixture
def code(tmp_path):
    root = tmp_path / "code"
    root.mkdir()
    (root / "main.tf").write_text('resource "aws_kms_key" "k" {\n  description = "k"\n}\n')
    return root


@pytest.fixture
def settings(tmp_path):
    return Settings(state_dir=tmp_path / "state")


def test_full_run_survives_a_restart(code, settings):
    run = Service(settings).start(code, ANA)
    assert (run.status, run.findings, run.fixes) == ("awaiting_approval", 1, 1)
    # A new process, a day later.
    service = Service(settings)
    done = service.decide(run.run_id, BEN, approved=True)
    assert done.status == "published"
    assert "enable_key_rotation" in Path(done.result["patch"]).read_text()
    assert [e["action"] for e in service.audit.entries()] == ["start", "approve", "publish"]
    assert service.audit.verify() is None


def test_refused_approvals_are_audited_and_change_nothing(code, settings):
    service = Service(settings)
    run = service.start(code, ANA)
    with pytest.raises(Denied):
        service.decide(run.run_id, ANA, approved=True)
    assert service.get(run.run_id).status == "awaiting_approval"
    assert service.audit.entries()[-1]["action"] == "denied"


def test_a_run_is_decided_once(code, settings):
    service = Service(settings)
    run = service.start(code, ANA)
    assert service.decide(run.run_id, BEN, approved=False).status == "rejected"
    with pytest.raises(Denied, match="rejected"):
        service.decide(run.run_id, BEN, approved=True)


def test_unknown_run(settings):
    with pytest.raises(NotFound):
        Service(settings).get("nope")


def test_a_failed_publish_can_be_retried_without_a_new_approval(code, settings):
    service = Service(settings.model_copy(update={"publish_to": "branch"}))
    run = service.start(code, ANA)
    with pytest.raises(PublishError):  # the directory is not a git repository yet
        service.decide(run.run_id, BEN, approved=True)
    assert service.get(run.run_id).status == "failed"
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "first"]):
        identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", *identity, *args], cwd=code, check=True)
    assert service.retry(run.run_id, ANA).status == "published"
    actions = [e["action"] for e in service.audit.entries()]
    assert actions == ["start", "approve", "publish_failed", "retry", "publish"]


def test_saved_runs_hold_only_plain_json(code, settings):
    """LangGraph refuses to load custom types from a checkpoint in strict mode."""

    def types(value) -> set[type]:
        if isinstance(value, dict):
            return set().union(*map(types, value.values()))
        if isinstance(value, list):
            return set().union(*map(types, value))
        return {type(value)}

    service = Service(settings)
    run = service.start(code, ANA)
    state = service.graph.get_state(service._config(run.run_id)).values
    assert types(state) <= {str, int, float, bool, type(None)}
