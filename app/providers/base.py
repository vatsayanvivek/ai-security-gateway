"""
Provider adapter interface.

This is the piece that makes the gateway "one endpoint in front of
every model" — the router (app/routers/gateway.py) never talks to
Bedrock, Vertex, or Ollama directly, only to this interface. Adding a
new backend (Azure OpenAI, GCP Vertex, a second local model) means
writing one adapter class, nothing else in the request pipeline
changes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class CompletionResult:
    content: str
    tokens_in: int
    tokens_out: int
    estimated_cost_usd: float


class BaseProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def complete(self, model: str, messages: list[dict], max_tokens: int, temperature: float) -> CompletionResult:
        ...
