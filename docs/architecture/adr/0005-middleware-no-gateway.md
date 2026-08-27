# ADR-005 — Middleware Is Sufficient; No Separate Gateway

**Status:** Accepted · **Date:** 2026-08-27

## Decision

Rate limit, `X-Request-ID`, and call timeouts are implemented as FastAPI middleware. Nginx/Traefik are not added to Compose.

- Rate limit: **per-API-key** (single user).
- If a public deploy arises, a reverse proxy is evaluated in a separate ADR.

## Consequences

A single moving part (FastAPI); request-id enables log correlation.
