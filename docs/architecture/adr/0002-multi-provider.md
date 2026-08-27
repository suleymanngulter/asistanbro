# ADR-002 — Multi-Provider: Adapter + Factory + Extended Return Type

**Status:** Accepted · **Date:** 2026-08-27

## Context

Groq/Gemini/OpenRouter are wrapped with Adapter + Factory; `generate_response → str` makes usage parsing impossible.

## Decision

- Interface expansion (with checklist #3): `generate_response → GenerateResult { text, usage?, estimated }`.
- Shared error classes: `backend/providers/errors.py` (`RateLimitError`, `AuthError`, `ProviderTimeoutError`, …).
- `BaseProvider.name: str` contract (resilience breaker key).
- Failover: [ADR-009](0009-provider-failover.md) (`call_with_failover`; checklist #7).
- `GenerateResult` fields: `text`, `usage?`, `estimated`, `provider?`, `model_name?`.
- Provider selection remains config-driven (`routing` + `provider`).

## Consequences

A new provider is one adapter file; usage is fed from a single place; failover is in ADR-009.
