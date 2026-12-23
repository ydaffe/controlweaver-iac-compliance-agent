"""Write the report a reviewer reads before approving."""

from __future__ import annotations

from collections import defaultdict

from .agent.schema import Assessment
from .catalog import Catalog
from .fixes.engine import FixResult
from .models import Finding
from .scanner import ScanResult


def _cell(text: str) -> str:
    """File names and resource names are untrusted, so keep them from breaking the table."""
    return text.replace("|", "\\|").replace("`", "'").replace("\n", " ").replace("<", "&lt;")


def markdown(
    scan: ScanResult, assessments: dict[str, Assessment], fixes: FixResult, catalog: Catalog
) -> str:
    fixed = {f.finding_id: f for f in fixes.fixes}
    lines = [
        "# Compliance report",
        "",
        f"{len(scan.findings)} findings in {scan.files} files. "
        f"{len(fixes.fixes)} have a drafted fix that passed a rescan. "
        f"Controls are from NIST SP 800-53 Rev. 5, release {catalog.version}.",
        "",
        "This is a drafting aid, not an authorization decision. Have an assessor confirm each "
        "control mapping.",
        "",
    ]
    groups: dict[str, list[Finding]] = defaultdict(list)
    for finding in scan.findings:
        groups[finding.rule_id].append(finding)
    for rule_id, findings in groups.items():
        first = findings[0]
        lines += [f"## {first.severity.upper()}: {first.title} ({rule_id})", ""]
        if assessment := assessments.get(rule_id):
            lines += [assessment.explanation, ""]
            for citation in assessment.citations:
                control = catalog.get(citation.control_id)
                if control:
                    quote = " ".join(citation.quote.split())
                    lines.append(f"- **{control.label} {control.title}**: “{quote}”")
            if assessment.status == "needs_review":
                lines.append(f"- **Needs review:** {'; '.join(assessment.problems)}")
            lines.append("")
        lines += ["| Location | Resource | Evidence | Fix |", "|---|---|---|---|"]
        for f in findings:
            status = "drafted" if f.id in fixed else fixes.unfixed.get(f.id, "none")
            cells = (f"{f.path}:{f.line}", f.address, f.evidence, status)
            lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
        lines.append("")
        cautions = {fixed[f.id].caution for f in findings if f.id in fixed} - {""}
        lines += [f"**Before merging:** {c}\n" for c in sorted(cautions)]
    if scan.suppressed:
        lines += ["## Accepted exceptions", ""]
        lines += [
            f"- {s.finding.rule_id} at {_cell(s.finding.path)}:{s.finding.line}: {_cell(s.reason)}"
            for s in scan.suppressed
        ]
        lines.append("")
    if scan.skipped:
        lines += ["## Files not checked", ""]
        lines += [f"- {_cell(s.path)}: {s.reason}" for s in scan.skipped]
        lines.append("")
    return "\n".join(lines)
