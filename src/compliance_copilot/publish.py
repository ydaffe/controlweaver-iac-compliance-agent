"""Deliver an approved patch: as files, as a git branch, or as a pull request."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .agent.graph import RunState


class PublishError(Exception):
    pass


def write_files(state: RunState, directory: Path) -> dict[str, Any]:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "report.md").write_text(state["report"], "utf-8")
    (directory / "fixes.patch").write_bytes(state["fixes"]["patch"].encode())
    return {"report": str(directory / "report.md"), "patch": str(directory / "fixes.patch")}


def git(cwd: Path, *args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed program, no shell
        ["git", *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise PublishError(f"git {args[0]} failed: {done.stderr.strip()[:300]}")
    return done.stdout


def create_branch(state: RunState) -> dict[str, Any]:
    """Commit the fixes on a new branch, without touching the user's working tree."""
    root = Path(state["root"]).resolve()
    top = Path(git(root, "rev-parse", "--show-toplevel").strip())
    prefix = root.relative_to(top)
    branch = f"copilot/{state['run_id']}"
    scanned = {f["path"]: f["text"] for f in state["files"]}
    with tempfile.TemporaryDirectory() as temp:
        tree = Path(temp) / "tree"
        git(top, "worktree", "add", "-q", "-b", branch, str(tree), "HEAD")
        try:
            for path, text in state["fixes"]["changed"].items():
                target = tree / prefix / path
                # The approval was for the scanned content, so refuse if it is not what is there.
                if not target.exists() or target.read_bytes().decode() != scanned[path]:
                    raise PublishError(f"{path} differs from the last commit, commit and rescan")
                target.write_bytes(text.encode())
            git(tree, "add", "-A")
            count = len(state["fixes"]["fixes"])
            git(
                tree,
                "-c",
                "user.name=compliance-copilot",
                "-c",
                "user.email=compliance-copilot@localhost",
                "commit",
                "-q",
                "-m",
                f"fix: apply {count} approved compliance fixes\n\nRun: {state['run_id']}\n"
                f"Approved by: {state['decision'].get('approver', 'unknown')}",
            )
            commit = git(tree, "rev-parse", "HEAD").strip()
        except PublishError:
            git(top, "worktree", "remove", "--force", str(tree))
            git(top, "branch", "-D", branch)
            raise
        git(top, "worktree", "remove", "--force", str(tree))
    return {"branch": branch, "commit": commit}
