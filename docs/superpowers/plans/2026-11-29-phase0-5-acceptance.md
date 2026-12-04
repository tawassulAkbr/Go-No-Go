# Phase 0–5 Acceptance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make P0–P5 acceptance reproducible on Tawassul's workstation, run every check possible here, and record only observed evidence before pushing to `dev`.

**Architecture:** Keep deployment tests in `scripts/` and measured evidence in `docs/evidence/`; do not weaken the product services or mark team checks complete without observations. Use the existing Docker/Kubernetes stack, M11 engine and gateway. Create a labelled-set calibration path that refuses to claim human tuning from generated data.

**Tech Stack:** PowerShell, Bash, Python 3.12, Docker, k3d/Kubernetes, GitHub Actions/Jenkins.

**Spec:** `docs/rule.md`, `docs/project_completion.md`, `docs/Phases/P00_windows_setup.md` through `P05_gateway_and_ui.md`, and `docs/Project.pdf` Figure 1.

## Global Constraints

- P0 requires both PCs to pass the checker and Docker hello-world; the local agent can observe only Tawassul's PC.
- P2 requires `k3d-idea-validator`, Ready pods, a real browser/API smoke run and Jenkins delivery; do not treat manifests as runtime proof.
- P3 keeps M11 deterministic; threshold calibration requires a team-labelled verdict set and a held-out check.
- P4 requires at least 1,500 cards from at least three sources, a repeatable no-duplicate ingestion run, and a scout CronJob run.
- P5 requires authenticated UI/gateway behavior in the integrated stack, with no demo verdict represented as a real result.
- Keep secrets out of the repository and command output; changes push to `dev` using `tawassulAkbr` as requested.

## Review Focus

- A missing `k3d-idea-validator` context must fail deployment probes before touching another cluster.
- A missing Jenkins instance or credentials must leave sign-off pending, not create invented build evidence.
- A partial or unreviewed labelled set must not tune production thresholds.
- NetworkPolicy must be tested from both M5 and a non-M5 pod, not inferred from YAML alone.
- A smoke check must call current authenticated gateway routes; the old `/api/demo/validate` endpoint is obsolete.

---

### Task 1: Workstation evidence and prerequisites

**Files:** Create `scripts/collect_p0_evidence.ps1`; update `docs/Phases/P00_windows_setup.md` and `docs/Phases/P02_manual_signoff.md` as needed.

**Interfaces:** `collect_p0_evidence.ps1 -OutputPath <path>` runs the existing checker and Docker hello-world, writes exit codes and non-secret tool versions.

- [ ] Write a safe evidence capture script that records failures as failures, redacts auth output and tests Docker hello-world.
- [ ] Test it on Tawassul's PC; keep Ayesha's result explicitly pending until supplied by her.
- [ ] Install or locate missing tools where possible, rerun the checker, and commit observed evidence.

### Task 2: Correct current deployment smoke checks

**Files:** Modify `scripts/smoke_test.sh`; add a focused shell or Python test for its route contract; update P2 sign-off instructions.

**Interfaces:** `SMOKE_BASE_URL`, `SMOKE_EMAIL`, `SMOKE_PASSWORD` come from environment; smoke checks current `/api/health`, auth, profile, market and Validate routes via gateway.

- [ ] Pin a test that fails on obsolete `/api/demo/validate`.
- [ ] Replace it with an authenticated current-flow probe, including Ready pods and a non-demo verdict/run response.
- [ ] Run locally and, if a target cluster can be created, run against ingress; commit.

### Task 3: Cluster and NetworkPolicy acceptance

**Files:** Create `scripts/verify_cluster.ps1` or `.sh`; create `scripts/verify_egress.sh`; update P2/P4 sign-off docs.

**Interfaces:** Both scripts refuse any context except `k3d-idea-validator`, test all Ready pods, one scout CronJob completion, and outbound M5 versus non-M5 behavior.

- [ ] Add explicit context and namespace guards and tests for expected failure paths.
- [ ] Create the target cluster if tooling/resources permit; apply manifests only after the guard succeeds.
- [ ] Capture real results or leave each check pending with its observed blocker; commit.

### Task 4: Evidence-backed P3 threshold calibration

**Files:** Create `eval/verdict/tune.py`, schema/sample data and tests; update P3 documentation.

**Interfaces:** Tool consumes team-reviewed JSONL cases, searches threshold candidates on training split, reports held-out confusion/error counts, and refuses unreviewed or too-small data.

- [ ] Test the rejection of AI drafts/missing reviewer labels and split leakage.
- [ ] Implement reproducible tuning and report output without changing production `config/verdict.yaml` automatically.
- [ ] Run against available data; keep production tuning pending if human labels are absent; commit.

### Task 5: P4 repeat ingestion and scout proof

**Files:** Create `scripts/verify_ingestion.py` or `.ps1`; update P4 operations notes.

**Interfaces:** Counts `cards` by source before/after a second snapshot ingest and fails if duplicates appear; verifies a real scout Job status in the guarded cluster.

- [ ] Test source/card minimums and duplicate failure detection.
- [ ] Run the repeat ingest where Postgres is available, and record counts; commit.

### Task 6: Integrated P5 product check and sign-off ledger

**Files:** Add an authenticated API/browser acceptance command and `docs/evidence/phase0-5/README.md`; update P5 and root README only with observed facts.

**Interfaces:** Checks register/login, profile update, market search, Validate run/approval/verdict, history and sign-out behavior; reports missing dependencies without claiming success.

- [ ] Run the existing UI/Python suites and the new current-flow smoke on the available stack.
- [ ] Record observed results, remaining external dependencies and commit.
- [ ] Push verified commits directly to `dev` in several meaningful commits, respecting the user's upper bound of 15.
