# Final local audit — 3 December 2026

This record separates a running implementation from the brief's acceptance evidence. It was measured on the local Windows/k3d workstation. The student team must review the report and add its own signed contribution record before submission.

| Area | Observed result | Acceptance limit |
|---|---|---|
| Kubernetes | One k3d server, all 14 application Deployments and all three data StatefulSets Ready after the latest E2E. The local scorer uses `Recreate`; compact scorer and Critic images were manually deployed. PostgreSQL probes stayed Ready with the new five-second timeout. Build #16 subsequently delivered the merged fixes. | Full six-score Validate and Discover acceptance remain open. |
| Live API | Ingress health returned HTTP 200. Authenticated gateway smoke passed ready, registration, profile, market, Validate start, and owned-run retrieval. | The full six-score Validate journey did not pass. |
| Data and Discover | 2,393 cards: RubyGems 850, Hacker News 848, crates.io 601, GitHub 94. Analyst `/gaps` returned zero cited gaps. | No ranked, independently cited and validated idea list. |
| Full Validate | Run `97dc1b0e-c943-4c8b-bc8b-be72bf677baf` was started through ingress with an offline note-taking idea. The smoke client timed out after 20 minutes. The persisted run later reached `CARD`; Critic review left zero of six final scores with supported citations, and the verdict was `INSUFFICIENT_EVIDENCE`. | Six supported cited scores and a qualifying verdict remain unproven. The earlier run retained one of six supported scores; it also returned `INSUFFICIENT_EVIDENCE`. |
| Model fallback | Before the fix, a timed-out local call could be repeated by M5 as the first provider. New tests cover the `hosted_only` flag through client, M5 and scorer, and the two new images were deployed. A live `hosted_only` request returned HTTP 502 in 3.6 seconds, rather than repeating the 120-second Ollama timeout. Optional `api-keys` and `llm-pricing` Secrets were supplied locally from ignored `.env` without committing values. | Hosted inference still cannot complete: direct OpenAI chat returned `429 credit_balance_exhausted`, and xAI returned `403` for a team without credits or licences. A full post-fix six-score result has not been obtained. |
| Jenkins | Build #16 `SUCCESS` on merged `dev` revision `cbcffba`, with gateway and Phase 2 smoke and matching release marker. Build #14 failed before checkout on a temporary GitHub DNS error. Build #5 rollback was previously tested on all 14 Deployments. | Nightly reviewed evaluation has no labels or baseline. |
| Tests | Python CI command: 290 passed, five skipped, 100% verdict engine branch coverage. UI: 14 tests passed; TypeScript, source lint and production bundle passed. Ruff passed for changed Python areas. | The first local pytest run used a Windows temp directory with denied access; the final run used a workspace `--basetemp` and passed. These tests do not replace live acceptance results. |
| Report | Student-style draft and PDF with 31 actual, captioned screenshots regenerated from source, including fresh Jenkins Build #15 images. The four-page core report is within the brief's ten-page limit. | Both students must review wording and evidence, sign the contribution table, capture missing successful journeys, and submit through the required channel. |

Additional measured platform evidence and prior screenshots are in `docs/evidence/final-audit-20261202.md`, `data/phase10/`, and `docs/screenshots/captions.md`. This audit does not claim 100% acceptance or invent human-reviewed labels, a fine-tuned model result, or missing screenshots.

## Continuation after PR #33 merged

PR #33 merged into `dev` at `8f990bc`. Jenkins Build #15 succeeded on that revision: build, push, deploy, gateway/Phase 2 smoke, and release marker `8f990bc`. Build #14 was a timer-triggered attempt that failed before checkout because Jenkins could not resolve `github.com`; therefore it did not run the nightly evaluation stage. Its failure is distinct from Build #5's verified deployment rollback.

Three controlled full-Validate retries used the same offline note-taking idea. Each reached a saved `CARD` with `INSUFFICIENT_EVIDENCE`:

| Run ID | Deployed changes tested | Preliminary scoring / Critic | Final supported scores |
|---|---|---|---|
| `ba38f2ee-aa21-464b-b656-b511a1a520aa` | Compact local scorer; PostgreSQL still had one-second probes | Four preliminary scores; feasibility unavailable; Critic service did not save judgments. PostgreSQL restarted once after liveness timeouts under load. | 0 of 6 |
| `960a02c5-d582-4b97-8f70-28347fb91748` | New Critic excerpt and five-second PostgreSQL probes; Jenkins Build #15 had replaced the scorer with merged `dev` image | Four preliminary scores; four Critic judgments, all `not_supported`. PostgreSQL stayed Ready without a restart. | 0 of 6 |
| `2d899677-13df-4791-bf63-ba89c762e32e` | Compact scorer and new Critic together, with stable PostgreSQL probes | Six preliminary scores and six saved Critic judgments; all six were `not_supported`. Model trace inspection found non-exact quotes, so the citation guard correctly rejected them. | 0 of 6 |

The local overlay now sets PostgreSQL readiness/liveness timeouts to five seconds and liveness failure threshold to six. The live pod showed `Ready=true`, probe values `5/5/6`, and no restart in the later run. New scorer and Critic tests passed. This improves runtime reliability without claiming evidence quality has passed.

Discover still returned zero cited gaps. Among 41 public GitHub cards containing explicit request language, a review of the closest wording pairs found unrelated features rather than two independent reports of the same unmet need. A targeted GitHub issue search also returned internal tasks and automated seed audits. No such records were promoted to a validated gap.

Full-Validate resource sampling was attempted twice. The first all-pod sampler stopped after nine samples when Metrics Server data became unavailable. A second critical-container sampler recorded six valid active observations and stopped when Critic metrics were unavailable. In those six observations, Ollama used a median 2,810m CPU and 1,485 MiB RAM (peaks 2,878m and 1,493 MiB); KB memory peaked at 1,987 MiB. Raw and summarized samples are in `data/phase10/full-validate-critical-top-20261203.txt` and `data/phase10/full-validate-critical-summary-20261203.json`. This is a partial measurement, not the required 50-call resource study.

## Merged PR #34 and delivery continuation

PR #34 merged into `dev` at `cbcffba89134697e2eac14ce6f9c311518d7f61d`. Jenkins Build #16 finished `SUCCESS` on `cbcffba`: the console recorded all application rollouts, gateway and Phase 2 smoke passes, and the `delivery-state` marker set to `cbcffba`. A separate authenticated gateway smoke from this workstation also passed readiness, registration, profile, market search, Validate start, and owned-run retrieval. At this check all 14 application Deployments and PostgreSQL, Qdrant, and Redis StatefulSets were Ready. Fresh screenshots of the deployed UI and Build #16 are included in the report appendix.

This closes the previous delivery-after-merge limit. The new Jenkins result is a delivery smoke, not a completed six-score Validate, validated Discover list, or reviewed nightly evaluation. The cluster still has no `eval-labels` or `eval-baseline` ConfigMaps; the fine-tuned model release record still has no asset URL or SHA-256. These are acceptance requirements, so this audit does not assert 100% completion.

## Final merged-release stress attempt

After Build #16, a full ingress Validate smoke was started with an offline note-taking idea. It entered `SCORING`; the risk scorer recorded an Ollama `ReadTimeout`, then M5 hosted fallback failed because the available hosted account had no credit. During the run, the single k3d node reached about 339% CPU and 4.82 GiB of its 5.789 GiB container memory allowance. The ingress later returned HTTP 404 on the run lookup. At the next check, gateway had 0/4 Ready replicas and profile, KB, scouts, and tools were also unready; Kubernetes events showed probe timeouts and Metrics Server failure. The six-score acceptance check did not pass.

The scorer was temporarily scaled to zero and the gateway to one replica to reduce pressure. The k3d container restart failed with a Docker runtime exit-event error; Docker Desktop was then restarted, but its WSL backend did not recover promptly. This is a local runtime incident, not a successful E2E result. The stored data and screenshot PDF remain on disk. Before any live demonstration, restore Docker Desktop, scale scorer back to one replica, wait for all 14 Deployments and three StatefulSets, and repeat gateway smoke. Do not claim the current cluster is Ready until those checks pass.

Recovery check: C: had only 265 MB free when Docker Desktop failed to start. Disposable browser/report profiles and pip/npm download caches were removed; C: then had about 3.5 GB free while installed project dependencies and persistent Docker volumes were left intact. Docker Desktop still reported `starting`, and `wsl.exe -l -v --all` timed out after 20 seconds. The session could not stop `WSLService` (Windows service control denied). The cluster therefore remains unverified after the restart attempt. The last requested replica counts were scorer `0` and gateway `1`; restore scorer to `1` when WSL/Docker works and allow the gateway HPA to resume normal scaling.

## Recovery verified later the same day

Docker Desktop subsequently started successfully. The existing k3d server and tools containers were started without recreating the cluster or its persistent volumes. Kubernetes reconciled the scorer back to one replica and the gateway HPA to four. After startup settled, all 14 application Deployments and PostgreSQL, Qdrant, and Redis StatefulSets were Ready. A fresh authenticated gateway smoke passed readiness, registration, profile, market search, Validate start, and owned-run retrieval. This restores the local basic delivery path; it does not convert the failed heavy full Validate attempt into a six-score pass or prove the single-node cluster can sustain that workload.

Jenkins Build #17 subsequently succeeded on merged `dev` revision `6766ae7` (PR #35): it built, pushed, deployed, passed gateway and Phase 2 smoke, and set the live `delivery-state` tag to `6766ae7`. The job page and Build #17 status/console were captured from the running Jenkins UI for the report appendix. This delivery run does not include a full Validate or reviewed nightly evaluation.
