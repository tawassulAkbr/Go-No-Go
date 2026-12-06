# Phase 0–8 Acceptance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the implemented Phase 0–8 paths repeatably verifiable and complete every acceptance step supported by the available workstation, cluster and data.

**Architecture:** Keep production code and evidence separate. Add small scripts that run the same real Kubernetes and evaluation checks each time, then capture measured outputs in phase evidence. Human labels, second-PC results and trained weights remain explicitly pending until those inputs exist.

**Tech Stack:** PowerShell, Bash, Python 3.12, pytest, Docker, k3d/Kubernetes, GitHub Actions.

**Spec:** `docs/rule.md`, `docs/Project.pdf` Figure 1, `docs/Phases/P00_windows_setup.md` through `P08_finetuning_and_scorer.md`.

## Global Constraints

- No fabricated human reviews, GPU runs, Jenkins runs, network-policy outcomes, or model comparison numbers.
- M5 alone gets external egress; labels and policy enforcement must be checked in a running cluster.
- The model must never decide the final verdict; M11 remains deterministic.
- Do not fill the C: drive or saturate the 8 GB workstation to simulate full deployment.
- Do not commit credentials, model weights, or reviewer identities on their behalf.

## Review Focus

- Policy probes that finish before the controller installs firewall rules must not count as a pass.
- A started validation run must not be described as a completed verdict.
- A missing human relevance baseline must remain visible rather than yielding a green quality gate.
- A missing GGUF must keep the scorer unready rather than silently serving a base model as fine-tuned.
- A hand-checked example count must be verified from actual reviewer fields and unique ideas.

---

### Task 1: Repeatable Kubernetes egress proof

**Files:** `scripts/verify_network_policy.py`, `scripts/tests/test_verify_network_policy.py`, `docs/evidence/phase0-8/`.

- [x] Write a failing test for the early-success race and never-enforced policy.
- [x] Implement a bounded probe that waits for policy enforcement, then tests normal blocked egress and M5-labelled allowed egress.
- [x] Run the probe on `k3d-idea-validator`; save exact outputs, exit code and resource usage.
- [ ] Run focused tests and commit.

### Task 2: Phase 6 retrieval acceptance gate

**Files:** `eval/retrieval/`, `.github/workflows/pr-checks.yml`, `docs/Phases/P06_knowledge_base_and_analyst.md`.

- [x] Inspect the current review sheet, import validator, run script and CI condition.
- [x] Make missing human labels an explicit non-passing acceptance status without inventing a baseline; retain a green code-only CI job if the project needs it.
- [x] Run the retrieval code and metrics tests on the committed snapshot; record measured results separately from human relevance metrics.
- [ ] Commit the reproducible check and status.

### Task 3: Phase 7 and 8 integration readiness

**Files:** `services/orchestrator/`, `services/scorer/`, `jobs/finetune/`, tests and evidence.

- [x] Review model, scorer and orchestration routes against `rule.md` and Figure 1 for concrete defects.
- [x] Fix defects with focused failing tests first, then run the CI-equivalent suite.
- [x] Verify which datasets, GPU artifacts, secrets and cluster resources exist, and record exactly which model evaluations can run.
- [ ] Commit verified fixes and evidence.

### Task 4: Final phase status and integration

**Files:** `README.md`, `docs/evidence/phase0-8/`, `docs/ai-usage-log.md`.

- [ ] Run code, UI, manifest and available live-cluster checks.
- [ ] Update each P0–P8 phase status with observed result and remaining input or environment dependency.
- [ ] Push verified commits to `dev` under the user's standing instruction; confirm Actions result.
