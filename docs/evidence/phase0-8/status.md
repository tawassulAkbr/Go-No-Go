# Phase 0–8 acceptance audit — 2026-11-29

This is an evidence ledger, not a claim that every phase is signed off. It follows `docs/rule.md`, the phase plans and `docs/Project.pdf` Figure 1.

| Phase | Implemented and observed | Acceptance still missing |
|---|---|---|
| P0 | Tawassul's Windows PC runs Docker and `hello-world`; [checker output](../phase0-5/workstation-tawassul.md) is recorded. | Checker exit 0 on both PCs. This PC has about 5.4 GB free on C: against the 40 GB requirement, no Ubuntu WSL2, and several required tools are not on PATH. Ayesha's PC was not accessible. |
| P1 | Contracts, schemas, CI and reviewed PR #8 merged into `dev`; the direct `dev` workflow passed on 2026-11-29. | Both members' local contract and hook results, and final team sign-off. |
| P2 | Registry and one-node k3d control plane Ready; [live policy and M11 proof](../phase0-5/k3d-2026-11-29.md). An authenticated gateway smoke helper now uses the current API. | Planned three-node topology, all application services, Jenkins green/failing runs, ingress smoke, resource measurements and rollback proof. |
| P3 | Deterministic engine tests pass with 100% measured branch coverage. A Kubernetes Verdict pod returned 200 for ready/verdict/what-if and GO 70.5 on the worked example. | Team-labelled verdict set and held-out threshold tuning with before/after confusion matrices. |
| P4 | Snapshot has 2,297 public cards from HN (847), RubyGems (850) and crates.io (600). Earlier local [card counts](../phase4/card-counts.png) exist. A live, repeatable M5-only egress probe now passes on k3d. | Scout CronJob and repeat ingestion on the target cluster, zero-duplicate database and vector-index counts. |
| P5 | Authenticated UI/gateway code and tests pass in CI; gateway smoke covers registration, profile, market search, validation and owned run retrieval. | Complete deployed browser journey and completed verdict in the target cluster. Current one-node cluster only runs M11. |
| P6 | KB/analyst code and tests exist. Committed snapshot gave keyword hits for all 20 written queries (five results each). The review importer now reads the actual CSV or Excel form and rejects missing/unknown cards. | All 160 candidate rows need human relevance decisions from both members, then measured vector/keyword/hybrid/reranked baseline and active quality gate. Current sheet has 0 human decisions. |
| P7 | State machine, replay-model integration, guardrails and [browser screenshots](../phase7/) are present; code tests pass. | Hosted-model and full Kubernetes integration demonstration with persisted run, budget approval, evidence-backed verdict and trace. |
| P8 | Dataset validator, QLoRA/GGUF scripts, M10 service, sidecar manifests and comparison tool exist. The comparison runner's gold-label indexing bug is fixed and its full path has a 60-row mocked test. | 300 eligible examples, 60 genuine hand-checked labels across both members, GPU training, exported GGUF release/checksum, model PVC import, 50-call resource sample and real three-model comparison. `eval/labelled/ids.txt` contains comments only; no annotations or model artifact are present. |

## Verified commands this run

- `python -m pytest --import-mode=importlib ... --cov=services.verdict.src.engine --cov-branch --cov-fail-under=98 -q`: 153 passed, 4 skipped, M11 coverage 100%.
- `python scripts/verify_network_policy.py`: `PASS: ordinary pod blocked after 2 probes; M5-labelled pod allowed`.
- Snapshot keyword search: 2,297 cards; 20 queries; 20 had five results. This measures availability, **not relevance quality**.
- `python -m eval.retrieval.import_review eval/retrieval/review_sheet.csv` currently refuses the blank sheet with `Unreviewed candidates`, as required.

No AI-generated judgment is credited to Tawassul or Ayesha. Missing human review, training runs and hardware capacity are explicit acceptance blockers, even when code CI is green.
