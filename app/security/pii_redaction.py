"""
PII / secrets detection and redaction — the gateway's DLP layer.

Design choice: this MVP uses pattern + checksum-based detection
(regex, Luhn check for card numbers) rather than an NER model. That's
a deliberate v1 scope decision, not a limitation nobody noticed:

  - Zero model download, zero extra runtime dependency, sub-millisecond
    per request — matters when this sits in front of every LLM call.
  - Catches the highest-value, highest-regulatory-risk categories
    (SSNs, card numbers, cloud credentials, emails, phone numbers)
    with very low false-positive rates because they're structurally
    distinctive.
  - Roadmap v2: plug in a proper NER model (e.g. Microsoft Presidio)
    behind the same `redact()` interface to also catch unstructured
    PII like names and addresses. The interface below is written so
    that swap doesn't touch any calling code.
"""

import re
from dataclasses import dataclass, field


@dataclass
class RedactionResult:
    redacted_text: str
    entities_found: list[str] = field(default_factory=list)

    @property
    def had_pii(self) -> bool:
        return len(self.entities_found) > 0


def _luhn_valid(number: str) -> bool:
    digits = [int(d) for d in number if d.isdigit()]
    if len(digits) < 13:
        return False
    checksum = 0
    parity = len(digits) % 2
    for i, digit in enumerate(digits):
        if i % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


_PATTERNS = {
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "PHONE": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b"),
    "AWS_ACCESS_KEY": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "GENERIC_API_KEY": re.compile(r"\b(sk|pk|key|token)[-_][A-Za-z0-9_-]{16,}\b", re.IGNORECASE),
    "IPV4": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "CREDIT_CARD": re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
}


def redact(text: str) -> RedactionResult:
    entities_found: set[str] = set()
    redacted = text

    for entity_type, pattern in _PATTERNS.items():
        if entity_type == "CREDIT_CARD":
            def _cc_sub(match: re.Match) -> str:
                candidate = match.group(0)
                if _luhn_valid(candidate):
                    entities_found.add("CREDIT_CARD")
                    return "[REDACTED:CREDIT_CARD]"
                return candidate
            redacted = pattern.sub(_cc_sub, redacted)
            continue

        if pattern.search(redacted):
            entities_found.add(entity_type)
            redacted = pattern.sub(f"[REDACTED:{entity_type}]", redacted)

    return RedactionResult(redacted_text=redacted, entities_found=sorted(entities_found))
