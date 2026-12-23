import subprocess

import pytest

from compliance_copilot.discovery import SourceFile
from compliance_copilot.fixes.engine import FixResult, draft_fixes
from compliance_copilot.models import Platform
from compliance_copilot.scanner import scan_files

TF = {
    "TF001": 'resource "aws_s3_bucket" "b" {\n  bucket = "b"\n}\n',
    "TF004": 'resource "aws_s3_bucket" "b" {\n  bucket = "b"\n}\n',
    "TF006": 'resource "aws_db_instance" "d" {\n  storage_encrypted = false\n}\n',
    "TF007": 'resource "aws_db_instance" "d" {\n  publicly_accessible = true\n}\n',
    "TF008": 'resource "aws_db_instance" "d" {\n  engine = "postgres"\n}\n',
    "TF010": 'resource "aws_cloudtrail" "t" {\n  name = "t"\n}\n',
    "TF011": 'resource "aws_kms_key" "k" {\n  description = "k"\n}\n',
    "TF013": 'resource "aws_eks_cluster" "c" {\n  name = "c"\n}\n',
    "TF014": 'resource "aws_instance" "i" {\n  ami = "ami-1"\n}\n',
    "TF015": 'resource "aws_cloudwatch_log_group" "g" {\n  name = "g"\n}\n',
    "TF017": 'resource "aws_ecr_repository" "r" {\n  name = "r"\n}\n',
}


def fix(text: str, rule: str, path: str, platform: Platform, model=None) -> FixResult:
    files = [SourceFile(path=path, platform=platform, text=text)]
    findings = [f for f in scan_files(files).findings if f.rule_id == rule]
    assert findings
    return draft_fixes(files, findings, model)


@pytest.mark.parametrize("rule", sorted(TF))
def test_terraform_templates_pass_the_rescan(rule):
    result = fix(TF[rule], rule, "main.tf", Platform.TERRAFORM)
    assert (len(result.fixes), result.unfixed) == (1, {})
    assert result.patch.startswith("--- a/main.tf\n+++ b/main.tf\n")


def test_destructive_fixes_carry_a_warning():
    result = fix(TF["TF006"], "TF006", "main.tf", Platform.TERRAFORM)
    assert "destroy and recreate" in result.fixes[0].caution


HARDCODED = 'resource "aws_db_instance" "d" {\n  password = "hunter2"\n}\n'


def model_result(new_text: str) -> str:
    result = fix(HARDCODED, "TF018", "main.tf", Platform.TERRAFORM, lambda f, t: new_text)
    return next(iter(result.unfixed.values()), "accepted")


def test_model_fixes_must_pass_the_same_checks():
    assert model_result(HARDCODED.replace('"hunter2"', "var.db_password")) == "accepted"
    assert "still reports" in model_result(HARDCODED + "\n")
    assert "breaks the file" in model_result("resource {{{")
    assert "removes a resource" in model_result("\n")


def test_a_model_cannot_silence_a_finding():
    cheat = "# copilot:ignore TF018 looks fine to me\n" + HARDCODED
    assert "silences" in model_result(cheat)


def test_findings_without_a_template_go_to_a_person():
    result = fix(HARDCODED, "TF018", "main.tf", Platform.TERRAFORM)
    assert list(result.unfixed.values()) == ["needs a decision from a person"]


DEPLOYMENT = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
      - name: app
        image: example.com/app:1.2.3
        securityContext:
          privileged: true
      - name: sidecar
        image: example.com/side:1.0.0
"""


@pytest.mark.parametrize(
    ("rule", "expected"),
    [
        ("K8S001", 1),
        ("K8S002", 2),
        ("K8S003", 2),
        ("K8S004", 2),
        ("K8S005", 2),
        ("K8S011", 1),
        ("K8S012", 2),
    ],
)
def test_kubernetes_templates_pass_the_rescan(rule, expected):
    result = fix(DEPLOYMENT, rule, "app.yaml", Platform.KUBERNETES)
    assert (len(result.fixes), result.unfixed) == (expected, {})


def test_fixes_to_one_file_build_on_each_other():
    files = [SourceFile(path="app.yaml", platform=Platform.KUBERNETES, text=DEPLOYMENT)]
    result = draft_fixes(files, scan_files(files).findings)
    assert len(result.fixes) == 12
    left = scan_files([files[0].model_copy(update={"text": result.changed["app.yaml"]})])
    assert {f.rule_id for f in left.findings} == {"K8S008", "K8S016"}


def test_dockerfile_user_goes_before_the_entrypoint():
    text = 'FROM python:3.13.1-slim\nCOPY . /app\nENTRYPOINT ["python"]\nCMD ["-m", "app"]\n'
    result = fix(text, "DKR001", "Dockerfile", Platform.DOCKERFILE)
    assert result.changed["Dockerfile"] == text.replace("ENTRY", "USER 65532:65532\nENTRY")


def test_an_explicit_root_user_is_left_to_a_person():
    result = fix("FROM a:1\nUSER root\n", "DKR001", "Dockerfile", Platform.DOCKERFILE)
    assert result.fixes == []


@pytest.mark.parametrize("ending", ["", "\n"])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_git_accepts_the_patch(tmp_path, ending, newline):
    text = ('resource "aws_kms_key" "k" {\n  description = "k"\n}' + ending).replace("\n", newline)
    (tmp_path / "main.tf").write_bytes(text.encode())
    result = fix(text, "TF011", "main.tf", Platform.TERRAFORM)
    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "apply", "-"], cwd=tmp_path, input=result.patch.encode(), check=True)
    assert (tmp_path / "main.tf").read_bytes().decode() == result.changed["main.tf"]
