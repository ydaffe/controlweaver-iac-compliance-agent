from compliance_copilot.scanner import scan

KEY = '# copilot:ignore TF011%s\nresource "aws_kms_key" "k" {\n  description = "k"\n}\n'


def test_exception_with_a_reason_is_kept_in_the_report(tmp_path):
    (tmp_path / "main.tf").write_text(KEY % " rotated by the HSM team, ticket 42")
    result = scan(tmp_path)
    assert result.findings == []
    assert result.suppressed[0].reason == "rotated by the HSM team, ticket 42"


def test_exception_without_a_reason_does_nothing(tmp_path):
    (tmp_path / "main.tf").write_text(KEY % "")
    result = scan(tmp_path)
    assert [f.rule_id for f in result.findings] == ["TF011"]


def test_exception_only_covers_the_named_rule(tmp_path):
    (tmp_path / "main.tf").write_text(KEY.replace("TF011", "TF001") % " wrong rule")
    assert len(scan(tmp_path).findings) == 1
