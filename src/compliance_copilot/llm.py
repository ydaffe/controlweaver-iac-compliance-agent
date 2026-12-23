"""Choose a chat model by name, so no other module knows about providers.

offline                  no model, use ranking and templates only (default)
gateway:<model>          any OpenAI-compatible URL: LiteLLM, vLLM (COPILOT_GATEWAY_URL)
openai:<model>  anthropic:<model>  bedrock:<model>
"""

from __future__ import annotations

import os
from importlib import import_module
from typing import Any

from langchain_core.language_models import BaseChatModel

OFFLINE = "offline"
PROVIDERS = {
    "openai": ("langchain_openai", "ChatOpenAI"),
    "gateway": ("langchain_openai", "ChatOpenAI"),
    "anthropic": ("langchain_anthropic", "ChatAnthropic"),
    "bedrock": ("langchain_aws", "ChatBedrockConverse"),
}


def load_model(spec: str) -> BaseChatModel | None:
    if spec == OFFLINE:
        return None
    provider, _, model = spec.partition(":")
    if provider not in PROVIDERS or not model:
        known = ", ".join(f"{p}:<model>" for p in PROVIDERS)
        raise ValueError(f"unknown model {spec!r}, use offline or one of {known}")
    package, class_name = PROVIDERS[provider]
    options: dict[str, Any] = {"model": model}
    if provider == "gateway":
        url = os.environ.get("COPILOT_GATEWAY_URL")
        if not url:
            raise ValueError("set COPILOT_GATEWAY_URL to use gateway:<model>")
        options |= {"base_url": url, "api_key": os.environ.get("COPILOT_GATEWAY_KEY", "unused")}
    try:
        cls = getattr(import_module(package), class_name)
    except ImportError as error:
        raise ValueError(f"install {package.replace('_', '-')} to use {provider}") from error
    chat: BaseChatModel = cls(**options)
    return chat
