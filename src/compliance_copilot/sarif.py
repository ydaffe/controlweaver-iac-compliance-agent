"""SARIF output, which GitHub code scanning shows as annotations on a pull request."""

from __future__ import annotations

from typing import Any

from . import __version__
from .models import Severity
from .rules import RULES
from .scanner import ScanResult

LEVELS = {
    Severity.LOW: "note",
    Severity.MEDIUM: "warning",
    Severity.HIGH: "error",
    Severity.CRITICAL: "error",
}


def to_sarif(scan: ScanResult) -> dict[str, Any]:
    used = sorted({f.rule_id for f in scan.findings})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "compliance-copilot",
                        "version": __version__,
                        "rules": [
                            {
                                "id": i,
                                "shortDescription": {"text": RULES[i].title},
                                "fullDescription": {"text": RULES[i].rationale},
                                "defaultConfiguration": {"level": LEVELS[RULES[i].severity]},
                            }
                            for i in used
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": f.rule_id,
                        "level": LEVELS[f.severity],
                        "message": {"text": f"{f.title}: {f.evidence} ({f.address})"},
                        "partialFingerprints": {"copilotFindingId/v1": f.id},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": f.path},
                                    "region": {"startLine": f.line},
                                }
                            }
                        ],
                    }
                    for f in scan.findings
                ],
            }
        ],
    }
