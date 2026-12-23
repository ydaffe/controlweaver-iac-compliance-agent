from compliance_copilot.discovery import MAX_BYTES, discover, platform_for
from compliance_copilot.models import Platform


def test_platform_by_name():
    assert platform_for("main.tf") is Platform.TERRAFORM
    assert platform_for("app.yml") is Platform.KUBERNETES
    assert platform_for("Dockerfile.prod") is Platform.DOCKERFILE
    assert platform_for("api.Dockerfile") is Platform.DOCKERFILE
    assert platform_for("README.md") is None


def test_ignores_vendored_directories(tmp_path):
    (tmp_path / ".terraform").mkdir()
    (tmp_path / ".terraform" / "x.tf").write_text("")
    (tmp_path / "main.tf").write_text("")
    files, _ = discover(tmp_path)
    assert [f.path for f in files] == ["main.tf"]


def test_does_not_follow_symlinks(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    root = tmp_path / "root"
    root.mkdir()
    (root / "main.tf").symlink_to(outside)
    files, skipped = discover(root)
    assert files == []
    assert skipped[0].reason == "symlink"


def test_reports_files_it_cannot_read(tmp_path):
    (tmp_path / "big.tf").write_text("#" * (MAX_BYTES + 1))
    (tmp_path / "bin.tf").write_bytes(b"\xff\xfe\x00")
    files, skipped = discover(tmp_path)
    assert files == []
    assert {s.path for s in skipped} == {"big.tf", "bin.tf"}
