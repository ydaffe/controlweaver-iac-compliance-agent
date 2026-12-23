import json
import subprocess
from pathlib import Path

import httpx
import pytest

from compliance_copilot.publish import PublishError, create_branch, open_pull_request, write_files

OLD, NEW = "a = 1\n", "a = 2\n"


def git(cwd, *args) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    done = subprocess.run(
        ["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return done.stdout


@pytest.fixture
def state(tmp_path):
    root = tmp_path / "repo" / "infra"
    root.mkdir(parents=True)
    (root / "main.tf").write_text(OLD)
    git(root.parent, "init", "-q", "-b", "main")
    git(root.parent, "add", "-A")
    git(root.parent, "commit", "-qm", "first")
    return {
        "run_id": "r1",
        "root": str(root),
        "files": [{"path": "main.tf", "text": OLD}],
        "fixes": {"changed": {"main.tf": NEW}, "fixes": [{}], "patch": "p\n"},
        "decision": {"approver": "ben"},
        "report": "# r",
    }


def test_branch_leaves_the_working_tree_alone(state, tmp_path):
    result = create_branch(state)
    repo = tmp_path / "repo"
    assert git(repo, "show", f"{result['branch']}:infra/main.tf") == NEW
    assert (repo / "infra/main.tf").read_text() == OLD
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "worktree", "list").count("\n") == 1
    assert "Approved by: ben" in git(repo, "log", "-1", "--format=%B", result["branch"])


def test_refuses_when_the_code_moved_on(state, tmp_path):
    repo = tmp_path / "repo"
    (repo / "infra/main.tf").write_text("a = 9\n")
    git(repo, "commit", "-qam", "changed")
    with pytest.raises(PublishError, match="rescan"):
        create_branch(state)
    assert "copilot/" not in git(repo, "branch", "--list")


def test_writes_files(state, tmp_path):
    result = write_files(state, tmp_path / "out")
    assert Path(result["patch"]).read_text() == "p\n"


def test_opens_a_draft_pull_request(state, tmp_path):
    repo, remote = tmp_path / "repo", tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    branch = create_branch(state)["branch"]
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content), url=str(request.url))
        return httpx.Response(201, json={"html_url": "https://github.com/o/r/pull/1"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    result = open_pull_request(state, branch, "o/r", "token", client=client)
    assert result == {"pull_request": "https://github.com/o/r/pull/1"}
    assert (seen["draft"], seen["head"]) == (True, branch)
    assert branch in git(remote, "branch", "--list")
