# Main branch verification — 5 December 2026

PR #43 merged `dev` into `main` at `b9d1d1c`. The merged `main` tree hash
`74fe150ae3c368480b09a3b54d85d522fc7af0f4` exactly matched the checked
`dev` tree. A fresh checkout of `main` was used for the source checks below.

| Check on merged `main` | Observed result |
|---|---|
| Ruff and prompt/rubric registry | Passed; nine versioned artifacts validated. |
| Mypy | Passed for 12 shared files and two Verdict Engine files. |
| Backend suite | 296 passed, five skipped; Verdict Engine branch coverage 100%. Four local Kustomize tests failed when the restricted shell denied access to the overlay; all four passed with filesystem access. |
| UI | 14 tests, lint, typecheck and production build passed via direct Node entry points. The Windows npm shims cannot parse this checkout path containing `&`. |
| Kubernetes overlay | Rendered 55 resources. The identical `dev` tree had previously passed a client-side dry run against the local cluster. |
| Retrieval gate | 20 queries, 160 rows; 15 link decisions remain unclear and 160 query-author cells are blank. No reviewed baseline exists. |
| Phase 12 and model gate | Zero reserved idea IDs; no adjudicated labels, reviewed training/test split or GGUF release. The Phase 12 template refused the missing 30-case input. |
| Report | Four core PDF pages and a 40-page evidence PDF exist; member sign-off remains pending. |

The PR checks passed on the `dev` head before the first merge. The workflow
previously listened to pushes on `dev` only, so the `b9d1d1c` merge commit
had zero GitHub check runs. This branch adds `main` to the push trigger so
subsequent merged main commits receive their own CI run.

Source tests and the light local cluster checks do not establish the missing
ranked Discover result, six Critic-supported Validate scores, trained model
comparison, human-labelled retrieval baseline or Phase 12 agreement study.
