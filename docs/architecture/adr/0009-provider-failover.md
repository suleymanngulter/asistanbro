# ADR-009 — Provider Failover (Primary → Fallback)

**Status:** Accepted · **Date:** 2026-08-27  
**Related:** Checklist **#7**; ADR-002 extension (failover deferral closed). ADR-003 `call_provider` signature unchanged.

## Context

When the circuit breaker was OPEN or retries were exhausted, `/ask` returned 503 directly. For a cost-focused product that needs continuous service, a single backup provider is enough.

## Decision

- `services/llm_router.py` → `call_with_failover`: primary `call_provider` → failover-eligible error → fallback `call_provider`.
- Failover errors: `CircuitOpenError`, `ProviderTimeoutError`, `RateLimitError`, `AuthError`. `ValueError` (validation) does not trigger failover.
- `GenerateResult` fields: `provider`, `model_name` (usage + cache are written with the provider that actually ran).
- Config: `routing.primary` / `routing.fallback`. If absent, `provider.name`/`model` is used as primary.
- Explicit `body.provider` → failover off (deterministic).
- Cache: primary scope miss → fallback scope miss → primary LLM → (error) → fallback LLM.
- Scope: `/ask` only. The agent path uses its own provider config.
- Half-open / return to primary: inside the breaker; the router is unaware.
- Chaining (N>1 backups): not now.

## Consequences

If primary is down but fallback is up, the user gets 200; usage/cache are recorded with the real provider/model.
