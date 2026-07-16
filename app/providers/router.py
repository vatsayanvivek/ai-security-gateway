"""
Resolves a "provider/model" string (e.g. "ollama/llama3.2" or
"bedrock/anthropic.claude-3-sonnet-20240229-v1:0") to the right adapter.
This is the single place new providers get registered.
"""

from app.providers.base import BaseProvider
from app.providers.bedrock_provider import BedrockProvider
from app.providers.ollama_provider import OllamaProvider

_PROVIDERS: dict[str, BaseProvider] = {
    "ollama": OllamaProvider(),
    "bedrock": BedrockProvider(),
}


def resolve_provider(model_string: str) -> tuple[BaseProvider, str]:
    """
    'ollama/llama3.2' -> (OllamaProvider(), 'llama3.2')
    'llama3.2'          -> defaults to ollama, treated as the local model name
    """
    if "/" in model_string:
        provider_key, model_name = model_string.split("/", 1)
    else:
        provider_key, model_name = "ollama", model_string

    provider = _PROVIDERS.get(provider_key)
    if provider is None:
        raise ValueError(f"Unknown provider '{provider_key}'. Registered: {list(_PROVIDERS.keys())}")

    return provider, model_name
