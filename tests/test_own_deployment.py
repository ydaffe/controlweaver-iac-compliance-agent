"""The project has to pass its own checks."""

from pathlib import Path

from compliance_copilot.scanner import scan

ROOT = Path(__file__).parent.parent


def test_terraform_is_clean():
    result = scan(ROOT / "deploy/terraform")
    assert result.resources > 20
    assert (result.findings, result.skipped) == ([], [])


def test_image_is_clean(tmp_path):
    (tmp_path / "Dockerfile").write_text((ROOT / "Dockerfile").read_text())
    assert scan(tmp_path).findings == []
