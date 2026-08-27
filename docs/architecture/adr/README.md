# Architecture Decision Records (ADR)

**Status:** Accepted (rev. 2) · **Date:** 2026-08-27  
**Scope:** FastAPI backend + VS Code extension + ChromaDB semantic cache

The ShopStream pattern catalog is educational documentation only; it is not copied into the product tree (ADR-008). Reference: `docs/architecture/reference/`.

| ADR | Title |
|-----|--------|
| [0001](0001-semantic-cache.md) | Semantic cache: read-through + metadata-scoped retrieval + scoped ID |
| [0002](0002-multi-provider.md) | Multi-provider: Adapter + Factory + GenerateResult |
| [0003](0003-resilience.md) | Resilience: retry + timeout + circuit breaker |
| [0004](0004-auth-cors.md) | Auth + CORS + SecretStorage |
| [0005](0005-middleware-no-gateway.md) | Middleware is sufficient; no separate gateway |
| [0006](0006-cost-usage.md) | Cost/usage: SQLite + UsageService |
| [0007](0007-docker-compose.md) | Docker Compose: single service + volume |
| [0008](0008-shopstream-catalog.md) | Location of the ShopStream catalog |
| [0009](0009-provider-failover.md) | Provider failover: primary → fallback |

## Implementation checklist

| # | Item | ADR |
|---|-------|-----|
| 0 | Write the ADR set | — |
| 1 | Provider retry + timeout + circuit breaker | 003 |
| 2 | API auth + CORS localhost + SecretStorage | 004 |
| 3 | GenerateResult + cost/usage | 002+006 |
| 4 | Rate limit (per-key) + request-id | 005 |
| 5 | Docker Compose | 007 |
| 6 | Cache hardening | 001 |
| 7 | Provider failover | 009 |

## Out of scope for now

Saga · CQRS · Event sourcing · Kafka · Istio · BFF · Canary/chaos/GitOps · Separate reverse proxy · Redis (while on a single worker) · UUID cache ID · Postgres · JWT · E-commerce domain services
