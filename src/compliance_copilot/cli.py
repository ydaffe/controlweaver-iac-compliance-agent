"""Command line interface."""

from __future__ import annotations

import getpass
import json
import sys
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from .models import Severity
from .policy import Denied, Principal, Role
from .publish import PublishError
from .retrieval.retriever import default_retriever
from .sarif import to_sarif
from .scanner import scan as run_scan
from .service import NotFound, RunView, Service, Settings

app = typer.Typer(no_args_is_help=True, help=__doc__, pretty_exceptions_enable=False)


class Format(StrEnum):
    TEXT = "text"
    JSON = "json"
    SARIF = "sarif"


@app.command()
def scan(
    path: Path,
    format: Format = Format.TEXT,
    fail_on: Annotated[Severity | None, typer.Option(help="Exit 1 at this severity")] = None,
) -> None:
    """Check files without a model, an approval or a saved run."""
    result = run_scan(path)
    if format is Format.JSON:
        print(result.model_dump_json(indent=2))
    elif format is Format.SARIF:
        print(json.dumps(to_sarif(result), indent=2))
    else:
        for f in result.findings:
            print(f"{f.severity.upper():8} {f.rule_id} {f.path}:{f.line} {f.title}: {f.evidence}")
        for s in result.skipped:
            print(f"SKIPPED  {s.path}: {s.reason}")
        print(
            f"{len(result.findings)} findings, {len(result.suppressed)} accepted exceptions, "
            f"{result.files} files"
        )
    if fail_on and any(f.severity.rank >= fail_on.rank for f in result.findings):
        raise typer.Exit(1)


@app.command()
def search(query: str, limit: int = 5) -> None:
    """Search NIST 800-53 in plain language."""
    for e in default_retriever().search(query, limit):
        print(f"{e.label:9} {e.title}")


def _me() -> Principal:
    return Principal(subject=getpass.getuser(), role=Role.APPROVER)


def _service() -> Service:
    # On your own machine there is no second person to ask, so self-approval is allowed here.
    return Service(Settings.from_env().model_copy(update={"allow_self_approval": True}))


def _show(run: RunView) -> None:
    print(f"\nRun {run.run_id}: {run.status}")
    print(f"{run.findings} findings, {run.fixes} drafted fixes, {run.needs_review} need review")
    for key, value in run.result.items():
        print(f"{key}: {value}")


@app.command()
def run(path: Path) -> None:
    """Run the agent: map findings to controls and draft fixes, then wait for approval."""
    view = _service().start(path, _me())
    print(view.report)
    _show(view)
    if view.status == "awaiting_approval":
        print(f"\nSee the patch:  copilot show {view.run_id} --patch")
        print(f"Then decide:    copilot approve {view.run_id}  or  copilot reject {view.run_id}")


@app.command()
def show(run_id: str, patch: bool = False) -> None:
    """Print a run's report, or its patch."""
    view = _service().get(run_id)
    print(view.patch if patch else view.report)


@app.command()
def approve(run_id: str, comment: str = "") -> None:
    """Approve a run and publish its fixes."""
    _show(_service().decide(run_id, _me(), approved=True, comment=comment))


@app.command()
def reject(run_id: str, comment: str = "") -> None:
    """Reject a run. Nothing is published."""
    _show(_service().decide(run_id, _me(), approved=False, comment=comment))


@app.command()
def retry(run_id: str) -> None:
    """Retry publishing after a failure."""
    _show(_service().retry(run_id, _me()))


@app.command()
def audit() -> None:
    """Check the audit log for changes."""
    log = _service().audit
    if bad := log.verify():
        print(f"Entry {bad} does not match the chain")
        raise typer.Exit(1)
    print(f"{len(log.entries())} entries, chain intact")


@app.command("eval")
def evaluate(
    model: str = "offline",
    judge: Annotated[str, typer.Option(help="Model that judges explanations")] = "",
    record: Annotated[bool, typer.Option(help="Save the results as the baseline")] = False,
) -> None:
    """Run the evals and fail if anything got worse."""
    from .evals import suite

    results = suite.run(model, judge)
    baseline = suite.load_baseline() if suite.BASELINE.exists() else {}
    print("| metric | baseline | now |\n|---|---|---|")
    for name, value in results.items():
        print(f"| {name} | {baseline.get(name, '')} | {value:.3f} |")
    if record:
        suite.BASELINE.write_text(json.dumps(results, indent=2) + "\n", "utf-8")
        return
    if problems := suite.regressions(results, baseline):
        print("\nRegressions:\n- " + "\n- ".join(problems))
        raise typer.Exit(1)
    print("\nNo regressions")


def main() -> None:
    try:
        app()
    except (Denied, NotFound, PublishError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(2)
