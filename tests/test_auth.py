from compliance_copilot.auth import TokenEntry, TokenStore, digest
from compliance_copilot.policy import Role


def test_only_the_right_token_works():
    store = TokenStore([TokenEntry(subject="ana", role=Role.APPROVER, sha256=digest("good"))])
    assert store.authenticate("good").subject == "ana"
    assert store.authenticate("bad") is None
    assert store.authenticate("") is None
    assert store.authenticate(digest("good")) is None
