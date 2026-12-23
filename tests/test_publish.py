import subprocess

import pytest

from compliance_copilot.publish import PublishError, create_branch, write_files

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
    assert open(result["patch"]).read() == "p\n"
