from compliance_copilot.audit import AuditLog


def make(tmp_path) -> AuditLog:
    log = AuditLog(tmp_path / "a" / "audit.jsonl")
    for action in ("start", "approve", "publish"):
        log.record("ana", action, run="r1")
    return log


def test_intact_chain(tmp_path):
    log = make(tmp_path)
    assert [e["action"] for e in log.entries()] == ["start", "approve", "publish"]
    assert log.verify() is None


def test_detects_an_edit(tmp_path):
    log = make(tmp_path)
    log.path.write_text(log.path.read_text().replace('"approve"', '"reject"'))
    assert log.verify() == 2


def test_detects_a_removed_entry(tmp_path):
    log = make(tmp_path)
    lines = log.path.read_text().splitlines(keepends=True)
    log.path.write_text(lines[0] + lines[2])
    assert log.verify() == 2
