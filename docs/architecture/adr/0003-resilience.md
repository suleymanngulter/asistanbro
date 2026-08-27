# ADR-003 — Resilience: Retry + Timeout + Circuit Breaker

**Status:** Accepted · **Date:** 2026-08-27

## Context

On provider calls, 429, quota, and latency are the most common failure modes. There is no separate gateway (ADR-005).

## Decision

- `backend/resilience/`: retry (exponential backoff + full jitter), timeout, circuit breaker.
- **Retry policy:** "idempotent" language is rejected. Retry-safe for UX; duplicate billing accepted.
  - Retry only before a response is received: timeout, connection, 429.
  - 5xx retry is **off** by default via config (`retry_after_5xx: false`); when enabled, "duplicate billing accepted" is logged.
- Breaker state is **in-process**, assuming a **single worker**. Counters are based on logical `call_provider` (N retries = 1 failure).
- Auth errors do not change breaker state (`record_ignored`).
- Multi-worker Redis is a separate ADR; no Redis for now.
- Sync provider calls are wrapped with `asyncio.to_thread` (not cancellable after thread timeout — an accepted limit).

Implementation guide: checklist #1 tests T1–T14.

## Consequences

Consistent behavior on a single worker; cost impact is deliberately documented.
