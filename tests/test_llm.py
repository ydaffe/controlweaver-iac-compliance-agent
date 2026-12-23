import pytest

from compliance_copilot.llm import load_model


def test_offline_needs_no_provider():
    assert load_model("offline") is None


@pytest.mark.parametrize("spec", ["magic:gpt", "openai", "openai:"])
def test_rejects_unknown_models(spec):
    with pytest.raises(ValueError, match="unknown model"):
        load_model(spec)


def test_gateway_needs_a_url(monkeypatch):
    monkeypatch.delenv("COPILOT_GATEWAY_URL", raising=False)
    with pytest.raises(ValueError, match="COPILOT_GATEWAY_URL"):
        load_model("gateway:any")


def test_gateway_points_at_the_url(monkeypatch):
    pytest.importorskip("langchain_openai")
    monkeypatch.setenv("COPILOT_GATEWAY_URL", "http://litellm:4000/v1")
    model = load_model("gateway:fast")
    assert model.openai_api_base == "http://litellm:4000/v1"
