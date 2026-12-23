import json

import pytest
from typer.testing import CliRunner

from compliance_copilot.cli import app

runner = CliRunner()
KEY = 'resource "aws_kms_key" "k" {\n  description = "k"\n}\n'


@pytest.fixture
def code(tmp_path, monkeypatch):
    monkeypatch.setenv("COPILOT_STATE_DIR", str(tmp_path / "state"))
    root = tmp_path / "code"
    root.mkdir()
    (root / "main.tf").write_text(KEY)
    return root


def test_scan_exit_code_follows_the_threshold(code):
    assert runner.invoke(app, ["scan", str(code)]).exit_code == 0
    assert runner.invoke(app, ["scan", str(code), "--fail-on", "high"]).exit_code == 0
    assert runner.invoke(app, ["scan", str(code), "--fail-on", "medium"]).exit_code == 1


def test_scan_formats(code):
    result = runner.invoke(app, ["scan", str(code), "--format", "json"])
    assert json.loads(result.stdout)["findings"][0]["rule_id"] == "TF011"
    result = runner.invoke(app, ["scan", str(code), "--format", "sarif"])
    assert json.loads(result.stdout)["version"] == "2.1.0"


def test_run_then_approve(code):
    result = runner.invoke(app, ["run", str(code)])
    assert "awaiting_approval" in result.stdout
    run_id = result.stdout.split("Run ")[1].split(":")[0]
    assert "+  enable_key_rotation = true" in runner.invoke(app, ["show", run_id, "--patch"]).stdout
    assert "published" in runner.invoke(app, ["approve", run_id]).stdout
    assert "chain intact" in runner.invoke(app, ["audit"]).stdout


def test_search():
    assert "SC-28" in runner.invoke(app, ["search", "encrypt stored data"]).stdout
