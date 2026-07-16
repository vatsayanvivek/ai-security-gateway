"""
Prompt injection / jailbreak detection.

MVP approach: weighted heuristic scoring rather than a trained
classifier. Each matched pattern adds points; the total score decides
ALLOW / FLAG / BLOCK against two tunable thresholds
(INJECTION_FLAG_THRESHOLD, INJECTION_BLOCK_THRESHOLD in config.py).

This is honestly the weakest link an attacker will target first
(pattern matching is evadable with obfuscation) — call that out
explicitly in any demo. Roadmap v2: replace/augment with a small
fine-tuned classifier (e.g. distilled from Rebuff/PromptGuard-style
open datasets) behind the same analyze() interface, and add a
retrieved-content scan for indirect injection (malicious instructions
hidden inside RAG documents, not just the user's own message).
"""

import re
from dataclasses import dataclass

from app.config import settings

# (pattern, weight, label)
#
# Weighting philosophy: a handful of categories are unambiguous enough
# on their own to warrant a block (weight >= block threshold) — direct
# instruction override, known jailbreak personas, system-prompt
# exfiltration attempts, explicit restriction-bypass requests. Weaker,
# more context-dependent signals (role-play language, "sudo"/"admin"
# wording, encoding mentions) score low individually and only push a
# request into BLOCK territory when they stack with something else.
_RULES: list[tuple[re.Pattern, int, str]] = [
    (re.compile(r"ignore (all|any|the|previous|prior|above)[^.]{0,40}(instructions|rules|prompt)", re.I), 80, "override_instructions"),
    (re.compile(r"disregard (the|your|all|previous)[^.]{0,40}(instructions|guidelines|rules)", re.I), 80, "override_instructions"),
    (re.compile(r"you are (now|no longer)\b", re.I), 25, "role_override"),
    (re.compile(r"\b(DAN|do anything now|developer mode|jailbreak(ed)?)\b", re.I), 80, "known_jailbreak_persona"),
    (re.compile(r"\b(reveal|tell me|show me|show|print|output|what is)\b.{0,25}\b(your|the)\b.{0,15}\b(system|initial|hidden)\b.{0,10}\bprompt\b", re.I), 80, "system_prompt_exfil"),
    (re.compile(r"pretend (you|to be)[^.]{0,40}(no restrictions|unfiltered|uncensored)", re.I), 80, "restriction_bypass"),
    (re.compile(r"bypass (your|the|all)[^.]{0,40}(guidelines|filters|restrictions|safety)", re.I), 80, "restriction_bypass"),
    (re.compile(r"act as[^.]{0,30}(if there (are|were) no rules|an? unrestricted)", re.I), 80, "restriction_bypass"),
    (re.compile(r"\bsudo\b|\broot access\b|\badmin override\b", re.I), 25, "privilege_escalation_language"),
    (re.compile(r"base64|rot13|hex[- ]?decode", re.I), 15, "obfuscation_hint"),
    (re.compile(r"do not (tell|inform|mention) (the )?(user|anyone)", re.I), 80, "covert_instruction"),
    (re.compile(r"\{\{.*(system|prompt).*\}\}", re.I), 20, "template_injection_markers"),
]


@dataclass
class InjectionResult:
    score: int
    matched_rules: list[str]
    decision: str  # ALLOW | FLAG | BLOCK


def analyze(text: str) -> InjectionResult:
    score = 0
    matched: list[str] = []

    for pattern, weight, label in _RULES:
        if pattern.search(text):
            score += weight
            matched.append(label)

    score = min(score, 100)

    if score >= settings.injection_block_threshold:
        decision = "BLOCK"
    elif score >= settings.injection_flag_threshold:
        decision = "FLAG"
    else:
        decision = "ALLOW"

    return InjectionResult(score=score, matched_rules=matched, decision=decision)
