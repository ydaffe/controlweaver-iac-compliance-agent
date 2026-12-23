from helpers import docker, scan_text

BASE = "FROM python:3.13.1-slim\n"


def test_dkr001_root_user():
    assert "DKR001" in docker(BASE)
    assert "DKR001" in docker(BASE + "USER root\n")
    assert "DKR001" not in docker(BASE + "USER 65532:65532\n")


def test_dkr001_user_does_not_carry_across_stages():
    assert "DKR001" in docker(BASE + "USER app\nFROM alpine:3.21\n")


def test_dkr002_base_image_tag():
    assert "DKR002" in docker("FROM python\n")
    assert "DKR002" in docker("FROM --platform=linux/amd64 python:latest\n")
    assert "DKR002" not in docker(BASE)


def test_dkr002_ignores_earlier_stages():
    assert "DKR002" not in docker("FROM golang:1.23.4 AS build\nFROM build\n")


def test_dkr003_secret_in_image():
    assert "DKR003" in docker(BASE + "ENV API_KEY=abc123xyz\n")
    assert "DKR003" in docker(BASE + "ENV API_KEY abc123xyz\n")
    assert "DKR003" not in docker(BASE + "ARG API_KEY\n")
    findings = scan_text(BASE + "ENV API_KEY=abc123xyz\n", "Dockerfile")
    assert "abc123xyz" not in "".join(f.model_dump_json() for f in findings)


def test_dkr004_remote_add():
    assert "DKR004" in docker(BASE + "ADD https://example.com/a.tgz /a\n")
    assert "DKR004" not in docker(BASE + "ADD --checksum=sha256:ab https://example.com/a.tgz /a\n")
    assert "DKR004" not in docker(BASE + "ADD a.tgz /a\n")


def test_dkr005_pipe_to_shell():
    assert "DKR005" in docker(BASE + "RUN curl -fsSL https://x.example/i.sh | bash\n")
    assert "DKR005" not in docker(BASE + "RUN curl -o a.sh https://x.example/i.sh\n")


def test_dkr006_exposes_ssh():
    assert "DKR006" in docker(BASE + "EXPOSE 8080 22/tcp\n")
    assert "DKR006" not in docker(BASE + "EXPOSE 2222\n")
