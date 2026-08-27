# ADR-008 — Location of the ShopStream Catalog

**Status:** Accepted · **Date:** 2026-08-27

## Decision

The ShopStream pattern tree is an **educational/reference catalog** under `docs/architecture/reference/`. Patterns that move into the product (resilience, adapter, metadata-scoped cache, usage) are distilled into individual ADRs; the e-commerce domain (orders/inventory/payments, saga, CQRS, Kafka, Istio, BFF, strangler fig) is **not copied** into the AsistanBro product tree.

## Consequences

The learning catalog stays separate from product code; over-engineering is avoided.
