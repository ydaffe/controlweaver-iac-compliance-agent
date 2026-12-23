from compliance_copilot.discovery import SourceFile, platform_for
from compliance_copilot.models import Finding, Platform
from compliance_copilot.scanner import scan_files


def scan_text(text: str, name: str) -> list[Finding]:
    platform = platform_for(name)
    assert platform is not None
    result = scan_files([SourceFile(path=name, platform=platform, text=text)])
    assert result.skipped == []
    return result.findings


def ids(text: str, platform: Platform) -> set[str]:
    name = {"terraform": "main.tf", "kubernetes": "app.yaml", "dockerfile": "Dockerfile"}[platform]
    return {f.rule_id for f in scan_text(text, name)}


def tf(text: str) -> set[str]:
    return ids(text, Platform.TERRAFORM)


def k8s(text: str) -> set[str]:
    return ids(text, Platform.KUBERNETES)


def docker(text: str) -> set[str]:
    return ids(text, Platform.DOCKERFILE)
