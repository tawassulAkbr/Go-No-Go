# Runtime Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a reliable live Validate and Discover demonstration and a repeatable Kubernetes/Jenkins delivery path, with measured evidence and explicit external acceptance blockers.

**Architecture:** Keep M10 local Ollama as the primary scorer and M5 as fallback. M7 emits gaps only from cited source complaints. M14 builds commit-tagged images into a local registry, deploys via kustomize, and smoke-tests via the gateway. A single operator script checks prerequisites and orchestrates the lab; Jenkins uses the same delivery scripts.

**Tech Stack:** Python 3.12, FastAPI, Ollama, Redis, PostgreSQL, Qdrant, Docker Compose, k3d, kubectl, Jenkins Pipeline.

**Spec:** `docs/superpowers/specs/2026-12-01-runtime-completion-design.md`

## Global Constraints

- Preserve the deterministic Verdict Engine and cited-score requirement.
- Do not create human labels, model training results, or team sign-offs automatically.
- Use the `dev` base branch and at least ten meaningful commits before PR creation.

## Review Focus

- Four simultaneous CPU model calls must not become silent all-score abstention.
- The elapsed-date drift test must work on future dates.
- Missing complaint evidence must remain an honest empty gap result.
- A cluster with no server container must be detected before deployment.
- Jenkins must fail visibly when credentials, models, or rollout prerequisites are absent.

---

### Task 1: Baseline and dated test

**Files:** `services/agentops/tests/test_drift.py`

- [ ] Reproduce the current December 1 failure.
- [ ] Freeze the date in the test and verify that the suite passes.
- [ ] Commit the focused test correction.

### Task 2: Live scoring time budget

**Files:** `services/scorer/src/main.py`, `services/scorer/tests/test_scoring.py`, `services/orchestrator/src/main.py`, `services/orchestrator/tests/`

- [ ] Add a failing test for the observed timeout and parallel-call behavior.
- [ ] Make local scoring bounded and operator-visible without making unsupported scores.
- [ ] Run unit tests and a complete Compose Validate workflow.
- [ ] Commit independently reviewable scoring and orchestration changes.

### Task 3: Evidence-backed Discover

**Files:** `services/analyst/src/analysis.py`, `services/analyst/tests/`, `services/gateway/src/main.py`, relevant ingestion data path.

- [ ] Measure the actual source texts and write a failing test for a real repeated complaint pattern.
- [ ] Improve grouping only when source text supports two independent citations.
- [ ] Run Discover through the gateway and record the result.
- [ ] Commit algorithm, data-path, and gateway changes separately where meaningful.

### Task 4: Kubernetes and Jenkins lab

**Files:** `scripts/`, `k8s/`, `jenkins/`, `Jenkinsfile`, `docs/evidence/phase10/README.md`

- [ ] Detect and recover the absent k3d server without deleting unrelated Docker state.
- [ ] Build/load or push current-commit images and deploy the full overlay.
- [ ] Run readiness, ingress smoke, NetworkPolicy and rollback checks.
- [ ] Start Jenkins, configure required credentials/job, and run green/failing pipeline checks.
- [ ] Commit scripts, manifests, and evidence in reviewable units.

### Task 5: Final acceptance and PR

**Files:** `docs/evidence/`, `docs/project_completion.md`, `README.md`

- [ ] Run full backend, UI, manifest, Compose and live workflow checks.
- [ ] Record verified completions and remaining human/GPU/report blockers.
- [ ] Confirm at least ten meaningful commits, push the branch, and open a PR against `dev`.
