from compliance_copilot.agent import ranking
from compliance_copilot.agent.verify import verify
from compliance_copilot.catalog import load_catalog
from compliance_copilot.discovery import SourceFile
from compliance_copilot.fixes.engine import draft_fixes
from compliance_copilot.models import Platform
from compliance_copilot.report import markdown
from compliance_copilot.retrieval.retriever import default_retriever
from compliance_copilot.scanner import scan_files


def test_report_covers_fixes_exceptions_and_unread_files():
    files = [
        SourceFile(path="main.tf", platform=Platform.TERRAFORM, text=text)
        for text in [
            'resource "aws_db_instance" "d" {\n  storage_encrypted = false\n}\n'
            "# copilot:ignore TF011 HSM key\n"
            'resource "aws_kms_key" "k" {\n  description = "k"\n}\n'
        ]
    ] + [SourceFile(path="bad|name.tf", platform=Platform.TERRAFORM, text="{{{")]
    scan = scan_files(files)
    assessments = {}
    for f in scan.findings:
        found = default_retriever().search(ranking.query_for(f))
        assessments[f.rule_id] = verify(
            ranking.assess(f, found), {e.control_id for e in found}, load_catalog()
        )
    text = markdown(scan, assessments, draft_fixes(files, scan.findings), load_catalog())
    assert "**SC-28 Protection of Information at Rest**" in text
    assert "destroy and recreate" in text
    assert "HSM key" in text
    assert "bad\\|name.tf" in text
