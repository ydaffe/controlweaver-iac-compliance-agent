from compliance_copilot.models import Finding, Platform, Severity


def make(line: int = 3, path: str = "main.tf") -> Finding:
    return Finding(
        rule_id="TF001",
        title="t",
        severity=Severity.HIGH,
        platform=Platform.TERRAFORM,
        address="aws_s3_bucket.logs",
        path=path,
        line=line,
        evidence="e",
        rationale="r",
    )


def test_finding_id_survives_line_moves():
    assert make(line=3).id == make(line=90).id


def test_finding_id_depends_on_path():
    assert make().id != make(path="other.tf").id


def test_severities_are_ordered():
    assert Severity.LOW.rank < Severity.MEDIUM.rank < Severity.HIGH.rank < Severity.CRITICAL.rank
