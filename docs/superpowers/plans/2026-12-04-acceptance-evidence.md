# Acceptance Evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Verify live Discover and Validate results while preserving provenance gates for Phase 12 labels and model training.

**Architecture:** Resolve Analyst gap citations against the live KB, not the Gateway's bundled snapshot. Run authenticated end-to-end checks and record actual outputs. Keep Phase 12 and model claims pending until the required independent reviews and GPU output exist.

**Tech Stack:** Python, FastAPI, pytest, Kubernetes, Redis, Kaggle notebook.

**Spec:** `docs/Phases/P09_discover_challenge_whatif.md`, `docs/Phases/P12_labelling_and_tuning.md`, `jobs/finetune/README.md`.

## Global Constraints

- Never enter member verdicts or checked examples on someone else's behalf.
- Preserve source URLs, exact KB quotes, and evidence IDs.
- Do not report a trained GGUF without a real model file and checksum.

## Review Focus

- A gap citing a new KB card must reach Ideation after ingestion.
- An unknown evidence ID must be excluded without inventing a quote.
- An empty evidence resolution must return a clear error.
- A candidate awaiting Validate input must not be presented as a completed verdict.
- A scoring claim unsupported by its quote must remain abstained.

---

### Task 1: Live gap evidence resolution

- [x] Add a failing KB API test for resolving exact citation IDs.
- [x] Add a failing Gateway test for citations absent from the bundled snapshot.
- [x] Implement the minimal KB resolver and Gateway integration.
- [x] Run focused and full tests, then deploy both services locally.

### Task 2: Live Discover and Validate

- [ ] Run authenticated Discover Ideas for a cited niche and save ranked output.
- [ ] Run Full Validate for a source-supported idea and save Critic results.
- [ ] Record failures as observed; do not force a verdict.

### Task 3: Phase 12 and fine-tuning inputs

- [x] Audit saved completed runs and review sheets against the acceptance gate.
- [x] Prepare any valid blind candidate exports and pending review templates.
- [ ] Run dataset, leakage, training, and comparison gates only on available inputs.
- [ ] Record exact remaining inputs and any external access blockers.
