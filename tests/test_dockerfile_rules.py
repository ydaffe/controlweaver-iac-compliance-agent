from helpers import docker, scan_text

BASE = "FROM python:3.13.1-slim\n"


def test_dkr001_root_user():
    assert "DKR001" in docker(BASE)
    assert "DKR001" in docker(BASE + "USER root\n")
    assert "DKR001" not in docker(BASE + "USER 65532:65532\n")


def test_dkr001_user_does_not_carry_across_stages():
    assert "DKR001" in docker(BASE + "USER app\nFROM alpine:3.21\n")
