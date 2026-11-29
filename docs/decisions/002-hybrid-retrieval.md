# ADR 002: Hybrid retrieval with cited evidence

**Status:** implementation selected; quality decision pending two-member evaluation.

**Date:** 2026-11-29

**AI use:** Codex drafted this record and implementation. No retrieval-quality numbers are claimed until the members verify labels and run the benchmark.

## Context

The ingestion job already stores 512-dimensional hashed vectors and card/chunk IDs in Qdrant. Keyword search finds exact product and technology names, while the vector leg can retrieve related token sets. The brief requires hybrid search and reranking, plus reproducible evidence IDs.

## Decision

M6 keeps the existing index, searches Qdrant and BM25 over the same cards, combines ranks with reciprocal-rank fusion, then reranks the top 30 chunks with a packaged cross encoder. Search filters apply to both legs. Responses retain chunk IDs, card IDs and public URLs. The model is baked into the image so a pod can search without internet egress. Redis keys include the card-set version.

## Evidence and follow-up

The repository has 2,297 cards from three sources. A 20-query candidate sheet and the four-mode measurement script exist. The team must verify the queries and relevance IDs, create `baseline.json`, compare measured recall@5/MRR/nDCG@10, and amend this record with the actual numbers. Until then, hybrid retrieval is an implementation choice, not a proven quality improvement.
