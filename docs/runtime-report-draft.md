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
