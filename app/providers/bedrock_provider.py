"""
Bedrock adapter.

Ships in two modes, controlled by BEDROCK_MODE in .env:

  mock (default) — returns a clearly-labeled synthetic response. This
    lets the full pipeline (auth, redaction, injection scoring,
    routing, audit log) be demoed end-to-end without any AWS account,
    credentials, or spend. This is what you show live.

  live — makes a real bedrock-runtime InvokeModel call using boto3
    and whatever AWS credentials are in the environment (same
    credential chain as the AWS CLI). Requires `pip install boto3`
    and real Bedrock model access.

The point being demonstrated either way: the security pipeline
(redaction + injection scoring + audit) runs identically regardless
of which cloud model ultimately serves the request — that's the
multi-provider governance argument made concrete in code.
"""

from app.config import settings
from app.providers.base import BaseProvider, CompletionResult


class BedrockProvider(BaseProvider):
    name = "bedrock"

    async def complete(self, model: str, messages: list[dict], max_tokens: int, temperature: float) -> CompletionResult:
        if settings.bedrock_mode == "live":
            return await self._complete_live(model, messages, max_tokens, temperature)
        return self._complete_mock(model, messages, max_tokens)

    def _complete_mock(self, model: str, messages: list[dict], max_tokens: int) -> CompletionResult:
        last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        content = (
            f"[MOCK BEDROCK RESPONSE — set BEDROCK_MODE=live with valid AWS creds for a real call]\n"
            f"Model requested: {model}\n"
            f"Echoing (post-redaction) input length: {len(last_user_msg)} chars.\n"
            f"This message proves the request reached the provider adapter after passing "
            f"the gateway's redaction and injection checks."
        )
        tokens_in = max(len(last_user_msg.split()), 1)
        tokens_out = len(content.split())
        # Illustrative Bedrock-tier pricing, not live rates.
        estimated_cost = (tokens_in * 0.000003) + (tokens_out * 0.000015)
        return CompletionResult(
            content=content,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            estimated_cost_usd=round(estimated_cost, 6),
        )

    async def _complete_live(self, model: str, messages: list[dict], max_tokens: int, temperature: float) -> CompletionResult:
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("boto3 not installed — run `pip install boto3` or leave BEDROCK_MODE=mock") from exc

        import json

        client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] != "system"],
        }
        response = client.invoke_model(modelId=model, body=json.dumps(body))
        payload = json.loads(response["body"].read())
        content = payload.get("content", [{}])[0].get("text", "")
        usage = payload.get("usage", {})
        tokens_in = usage.get("input_tokens", 0)
        tokens_out = usage.get("output_tokens", 0)
        estimated_cost = (tokens_in * 0.000003) + (tokens_out * 0.000015)

        return CompletionResult(
            content=content,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            estimated_cost_usd=round(estimated_cost, 6),
        )
