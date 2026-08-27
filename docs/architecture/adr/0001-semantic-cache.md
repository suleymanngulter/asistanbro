# ADR-001 — Semantic Cache: Read-through, Metadata-Scoped Retrieval, and Scoped ID

**Status:** Accepted · **Date:** 2026-08-27

## Context

`ask.py` writes `provider`/`model` metadata into the cache; however, `query()` uses only `query_text` + threshold. Critical write-side bug: `_generate_id` hashes text only, so the same prompt with a different model overwrites the same record on `add()`.

## Decision

- Naming: **read-through semantic cache**, not cache-aside.
- **ID scope:** `_generate_id` includes `provider` + `model` (+ `temperature`) in addition to the `query_text` hash. Inputs are normalized (`provider`/`model` lower-case, `temperature` fixed precision).
- **Retrieval:** queries are narrowed with a metadata filter; `where` fields must match the set included in the ID.
- Prompt normalization runs before the threshold (trim, whitespace collapsing).
- A different embedding model = a separate collection.
- Cache records gain a `saved_cost_usd` field (with ADR-006).
- **Migration:** existing records lack temperature metadata and become invisible under `where`. Recommended: invalidate the entire old cache on deploy.

## Consequences

Changing models does not produce stale answers on write or read.
