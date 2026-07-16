# AI Security Gateway

A reference implementation of a security control point for LLM traffic — virtual API keys, PII/DLP redaction, prompt-injection scoring, multi-provider routing (cloud + local), and an immutable audit trail, all sitting in front of whatever models your org actually uses.

## Why this exists

The common objection: *"Bedrock already encrypts everything in transit and never leaves our VPC — why do we need a gateway in front of it?"*

That conflates two different problems. TLS protects the **pipe** between your app and the model provider. It says nothing about **what's inside the payload**, whether it should have been sent at all, or what happens once a response comes back. Specifically, encryption-in-transit does not:

- **Stop PII/secrets from reaching the model.** If a prompt contains a customer SSN or an internal API key, TLS delivers it perfectly securely to the provider — that's the problem, not the solution.
- **Detect prompt injection or jailbreaks.** Provider-side guardrails (Bedrock Guardrails included) are generic and tuned to what the vendor decided to catch, not your specific threat model.
- **Prevent shadow AI.** Nothing stops a developer from calling a public LLM API directly with company data, bypassing whatever governance you built around your sanctioned provider. That's a network-policy problem, not an encryption problem.
- **Unify governance across providers.** The moment you use more than one model backend (Bedrock + Vertex + a local model), you have separate policy islands with separate logs and no single audit trail — exactly what a SOC 2 or GDPR auditor asks for and what most orgs can't produce today.
- **Cover agentic tool-calling.** When an agent invokes tools (function calling / MCP), that traffic isn't "a prompt to a model" at all, and provider-side guardrails don't touch it.

Encryption secures the channel. This gateway secures the content, the context, and the paper trail — as a layer *in front of* Bedrock/Vertex/whatever, not a replacement for it.

## Architecture

```mermaid
flowchart LR
    Client[Client / App / Agent] -->|Bearer sk-gw-...| GW[AI Security Gateway]

    subgraph GW[" "]
        direction TB
        A[1. Auth\nvirtual key lookup] --> B[2. Rate limit\nper-team sliding window]
        B --> C[3. Budget check\nper-team spend]
        C --> D[4. PII / DLP redaction\nregex + Luhn, pre-request]
        D --> E[5. Prompt-injection scoring\nheuristic rules engine]
        E -->|BLOCK| X[Reject — provider never called]
        E -->|ALLOW / FLAG| F[6. Provider router]
        F --> G[7. Output-side redaction\nre-scan the response]
        G --> H[8. Audit log\nimmutable record]
    end

    F --> Ollama[(Local Ollama\nreal, zero-cost)]
    F --> Bedrock[(AWS Bedrock\nmock or live)]
    F -.future.-> Vertex[(GCP Vertex)]
    F -.future.-> MCP[(Agent / MCP tool calls)]

    H --> AuditDB[(Audit log + usage DB)]
```

Two things worth calling out in a demo: redaction and injection scoring both happen **before** any network call to a model provider — a leak that never leaves your network isn't a leak — and the provider layer is a plug-in adapter, so the same security pipeline runs identically no matter which model ends up serving the request.

## Stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI + Uvicorn | Async, typed, minimal overhead for a proxy sitting on every request |
| Auth | Virtual API keys (SHA-256 hashed, DB-backed) | Clients never see or use raw provider credentials |
| PII/DLP | Regex + Luhn checksum | Zero model download, sub-ms per request, low false-positive rate on structured PII; NER (Presidio) is the noted v2 upgrade for unstructured PII |
| Injection detection | Weighted heuristic rule engine | Transparent, tunable thresholds, fast; a trained classifier is the noted v2 upgrade |
| Storage | SQLite (SQLAlchemy ORM) | Zero external dependency for local/demo use; swapping to Postgres is a one-line `DATABASE_URL` change |
| Rate limiting | In-memory sliding window | Simple for a single instance; Redis token bucket is the noted horizontal-scale upgrade |
| Providers | Ollama (live), Bedrock (mock/live toggle) | Demo runs with zero cloud cost; adapter pattern makes adding Vertex/Azure OpenAI a single new file |
| Tests | pytest + curated attack corpus | PII samples, injection samples, and benign samples run through the real pipeline, not mocks of the security logic itself |
| Packaging | Docker + Docker Compose | `docker compose up` boots gateway + local model with one command |

## Quickstart

```bash
git clone <this-repo>
cd ai-security-gateway
docker compose up -d --build

# Pull a small local model (one-time)
docker exec -it $(docker compose ps -q ollama) ollama pull llama3.2

# Grab the bootstrap admin key
docker compose logs gateway | grep "ADMIN KEY"

# Run the full demo sequence (issues a team key, sends clean/PII/injection
# requests, shows the audit trail)
./scripts/demo.sh
```

Without Docker:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Testing

```bash
pip install -r requirements.txt
pytest -v
```

The suite covers:
- **PII redaction** — SSNs, emails, credit cards (with Luhn validation to avoid false positives on random 16-digit numbers), AWS keys, API tokens; confirms benign text passes through untouched.
- **Prompt injection** — a curated corpus of known jailbreak/injection patterns (`tests/attack_corpus.py`) scores above the block threshold; benign prompts score near zero.
- **Auth** — invalid/missing keys rejected, non-admin keys can't reach admin routes.
- **End-to-end** — full pipeline via `TestClient` with the provider mocked, asserting the provider *never receives* raw PII and is *never called* for a blocked injection attempt (checked via `monkeypatch`, not just response codes).
- **Rate limiting and budget enforcement** — a team configured with `rate_limit_rpm=1` gets a 429 on the second request within the window.

## Demo plan (for a recording)

1. Show the architecture diagram above (10s).
2. `docker compose up -d` (sped up in editing).
3. Run `scripts/demo.sh` on screen: clean prompt → normal response; PII prompt → show the redacted payload the model actually received; injection attempt → show the 400 and that the model was never called; audit log → show every decision logged with reasoning.
4. Close on the "why" argument above — this is the answer to "doesn't Bedrock already handle this."

## Roadmap (explicitly out of scope for v1, and why)

- **NER-based PII detection (Presidio)** for unstructured PII like names/addresses — v1 intentionally ships pattern-based detection for speed and zero extra dependencies.
- **ML-based injection classifier** — v1's rule engine is evadable by a determined attacker using obfuscation; that's a known limitation, not an oversight.
- **Redis-backed rate limiting** for multi-replica deployments.
- **Real Vertex AI / Azure OpenAI adapters**, following the same `BaseProvider` interface as Ollama/Bedrock.
- **MCP/agent tool-call governance** — applying the same redaction + injection pipeline to tool inputs/outputs, not just chat messages. This is the least-solved problem in the current AI gateway market and the most interesting direction to take this next.

## License

MIT — use it, fork it, argue with the design decisions.
