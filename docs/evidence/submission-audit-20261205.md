# Submission audit — 5 December 2026

This is a verification record for source revision `84dbee9` and subsequent
local submission and scorer-retry commits in the working branch. It is not a final team
sign-off. The running Kubernetes images were built from earlier revisions; the
gateway image was `k3d-idea-registry:5001/gateway:continue-20261204` when
checked. The `delivery-state` marker still recorded `6766ae7`.
Remote `main` had merged `dev` through PR #47 at `2323c41` when refreshed;
the local documentation corrections in this branch were not part of that merge.

## Checks run

| Check | Result |
|---|---|
| CI-equivalent Python suite, excluding the reviewed retrieval gate | 301 passed, five skipped after the scorer retry fix; Verdict Engine branch coverage 100% |
| Ruff across `libs services jobs scripts` | Passed |
| Mypy on shared sources and Verdict Engine | Passed (12 and two source files) |
| Prompt and rubric registry | Nine versioned artifacts validated |
| UI component tests | 14 passed |
| UI ESLint, TypeScript and production build | Passed |
| `kubectl kustomize k8s/overlays/local` | Rendered successfully |
| Core report PDF | Four pages; under the ten-page limit |
| Report with evidence appendix | 40 pages, including historical screenshots and an earlier dated update |
| Local Kubernetes workloads | 14 application Deployments and three data StatefulSets Ready after starting the existing k3d server |
| Internal gateway, KB, Analyst, Scorer and AgenticOps readiness | HTTP 200 |
| Live Analyst `/gaps?niche=niche_1` | HTTP 200; two gaps with two citations each |
| Authenticated internal gateway smoke | Registration 201; profile and market search 200; Validate start 200 |

The Windows host API port `58064` falls inside a system-excluded port range,
so the existing k3d load balancer could not bind it. Kubernetes checks ran
through `kubectl` inside the server container. The internal smoke used a
disposable account and did not test the browser ingress.
The two Analyst gaps are backed by the same two issue cards, as documented in
`discover-20261204.md`; they do not establish two independent market sources.
After the checks, the three k3d containers started for this audit were stopped;
the workload readiness above is a point-in-time observation.

## Input and result gates

| Gate | Observed result |
|---|---|
| Retrieval import and baseline | The sheet has 20 queries and 160 candidate rows. Link and relevance answers are filled, but all 160 `query_author` fields are blank. Import stopped at missing or inconsistent query authorship; the baseline runner refused unverified labels. Seven queries still have no positive candidate. |
| Phase 12 labels and tuning | `ids.txt` contains zero reserved ideas. The two `review-input/phase12_pending_*.csv` sheets each have 12 rows and zero verdict entries. The template refused fewer than 30 IDs; tuning refused the absent adjudicated export. |
| Fine-tuning | Dataset preparation refused the empty reserved-ID list; leakage check refused the same input. No checked test split, trained GGUF, checksum or measured three-model comparison was found. |
| Jenkins nightly evaluation | The required reviewed label and retrieval baseline ConfigMaps are absent. Historical Jenkins delivery evidence does not count as a nightly evaluation result. |
| Submission approval | The contribution table has blank PR, hours and signature cells. Final report review, second-PC fresh-clone test and submission remain unrecorded. |

For member review, `eval/retrieval/query_review_draft.csv` now summarizes the
20 current queries, 26 proposed positive candidates and seven queries without
a proposed positive. It leaves `query_author` and `member_confirmed` blank.
The private `review-input/phase12_ai_review_draft.csv` contains suggestions for
the 12 preserved runs, but those cover only three recurring idea descriptions
and remain outside the adjudicated export. Neither draft is a baseline or a
human label.
`review-input/phase12_case_inventory.csv` groups those 12 saved runs as
seven, four and one repeats of the three descriptions, so the members can
select genuinely new cases before reserving at least 30 distinct IDs.

The actual full Validate attempt started as run
`068dc8f6-7cde-4de5-8481-a3436e89d1d0`. It reached `WAIT_USER`, accepted
the submitted clarification, retrieved 11 records and reached `CARD`. Its
final verdict was `INSUFFICIENT_EVIDENCE`; six score slots were present, but
zero were supported. This is a completed and correctly abstaining workflow,
not the brief's six-supported-score acceptance result. A ranked Discover
result remains unverified.
During scoring, one `kubectl top pod` sample showed the scorer pod at 3,063m
CPU and 1,423 MiB, and KB at 801 MiB. This is a single diagnostic sample,
not the required 50-call resource study. Scorer logs recorded local
`ValueError` results and unsuccessful hosted fallbacks for several groups.
The source scorer now gives one corrective prompt after an invalid local
response, while preserving the exact-quote and citation checks. Its focused
tests passed (12/12). The corrected image was subsequently built, pushed and
deployed; the second live run also reached CARD with zero supported scores.
See `scorer-retry-live-20261205.md` for the image tag, run ID and measured result.

## Submission decision

The available evidence supports a tested source implementation and a report
draft. It does not support a final-submission or 100-percent acceptance claim.
The named members must provide their actual review decisions, query authorship,
adjudicated labels, checked model data, model artifact and contribution approval
before those gates can be marked complete. Missing results are not filled with
fixture or AI-generated values.
