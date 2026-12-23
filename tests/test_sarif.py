from compliance_copilot.discovery import SourceFile
from compliance_copilot.models import Platform
from compliance_copilot.sarif import to_sarif
from compliance_copilot.scanner import scan_files


def test_every_result_refers_to_a_described_rule():
    file = SourceFile(path="Dockerfile", platform=Platform.DOCKERFILE, text="FROM python\n")
    run = to_sarif(scan_files([file]))["runs"][0]
    assert {r["ruleId"] for r in run["results"]} == {"DKR001", "DKR002"}
    assert {r["id"] for r in run["tool"]["driver"]["rules"]} == {"DKR001", "DKR002"}
    assert run["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"] == 1
