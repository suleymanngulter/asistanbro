# ADR-006 — Cost/Usage: SQLite + UsageService

**Status:** Accepted · **Date:** 2026-08-27

## Context

The product is cost-focused; there is no persistent usage/cost record — a core feature, not a "later" item.

## Decision

- `usage_service.py` + SQLite (`usage.sqlite`).
- Source: ADR-002 `GenerateResult.usage`; otherwise ~characters/4 with `estimated: true`.
- On cache hit, `saved_cost_usd` is recorded.
- Price table lives in config ($ / 1M tokens, provider+model); no hardcoding.
- Schema: `timestamp, provider, model, prompt_tokens, completion_tokens, cost_usd, cached, saved_cost_usd, latency_ms, request_id`.
- Postgres is not required.

## Consequences

"How much did cache save me this month?" is answered with a single query.
