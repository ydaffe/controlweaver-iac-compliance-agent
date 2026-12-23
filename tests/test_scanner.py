from compliance_copilot.scanner import scan


def test_broken_file_is_reported_and_does_not_stop_the_scan(tmp_path):
    (tmp_path / "bad.tf").write_text('resource "x" {{{')
    (tmp_path / "good.tf").write_text('resource "null_resource" "a" {}\n')
    result = scan(tmp_path)
    assert [s.path for s in result.skipped] == ["bad.tf"]
    assert (result.files, result.resources) == (1, 1)


def test_empty_directory(tmp_path):
    assert scan(tmp_path).findings == []


def test_repeat_scans_give_the_same_result(tmp_path):
    (tmp_path / "vars.tf").write_text('variable "p" {\n  default = true\n}\n')
    (tmp_path / "main.tf").write_text(
        'resource "aws_db_instance" "d" {\n  publicly_accessible = var.p\n}\n'
    )
    first = scan(tmp_path)
    assert "TF007" in {f.rule_id for f in first.findings}
    assert scan(tmp_path) == first
    (tmp_path / "vars.tf").write_text('variable "p" {\n  default = false\n}\n')
    assert "TF007" not in {f.rule_id for f in scan(tmp_path).findings}
