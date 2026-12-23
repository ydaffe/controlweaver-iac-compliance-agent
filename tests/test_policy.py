import pytest

from compliance_copilot.policy import Denied, Principal, Role, require_approve, require_start

ANA = Principal(subject="ana", role=Role.APPROVER)


def test_viewers_cannot_start_runs():
    with pytest.raises(Denied):
        require_start(Principal(subject="v", role=Role.VIEWER))


def test_operators_cannot_approve():
    with pytest.raises(Denied, match="only approvers"):
        require_approve(Principal(subject="o", role=Role.OPERATOR), "someone")


def test_nobody_approves_their_own_run():
    with pytest.raises(Denied, match="cannot approve"):
        require_approve(ANA, "ana")
    require_approve(ANA, "ben")
    require_approve(ANA, "ana", allow_self_approval=True)
