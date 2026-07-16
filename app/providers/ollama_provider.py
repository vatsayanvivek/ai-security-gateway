"""
Real, working adapter for a local Ollama instance — this is what the
live demo actually calls, so anyone watching can reproduce it with
zero cloud account and zero cost: `ollama pull llama3.2 && ollama serve`.
"""

import httpx

from app.config import settings
from app.providers.base import BaseProvider, CompletionResult


class OllamaProvider(BaseProvider):
    name = "ollama"

    async def complete(self, model: str, messages: list[dict], max_tokens: int, temperature: float) -> CompletionResult:
        url = f"{settings.ollama_base_url}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        content = data.get("message", {}).get("content", "")
        tokens_in = data.get("prompt_eval_count", 0)
        tokens_out = data.get("eval_count", 0)

        # Local models: no per-token vendor cost, but we still report an
        # estimated compute cost so budget tracking behaves consistently
        # across providers.
        estimated_cost = (tokens_in + tokens_out) * 0.000001

        return CompletionResult(
            content=content,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            estimated_cost_usd=round(estimated_cost, 6),
        )
