import pytest
from fastapi.testclient import TestClient

from compliance_copilot.api import create_app
from compliance_copilot.auth import TokenEntry, TokenStore, digest
from compliance_copilot.policy import Role
from compliance_copilot.service import Service, Settings


@pytest.fixture
def client(tmp_path):
    workspace = tmp_path / "workspace"
    (workspace / "app").mkdir(parents=True)
    (workspace / "app/main.tf").write_text('resource "aws_kms_key" "k" {\n  description = "k"\n}\n')
    (tmp_path / "private").mkdir()
    (workspace / "escape").symlink_to(tmp_path / "private")
    tokens = TokenStore(
        [
            TokenEntry(subject=name, role=role, sha256=digest(name))
            for name, role in [
                ("ana", Role.APPROVER),
                ("ben", Role.APPROVER),
                ("vic", Role.VIEWER),
            ]
        ]
    )
    return TestClient(create_app(Service(Settings(state_dir=tmp_path / "s")), tokens, workspace))


def as_(name: str) -> dict:
    return {"headers": {"Authorization": f"Bearer {name}"}}


def test_every_run_endpoint_needs_a_token(client):
    assert client.post("/runs", json={}).status_code == 401
    assert client.get("/runs/x", **as_("mallory")).status_code == 401
    assert client.get("/healthz").status_code == 200


def test_two_people_are_needed(client):
    run = client.post("/runs", json={"path": "app"}, **as_("ana")).json()
    url = f"/runs/{run['run_id']}/decision"
    assert client.post(url, json={"approved": True}, **as_("vic")).status_code == 403
    assert client.post(url, json={"approved": True}, **as_("ana")).status_code == 403
    assert client.post(url, json={"approved": True}, **as_("ben")).json()["status"] == "published"


@pytest.mark.parametrize("path", ["../private", "/etc", "escape", "app/../../private"])
def test_paths_cannot_leave_the_workspace(client, path):
    assert client.post("/runs", json={"path": path}, **as_("ana")).status_code == 404


def test_unknown_runs(client):
    assert client.get("/runs/nope", **as_("vic")).status_code == 404
