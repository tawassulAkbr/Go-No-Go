# Idea Generator with Go / No-Go: runtime report draft

**Date:** 2 December 2026  
**Status:** Draft for the two project members to review, rewrite in their own words, add screenshots, and sign. Measurements below come from recorded local commands; no human review or authorship is claimed for this draft.

## System and architecture

The system collects public idea cards into PostgreSQL and Qdrant, then serves two workflows through a UI and gateway. Discover uses niche and gap analysis to propose ideas. Validate retrieves evidence, asks clarifying questions, runs four scoring groups across six dimensions, checks claims with a Critic, and lets a deterministic verdict engine apply the published rules. Redis stores run state and cache entries. AgenticOps records traces and budgets. Each module has its own container, and the local Kubernetes overlay runs the application alongside PostgreSQL, Redis, Qdrant, and the scorer's Ollama sidecar.

## Local runtime measurements

On 2 December, the k3d `idea-validator` control-plane node was Ready. The full local overlay had 14/14 application Deployments and 3/3 StatefulSets Ready after the Qdrant snapshot directory was moved to its writable volume and all 16 release images were pushed to the local registry. The snapshot import Job completed once, reporting 2,297 cards: 847 Hacker News, 850 RubyGems, and 600 crates.io. The ingress served the UI with HTTP 200 and `/api/health` returned gateway status `ok`. The authenticated gateway smoke passed registration, profile, market, validation, and owned-run checks. Record screenshots and command outputs in the evidence ledger before submission.

The Python source suite previously recorded 271 passed and four skipped, with 100% branch coverage for the verdict engine. The UI recorded 14 passing tests, a clean lint run, and a production build. GitHub Actions passed its 20 jobs for the draft PR. These are code and infrastructure checks; they do not demonstrate every user story.

## Evidence quality and remaining acceptance

A complete Validate run reached a saved card after clarification, but its Critic rejected unsupported scoring claims, leaving all six final scores abstained and an `INSUFFICIENT_EVIDENCE` verdict. This is the safe behavior for the evidence returned by that query. Discover has not yet produced a ranked validated idea list because the collected snapshot has no repeated cited complaint gaps that meet its current rule. These results must remain open until real relevant source material and reviewed labels support the claims.

The available model is the Qwen 2.5 1.5B base model. The required fine-tuned release, at least 300 training examples, at least 60 hand-checked examples, and the base/fine-tuned/hosted comparison still require team work and GPU evaluation. The retrieval baseline also needs two-member review of at least 20 queries. The final report must add the measured confusion matrix, retrieval scores, resource/load results, a rollout and rollback demonstration, NetworkPolicy evidence, Jenkins green and failing runs, and a signed contribution table. Do not fill those sections with estimates or invented results.

## Delivery record

Draft PR [#27](https://github.com/tawassulAkbr/Go-No-Go/pull/27) targets `dev`. The Jenkins image built successfully and its local container served the login page with HTTP 200 after the Pipeline, Git, Credentials Binding, and Timestamper plugins were installed. First-time Jenkins setup, the Pipeline job, its kubeconfig credential, and a delivery run have not been completed. Add the build number, checked-out SHA, stage results, and actual outcome after a run completes.

## Follow-up verification on 2 December

The remote `dev` branch contains the merge commit for PR #27. Live checks found all 14 application Deployments and three data StatefulSets Ready; ingress `/` and `/api/health`, KB `/ready`, analyst `/ready`, scorer `/ready`, and Jenkins `/login` returned HTTP 200. Jenkins had zero configured jobs, so a delivery run was not observed. The analyst `/gaps` endpoint returned an empty list. The one-time snapshot Job was Complete, and a new HN scout Job completed with 599 fetched items. A following ingestion Job completed with zero new cards and 100 duplicates from its pending batch; KB still reported 2,297 cards. The live NetworkPolicy verifier passed: ordinary pod egress was blocked after two probes while the M5-labelled pod was allowed. A Kubernetes evaluation Job completed successfully using its built-in **one-case fixture**; this is a harness check and is not the reviewed Phase 12 benchmark. The gateway HPA showed four replicas with CPU above its 60% target during the check; a controlled load test and measured resource table are still needed.

The optional full Validate acceptance smoke reached `CARD` but failed its six-cited-scores check. The persisted run recorded `INSUFFICIENT_EVIDENCE`: six score rows, six abstentions, and zero cited final scores. The current architecture therefore runs end to end and fails closed for this query, but the brief's evidence-backed scoring demonstration remains unproven.

## Additional live checks on 2 December

I traced the failed Validate run through the saved step outputs and service logs. The four scorer groups could produce cited preliminary scores for an offline research notes idea, but the Critic could not check them because its model client timed out after 35 seconds. The tools service also rejected the Kubernetes `scorer` hostname, and its generic 15-second HTTP timeout was shorter than local model generation. I fixed these timeout and configuration mismatches, built new images, and rolled out the tools, Critic, and orchestrator deployments. The tools model readiness endpoint then returned `provider: ollama`. The focused regression suite recorded 29 passes and three environment-dependent skips. The subsequent full run reached `CARD`: four claims were checked, one was supported, and only one of six final scores retained a citation. Its verdict remained `INSUFFICIENT_EVIDENCE`. This is a measured improvement over the earlier zero-supported-score run, but the six-score acceptance target is still unmet.

The live database held 2,344 cards after another ingestion: 850 RubyGems, 848 Hacker News, 601 crates.io, and 45 GitHub. A targeted GitHub issue scout collected 50 public records, but ingestion added only two new GitHub cards after deduplication. The analyst `/gaps` endpoint still returned zero cited gaps. This is a data and acceptance limitation, not a reason to create unsupported Discover ideas. The local scoring run used roughly 1.9 GiB in KB and 1.4 GiB in scorer at peak. On this 7.7 GiB workstation, model requests took 80–118 seconds and need an explicit controlled-load result before performance is signed off.

PR #31 was opened against `dev` using Ayesha's signed-in GitHub credential. All 20 GitHub checks on code revision `838d1dc` completed successfully; later report-only commits need their own CI result checked. The PDF evidence draft was regenerated as 25 pages: four core pages and 21 actual screenshots. It still needs both students' review, any missing required screenshots, and signatures before submission.

## Final audit addendum on 2 December 2026

This addendum supersedes the earlier counts and pending-load statements above. I checked the live k3d deployment again: 14 application Deployments and three data StatefulSets were Ready. The UI, gateway, Jenkins, registry, Redis, PostgreSQL, Qdrant, scorer and model tools responded to their live probes. An authenticated gateway smoke passed registration, profile, market and Validate start/ownership. The explicit Python suite recorded **282 passed and five skipped**, with the reviewed retrieval gate excluded because the required labels and baseline are absent. UI tests recorded **14 passed**; lint, type-check and production build passed.

Jenkins Build #10 delivered merged `dev` revision `678e710` through Build, Push, Deploy and Smoke. The failed Build #5 demonstrated rollback of all 14 application Deployments. The final Ayesha PR has not been delivered by Jenkins because this job tracks `dev`. PR #30's failing secrets check was corrected by redacting an expired disposable JWT in its load artifact; its new head passed all 20 checks. A GitHub green check is a code gate and does not supply human review labels or a fine-tuned model.

The final live card count was **2,393** across four sources: 850 RubyGems, 848 Hacker News, 601 crates.io and 94 GitHub cards. A public issue scout and ingestion job added 49 new cards in the latest batch. The analyst still returned zero cited gaps. The last full Validate run reached a saved card after clarification, but only one of six final scores retained a supported citation and the verdict was `INSUFFICIENT_EVIDENCE`.

The load test evidence in PR #30 contains **60 readings across ten minutes**, **361 successful and zero failed k6 checks**, and **92.09 ms p95** for paced gateway/profile/market traffic. The gateway HPA scaled from one to four replicas. That measurement does not describe latency or memory for a full local-model Validate run. Under concurrent scoring, the 7.7 GiB workstation had intermittent Kubernetes API timeouts and about 0.24 GiB free on C:, so another complete image build was not run in this audit.

Submission acceptance remains open for a cited Discover ranking, a six-supported-score Validate card, two-person reviewed retrieval labels and baseline, independently checked scoring and verdict labels, a real fine-tuned model and base/fine-tuned/hosted comparison, nightly evaluation on those labels, and the students' own review and signatures. PRs #30 and #31 have since merged into `dev`; this audit update is proposed on a fresh branch. The PDF now includes 25 captured screenshots; these missing outcomes cannot be represented by synthetic screenshots.
