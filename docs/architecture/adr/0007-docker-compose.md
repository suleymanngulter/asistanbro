# ADR-007 — Docker Compose: Single Service + Volume

**Status:** Accepted · **Date:** 2026-08-27

## Decision

Compose includes only the backend; SQLite and ChromaDB bind to **named volumes**. Redis/Nginx/otel are not added. The healthcheck hits `/health` (auth-exempt). Secrets are not baked into the image; env / `.env` (gitignore).

## Consequences

`docker compose up` runs end-to-end on a clean machine.
