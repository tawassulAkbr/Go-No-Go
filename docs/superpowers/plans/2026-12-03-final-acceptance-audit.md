# Final Acceptance Audit Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` in this checkout. The project brief and `docs/project_completion.md` are the acceptance specification.

**Goal:** Run the complete local stack, fix reproducible implementation defects, and publish only evidence-backed acceptance results.

**Architecture:** Retain the existing 14-service Kubernetes design, deterministic verdict engine, M5 model boundary, and evidence gates. Repair a service only after the failing boundary is identified; do not turn unsupported scores or missing gaps into success data.

**Tech Stack:** Python/FastAPI, React/Vite, PostgreSQL, Redis, Qdrant, Ollama, Docker, k3d, Jenkins, GitHub Actions.

**Spec:** `docs/project_completion.md`, `docs/Phases/P12_labelling_and_tuning.md`, and `docs/Phases/P13_report_and_submission.md`.

## Global Constraints

- A reported cited gap must be supported by real, distinct public cards.
- Six final Validate scores must retain valid evidence and pass Critic review.
- Two-member independent labels, student signatures, a trained model and another PC's fresh-clone test cannot be asserted from an automated run.
- Keep the core report at most ten pages; screenshots are a separate appendix.
- Commits and PR must use Ayesha's configured identity and target `dev`.

## Review Focus

1. A cited score is discarded because of malformed model output, not because evidence is absent.
2. A repeated user request is accidentally treated as a gap without independent sources.
3. Gateway disconnections mask a completed persisted run.
4. The report core and appendix disagree about card counts, deployment SHA, or evaluation state.
5. A green CI job is mistaken for a human-reviewed acceptance result.

### Task 1: Live E2E and root-cause record

**Files:** `docs/evidence/phase12/`, `scripts/smoke_gateway.py` if a verified client defect exists.

- [ ] Run all containers and check workload readiness and ports.
- [ ] Run basic and full Validate smoke through the ingress; inspect saved state and service boundaries.
- [ ] If a code defect is reproduced, add a failing focused test, fix one cause, rerun that test and the affected suite.
- [ ] Record the exact passed and failed conditions.

### Task 2: Discover and evaluation inputs

**Files:** `services/analyst/src/analysis.py`, `services/analyst/tests/test_analysis.py`, `eval/`, and evidence records only if findings justify changes.

- [ ] Inspect actual issue/card text and citations for independent recurring demand.
- [ ] Change the detector only for a reproducible false negative; test red then green.
- [ ] Check the two-reviewer retrieval baseline, checked scoring set, trained model and nightly job artifacts without fabricating them.

### Task 3: Final verification and report

**Files:** `docs/Submission_Report_Draft.html`, PDFs, `docs/screenshots/`, `docs/evidence/`.

- [ ] Run applicable Python and UI tests, manifest render, and live platform checks.
- [ ] Update report body, measured table and appendix from fresh results; inspect the rendered PDF.
- [ ] Keep unavailable human/model results explicitly open.

### Task 4: Delivery

- [ ] Review the diff, secret scan and git author; commit as Ayesha.
- [ ] Push the branch and create a PR against `dev`.
- [ ] Verify the final PR head's checks and report any failures.
