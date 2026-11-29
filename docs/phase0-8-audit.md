# Phase 0–8 audit — 2026-11-29

This review compares `dev` with [the course brief](Project.pdf), especially **Figure 1** and the module requirements, [the project guide](Project_Guide.pdf), [our rules](rule.md), [the completion checklist](project_completion.md), and the P00–P08 phase plans. It distinguishes code in the repository from a completed demonstration. The audit branch also includes the two Phase 6 Excel-review commits that were on `feat/phase6-knowledge-retrieval` but not yet on `dev`.

## Status by phase

| Phase | Evidence present | Acceptance still needed |
|---|---|---|
| P0 — workstations | Windows setup instructions, checker and environment example exist. Team previously confirmed initial setup. | Capture checker output and a fresh start on **both** members' machines. |
| P1 — repository/contracts | Installable Pydantic contracts, exported schemas, PR workflow, hooks and decision records exist. | Verify branch protection, a peer approval, one issue per task, and contracts import on both machines. A workflow file does not prove GitHub settings. |
| P2 — platform thin slice | Dockerfiles, Compose, Kubernetes bases/overlays, `Jenkinsfile`, smoke script and Actions jobs exist. | [Manual sign-off](Phases/P02_manual_signoff.md), all target-cluster pods Ready, green/failing Jenkins evidence, rollout/rollback and NetworkPolicy enforcement evidence are absent. |
| P3 — M11 verdict | Deterministic API, versioned `config/verdict.yaml` and tests cover gates, thresholds, sensitivity, what-if and the brief's worked example. Local CI-equivalent run gives 100% engine coverage. | Tune thresholds on the team's labelled verdict set and obtain team decision/sign-off evidence. |
| P4 — data foundation | `data/snapshot/cards.jsonl.gz` contains **2,297** cards: 847 Hacker News, 850 RubyGems, 600 crates.io. M2/M4/M5/M6i code, migrations, ingestion and scout manifests exist. | Demonstrate live CronJob/refresh, repeatable ingest and M5-only internet egress on the target cluster. Snapshot satisfies the card/source count, not a demand study. |
| P5 — gateway/UI | Authenticated UI/gateway, profile, history, compare, validation, live progress and UI checks have been merged into `dev` through PR #5. | Demonstrate the complete U1–U10 experience on the integrated stack. Discover debate and Challenge depend on later phases, including P9. |
| P6 — M6/M7 | Hybrid vector/BM25/RRF search, local rerank, filters, citations, freshness/coverage endpoints, niche/trend/gap analysis and tests exist. | **Not complete:** the 20 queries are AI-drafted, no human relevance labels or `baseline.json` exist, and the PR gate currently warns/skips. All snapshot cards have empty `niche_tags`; niche filtering needs populated tags. Snapshot has no independent mentions, so trend mentions are zero, and no gap meets the evidence rule. |
| P7 — M3/M9/M12 | Validate state machine, parallel scorers, retries, budgets, approvals, traces, citation checks, injection checks and replay tests exist. Phase 7 replay browser evidence is documented in its plan. Phase 8 fixes the missing rubric-version integration and routes M9 through M10. | Live hosted-model run and target `k3d-idea-validator` end-to-end run are unverified. Phase 7 PR #6 remains open; its latest fix is not on `dev`. Replay proof is valuable but cannot establish hosted-model behavior. |
| P8 — M10/M10t | Dataset preparation/validation, draft labels, QLoRA script/notebook, GGUF export, scorer API with hosted fallback, sidecar/PVC manifests and comparison runner exist. | **Not complete:** reserved evaluation IDs, 300 validated rows, 60 human-checked rows, GPU training, GGUF release/checksum/training curve and base/tuned/hosted comparison are missing. `jobs/finetune/MODEL.md` explicitly marks these pending. |

**Overall:** Implementation exists across all nine phases, but no claim that all nine meet every formal “done when” criterion is supported. P3 is the strongest locally verified phase; P4 and P5 have substantial implementation; P6–P8 still have explicit blocking acceptance work. This is a progress assessment, not a percentage based on arbitrary weights.

## Figure 1 and acceptance coverage

Figure 1 routes the user through M1 and M3, with M3 using M2/M12 and dispatching M8/M7/M9, while M4 reaches M6 through M6i and only M5 accesses the internet. The repository has service folders and manifests for these modules. The most consequential current gaps against that flow are:

1. **Discover path:** M8 is planned for P9 and remains a stub, so the brief's ranked, debated ideas with a verdict for each (U2) are not accepted yet. M7 can return trends, but this snapshot cannot establish mention growth or evidence-backed gaps.
2. **Evidence path:** M6 code exists, but measured retrieval quality cannot be reported until the two members write/review queries and labels and commit a baseline. The current card set has no niche tags.
3. **Scoring path:** M9 and M10 integration exists in code. The trained 1B–3B GGUF and measured comparison required by P8 are absent. M11 remains deterministic, as required.
4. **Platform and operations:** Figure 1 includes telemetry (M13) and GitHub Actions → Jenkins → registry. Code and manifests exist, but a running target cluster, enforced M5 egress, Jenkins delivery/nightly evaluation and M13 dashboard evidence remain unverified. M13's full feature phase is P11.

The project checklist's U1–U10 and module M1–M14 boxes should only be ticked after integrated demonstrations. This audit does not treat passing unit tests or a merged PR as proof of every user flow.

## Excel review and retrieval baseline

The committed [`review_sheet_ai_prereview.xlsx`](../eval/retrieval/review_sheet_ai_prereview.xlsx) is a **copy** of the human review workbook. The original [`review_sheet.xlsx`](../eval/retrieval/review_sheet.xlsx) remains blank in its human-answer columns. The copy adds AI suggestions and short reasons based on query/result titles and available metadata; linked pages were not independently verified.

| AI pre-review result | Rows |
|---|---:|
| Likely Yes | 16 |
| Check link | 12 |
| Likely No | 132 |
| Total | 160 (20 queries × 8 results) |

Nine queries have **no clear relevant result among their first eight candidates**. That is a concrete retrieval warning, not a measured recall score. Both members still need to write or rewrite roughly ten queries each, open candidate links, enter **Yes/No** in yellow column C and their name in D, and search for additional relevant card IDs if the first eight miss them. Then run the importer and baseline generator described in [Phase 6 operations](phase6-operations.md). AI suggestions never count as human labels.

## Verification performed for this audit

- Parsed the committed snapshot: 2,297 rows from the three sources above; zero nonempty `niche_tags`.
- Ran the CI-equivalent Python command from `.github/workflows/pr-checks.yml`: **141 passed, 4 skipped**, verdict engine **100%** branch/statement coverage. The four skipped tests require configured database integration.
- Ran `ruff check libs services jobs eval/retrieval/ai_prereview.py`: passed.
- Read `jobs/finetune/MODEL.md`, `eval/labelled/ids.txt`, Phase 6 review files and the conditional retrieval gate in the PR workflow; no trained release, reserved IDs, human labels or retrieval baseline is present.
- Reviewed `dev` and Phase 7/8 PR state as of 2026-11-29. The 13 import-mismatch errors from an unrestricted root `pytest -q` invocation are avoided by the repository's documented CI command with `--import-mode=importlib`; the CI-equivalent run above passed.

This audit did **not** run a hosted LLM, full UI suite, Kubernetes deployment, Jenkins pipeline or GPU training. Those require separate acceptance evidence; no result is inferred from source code alone.
