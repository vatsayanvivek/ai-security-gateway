from typing import List, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: str = Field(..., description="e.g. 'ollama/llama3.2' or 'bedrock/anthropic.claude-3-sonnet'")
    messages: List[ChatMessage]
    max_tokens: Optional[int] = 512
    temperature: Optional[float] = 0.7


class SecurityMetadata(BaseModel):
    pii_redacted: bool
    pii_entities_found: List[str]
    injection_score: int
    injection_flag: bool
    decision: str


class ChatCompletionResponse(BaseModel):
    id: str
    model: str
    provider: str
    content: Optional[str] = None
    security: SecurityMetadata
    latency_ms: int
    estimated_cost_usd: float


class CreateKeyRequest(BaseModel):
    team_name: str
    rate_limit_rpm: Optional[int] = None
    budget_limit_usd: Optional[float] = None
    is_admin: bool = False


class CreateKeyResponse(BaseModel):
    api_key: str
    key_prefix: str
    team_name: str
    rate_limit_rpm: int
    budget_limit_usd: float
    warning: str = "This is the only time the full key is shown. Store it securely."
