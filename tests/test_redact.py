import pytest

from compliance_copilot.redact import MASK, redact


@pytest.mark.parametrize(
    "text",
    [
        'password = "hunter2"',
        "master_password: 'hunter2'",
        "ENV API_KEY=hunter2",
        "- name: DB_PASSWORD\n  value: hunter2\n",
        "-----BEGIN RSA PRIVATE KEY-----\nhunter2\n-----END RSA PRIVATE KEY-----",
        "id: AKIAIOSFODNN7EXAMPLE",
    ],
)
def test_masks_secrets(text):
    result = redact(text)
    assert MASK in result
    assert "hunter2" not in result
    assert "AKIA" not in result


@pytest.mark.parametrize(
    "text", ["password = var.db_password", "enable_key_rotation = true", 'http_tokens = "required"']
)
def test_leaves_ordinary_configuration_alone(text):
    assert redact(text) == text
