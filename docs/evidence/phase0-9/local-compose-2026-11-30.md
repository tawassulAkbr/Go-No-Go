# Local Phase 0–9 run — 2026-11-30

This is a Docker Compose run on Tawassul's Windows workstation, not a Kubernetes or two-member sign-off. It records observed results without treating an abstention or missing human review as a completed acceptance test.

## Running application

- `docker compose --profile app up -d --no-build` started all 18 application and data containers. The UI was served at `http://127.0.0.1:5173`; its `/api/health` proxy and gateway `/ready` returned HTTP 200.
- `scripts/smoke_gateway.py` passed through the UI proxy: readiness, registration, profile, snapshot search, validation start, and owner-scoped run retrieval.
- A disposable account completed a live Validate run after answering the hours clarifier. The run reached `CARD`, saved an idea and returned `INSUFFICIENT_EVIDENCE`, with no numeric score. Version history returned one version; what-if reported unavailable because evidence-backed scores were absent. An evidence-free challenge returned `insufficient_evidence`, and comparison of two saved ideas returned both records.
- The model tool returned HTTP 502 for live scorer calls. The Ollama container had no models installed (`ollama list` was empty). The service correctly abstained; no GO/PIVOT/NO-GO score or supported what-if version was demonstrated.

## Data and checks

- Snapshot ingestion added 2,297 cards: Hacker News 847, RubyGems 850, crates.io 600. Replaying the same snapshot added **0** and dropped 2,297 duplicates.
- PostgreSQL counted the same 2,297 cards; Qdrant reported 2,433 points. KB `/ready` returned 2,297 cards, and a live `/search` query returned three results. Analyst `/ready` returned 2,297 cards and eight niches, but `/gaps` returned **zero** source-cited gaps. The Phase 9 Discover-Ideas path therefore cannot produce a ranked candidate list from this snapshot without additional qualifying evidence.
- CI-equivalent backend suite: **190 passed, 4 skipped**, Verdict Engine branch coverage **100%**. Ruff and mypy passed. UI: **13 tests passed**, ESLint, TypeScript, and production Vite build passed.
- `scripts/check_env.ps1` exited **1**. It found no Ubuntu WSL2, `gh`, launcher-managed Python 3.12, LTS Node, Helm, or k3d; C: had **3.4 GB free** against the required **40 GB**. Windows, Git, Docker, Compose, Linux Docker daemon, and kubectl client checks passed.

## Acceptance by phase

| Phase | Observed here | Still needed for the plan's Done-when check |
|---|---|---|
| P0 | Docker and tool checks ran. | Checker exit 0 on both PCs; Ayesha's workstation evidence was not supplied. |
| P1 | Shared contracts and PR checks exist. | Both-PC import/hook evidence and team review/sign-off. |
| P2 | Compose app runs. | Target k3d deployment, stub and full pod proof, Jenkins delivery and rollback evidence. |
| P3 | Verdict tests and 100% branch coverage pass; container responds. | Team-labelled threshold-tuning set and held-out confusion matrices. |
| P4 | Three-source 2,297-card store and zero-duplicate replay verified locally. | Scout CronJob run on the target cluster. |
| P5 | Authenticated gateway smoke and UI checks pass; local UI is served. | Browser journey and completed evidence-backed verdict in the target environment. |
| P6 | KB search and eight niches run on the local store. | Two-member human judgments for the 20-query quality baseline and active gate; qualifying gap evidence. |
| P7 | Live run, clarifier, persistence and an honest abstention observed. | Hosted or local model scores, evidence-backed verdict, approval and trace browser proof on the target cluster. |
| P8 | Scorer fallback code and tests exist. | 300 eligible examples, 60 hand-checked labels, GPU training, GGUF release/checksum, resource sample and three-model comparison. |
| P9 | History, abstention challenge, compare and what-if-unavailable path observed. | Cited gaps, ranked validated ideas, supported challenge and what-if v2, integrated browser screenshots. |

The user confirmed that the missing human labels and second-PC result are not available outside the repository. No AI-generated labels are credited to either member.
