# Latest `dev` validation — 5 December 2026 (Asia/Karachi)

Checked source revision: `c791807`. The source checks ran in an isolated
checkout. The local k3d deployment was restored from its existing image tags;
those images are not a new Jenkins rollout of `c791807`.

## Source and CI

| Check | Observed result |
|---|---|
| GitHub Actions on `c791807` | 20/20 checks passed. |
| Ruff | Passed across `libs services jobs scripts`. |
| Mypy | Passed for 12 shared source files and two Verdict Engine files. |
| Prompt/rubric registry | Nine versioned artifacts validated. |
| Backend CI-equivalent suite | 296 passed, five skipped; Verdict Engine branch coverage 100%. Four local Kustomize tests failed in the restricted shell because it could not access `k8s/overlays/local`; all four passed with filesystem access. |
| UI | 14 tests, lint, TypeScript check and production build passed when their installed Node entry points were invoked directly. The Windows npm script shims failed to parse this checkout path containing `&`; this is a local invocation problem, not a UI test failure. |
| Kubernetes manifests | Local overlay rendered and 55 resources passed a client-side dry run. |

## Live local cluster

- Docker Desktop, the k3d cluster and its local registry were restarted for
  this audit. All 14 application Deployments and three data StatefulSets
  became Ready. The isolated Compose profile container had no Compose
  PostgreSQL DNS record and restarted; it was stopped while Kubernetes was
  tested.
- Gateway ingress `/api/ready` and the UI returned HTTP 200. The authenticated
  gateway smoke passed registration, profile, market search, Validate start,
  and owned-run retrieval.
- The NetworkPolicy probe passed: ordinary pod egress was denied on two
  consecutive checks, while an M5-labelled pod reached external HTTP.
- KB `/stats` returned 2,541 cards: 848 HN, 850 RubyGems, 601 crates.io, and
  242 GitHub. Analyst `/gaps?niche=niche_1` returned two gaps, each carrying
  two evidence IDs. A ranked, validated Discover result was not produced.
- A bounded full Validate attempt for an offline-queue library created run
  `7138894b-0694-4e6a-bce3-edf3f79793c1`. It reached SCORING but did not
  reach CARD within the seven-minute client deadline. At the subsequent state
  check it remained in SCORING. During scoring the Ollama sidecar used about
  2.3–2.5 CPU cores and KB about 1.7 GiB; some API polls timed out. This is
  **not** evidence of six supported scores or a full Validate pass.
- AgenticOps `/ready` returned HTTP 200. A dashboard-data request timed out
  during the scorer load, so dashboard responsiveness under that load remains
  unverified. Gateway HPA rose to four replicas; this does not establish a
  successful heavy-load Validate result.

## Acceptance inputs and submission

- Retrieval has 20 queries and 160 rows. The current sheet has 139 `Yes`, six
  `No`, and 15 `Unclear` link answers, 26 `Yes` relevance answers, member
  names and query rewrites, but no recorded query authors. Those names and
  rewrites have not been independently confirmed in this audit. Seven queries
  have no positive candidate. The importer and baseline runner correctly
  refuse to produce a verified baseline. A separate fix adds an empty
  `query_author` column and updates the instructions; it does not fill it.
- Phase 12 still has zero reserved idea IDs and no adjudicated label export.
  The template requires at least 30 distinct ideas covering four verdict
  classes; the 12 preserved runs describe only three recurring ideas.
- The reviewed training/test split, 60 hand-checked examples, trained GGUF,
  checksum, and base/tuned/hosted comparison are absent. Dataset, leakage,
  tuning, and comparison commands stopped at those missing inputs.
- Jenkins nightly `eval-labels` and `eval-baseline` ConfigMaps are absent.
  The Jenkins container was stopped during this audit. A fresh 16-image
  Jenkins delivery build was not run: C: had about 2.85 GB free while Docker
  held roughly 19.7 GB of images and 7.4 GB of build cache. Historical rollout
  and rollback evidence remains separate from this revision's verification.
- The report PDFs exist (four report pages; 40 pages with the evidence
  appendix). Member report review, contribution signatures, a second-PC
  fresh-clone check, and final submission remain pending.

The source implementation and light live paths are substantially verified.
The missing reviewed datasets, trained model, and successful full Discover and
Validate journeys prevent a claim that all acceptance phases are complete.
