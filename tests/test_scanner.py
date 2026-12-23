from compliance_copilot.scanner import scan


def test_broken_file_is_reported_and_does_not_stop_the_scan(tmp_path):
    (tmp_path / "bad.tf").write_text('resource "x" {{{')
    (tmp_path / "good.tf").write_text('resource "null_resource" "a" {}\n')
    result = scan(tmp_path)
    assert [s.path for s in result.skipped] == ["bad.tf"]
    assert (result.files, result.resources) == (1, 1)


def test_empty_directory(tmp_path):
    assert scan(tmp_path).findings == []
