"""
Output-side guardrail — re-runs PII redaction on the model's response.

Why this matters even when the input was clean: the model can echo
back retrieved RAG content, reason its way into disclosing something
sensitive that was in context, or (with local/self-hosted models
especially, which ship with none of a cloud provider's built-in output
filtering) simply have no output-side safety net at all unless the
gateway provides one.
"""

from app.security.pii_redaction import RedactionResult, redact


def scan_output(text: str) -> RedactionResult:
    return redact(text)
