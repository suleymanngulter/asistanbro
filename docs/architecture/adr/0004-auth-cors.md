# ADR-004 — Auth + CORS; Extension SecretStorage

**Status:** Accepted · **Date:** 2026-08-27

## Context

No auth; `allow_origins=["*"]`. The extension host axios path is not subject to browser CORS — the primary control is the API key.

## Decision

- API-key auth middleware (JWT not required).
- CORS: remove `*` → `localhost` allowlist. No "extension origin" allowlist is defined.
- `/health` is exempt from auth.
- Extension token lives in `context.secrets` (SecretStorage); never in settings/workspace config.
- No direct network calls from the webview to the backend.

## Consequences

Local-first: localhost allowlist + API key + auth-exempt health.
