import pytest

from compliance_copilot.policy import Denied, Principal, Role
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
    assert "enable_key_rotation" in open(done.result["patch"]).read()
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
