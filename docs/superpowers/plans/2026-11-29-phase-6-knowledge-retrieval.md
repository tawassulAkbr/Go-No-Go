# Phase 6 Knowledge Retrieval Implementation Plan

> **For agentic workers:** Execute these tasks in order in this branch, with a reviewable commit per completed unit.

**Goal:** Deliver cited hybrid retrieval, niche trends and gaps over the project's collected card snapshot.

**Architecture:** M6 reads the existing Qdrant `idea_cards_v1` vectors and live Postgres cards, with the committed snapshot as an offline fallback. It fuses vector and BM25 ranks, reranks candidates, validates cited evidence, and exposes coverage statistics. M7 consumes the same cards to compute named niches, monthly counts, trend labels and cited gap candidates without inventing customer demand.

**Tech Stack:** Python 3.12, FastAPI, Pydantic contracts, Qdrant, BM25, FastEmbed cross encoder, Redis and pytest.

**Spec:** `docs/Phases/P06_knowledge_base_and_analyst.md` and `docs/rule.md` sections 3, 5, 7 and 14.

## Global Constraints

- Keep every result tied to a real card ID, source and public URL.
- Internet access remains in M5. Models must be bundled in images before runtime.
- Preserve the existing 512-dimensional Qdrant index built by ingestion.
- Do not label AI-drafted relevance judgments as human judgments.

## Tasks

1. Implement validated M6 search requests, snapshot loading and keyword ranking. Test filters and citation identity.
2. Add Qdrant vector leg, reciprocal rank fusion and deterministic fallback behavior. Test with in-memory Qdrant.
3. Add cross encoder reranking, model packaging and result trace metadata. Test ranking and offline readiness.
4. Add M6 stats and versioned Redis cache. Test freshness, coverage and cache key changes.
5. Add M7 niche grouping, monthly series, trend labels and cited gap candidates. Test toy datasets.
6. Add recompute workflow and ingestion integration using internal service DNS and no direct web calls.
7. Add retrieval metrics and 20-query review template. Establish the CI gate only after human relevance labels are supplied and verified.
8. Update API docs, Phase 6 status, AI usage log and decision record with measured results. Build images and run the project checks.

**Review focus:** empty queries; malformed date filters; stale cards; unavailable Qdrant or reranker; no false evidence IDs; no unsupported gap claims.
