# Phase 10 evidence ledger

This file tracks implementation separately from lab observations. The local k3d cluster and Jenkins container were running on 2 December 2026. Keep deployment checks distinct from a successful Jenkins delivery run.

## Runtime evidence

| Requirement | Result | Evidence to record |
|---|---|---|
| Jenkins container, `kubeconfig` and SCM job | Passed | The `go-no-go-dev` job tracks `dev`; Build #8 checked out merged SHA `0bcf437`. |
| Commit-SHA build, push, deploy and smoke | Passed on merged `dev` | Build #8 built/pushed 16 images, deployed, passed gateway Smoke and marked `delivery-state=0bcf437`. |
| Fail-closed smoke and rollback path | Passed | Build #5 failed in Smoke and rolled back all 14 application Deployments; Build #6 passed. Screenshots 23 and 24 show failure and rollback. |
| Nightly evaluation | Pending | Timer build number, reviewed labels, evaluator summary and baseline result |
| M5-only egress policy | Passed on 2 December | [Captured verifier output](../../screenshots/08-networkpolicy.png) and the `k3d-idea-validator` context. |
| Gateway HPA under load | Observed | Idle: one replica. The 6-VU k6 run reached four replicas; 361 requests, zero failed checks, p95 92 ms. See `data/phase10/k6-paced-20261202.json`. |
| Rolling update and rollback demo | Passed on 2 December for UI | `ui:7330419` was pushed, rolled out successfully, undone to `ui:5504e74` (revision 5), then restored to `ui:7330419` (revision 6). Both rollout status checks succeeded. |
| Resource measurements | Completed for gateway load, not Validate | 60 samples over 10 minutes, every 10 seconds. See `data/phase10/top-20261202.txt` and `resource-summary-20261202.json`. |
| End-of-session cleanup | Pending | `docker system df` output and confirmation the k3d cluster was stopped when idle |

### Resume check after author correction

The two report commits originally authored by Codex were rewritten as `020858a` and `54d6595`, both under `tawassulAkbr`. This changed the `dev` tip from `0bcf437` to `678e710` while preserving its Git tree. Jenkins Build #8 and screenshots 25–26 show the original historical SHA. Build #9 on `678e710` failed at Deploy while `platform-secrets` was absent during cluster recovery. Once the secret and workloads were healthy, Build #10 on `678e710` built and pushed the 16 images, deployed, passed gateway and Phase 2 Smoke, and marked `delivery-state=678e710`. Screenshots 27–28 show the green status and readable console ending. The nightly evaluation stage was skipped because this was a manual build.

After Docker Desktop, the registry, k3d and Jenkins were restarted, 14/14 Deployments and 3/3 StatefulSets became Ready. The UI, gateway `/api/ready`, Jenkins login and registry `/v2/` returned HTTP 200. The authenticated gateway smoke passed registration, profile, market search, Validate start and owned-run retrieval. A leftover Compose profile restarted because its Compose database was unavailable; it was stopped, while the Kubernetes profile remained Ready.

The GitHub issues scout collected 50 public records. Ingestion processed those 50 plus 499 pending HN records, added 44 unique cards and reported KB/analyst counts of 2,341. The analyst `/gaps` still returned an empty list, so no cited Discover list is claimed. Another full Validate retry reached the clarification answer, then its HTTP connection closed while the local cluster lost readiness; Kubernetes API requests also timed out. The run did not produce six accepted cited scores. After restart the lightweight authenticated smoke passed; this does not validate the heavy workflow.

### Local resource incident during the acceptance pass

The workstation had 0.23 GB free on C: while Docker's VHDX occupied 45.55 GB. `docker system df` reported 3.159 GB of unused build cache, which was pruned; this freed space inside Docker but did not shrink the host VHDX. During concurrent Compose and k3d operation, gateway readiness fell to 0/4 and the ingress returned HTTP 503. The duplicate Compose containers were stopped, and the local gateway HPA was temporarily capped at one replica. All 14 Deployments subsequently returned Ready. The HPA cap is a local runtime patch; the manifest still has the original maximum. Do not describe the cluster as continuously healthy or the host disk issue as resolved.

After a later Validate attempt, several services again restarted. `kubectl describe pod profile` showed `GET /health` and `/ready` probe timeouts at the previous one-second default, followed by kubelet liveness restarts; the application log showed startup and a cancellation during shutdown rather than an application exception. `kubectl top pods` showed the Ollama sidecar using nearly three CPU cores while the 250m CPU-limited API containers had very little headroom. The local overlay now gives application probes at least three seconds and six liveness failures before restart. This change has a rendered-manifest regression test, but a stable long-duration Validate run still needs live proof.

## Resource measurements for the project report

The completed sample ran from 23:30:39 to 23:40:42 UTC on 1 December 2026. It includes two gateway k6 attempts: the first stopped during setup after a registration 429, while the paced second run completed at 6 VUs for two minutes. The first request phase exceeded the gateway's per-IP rate limit and is **not** a performance pass. The second used one setup account and four seconds between each VU iteration, and passed both k6 thresholds. Idle time fills the rest of the ten-minute sample. These readings therefore characterize gateway/profile/market traffic, **not** the heavier KB reranking or full Validate workflow.

The table reports medians and maxima from `kubectl top pods --containers`. Gateway combines all replica observations; pod count varied from one to four. Raw readings and the machine-readable summary are committed in `data/phase10/`.

| Container | Median CPU | Peak CPU | Median RAM | Peak RAM |
|---|---:|---:|---:|---:|
| gateway | 18.5m | 214m | 56Mi | 68Mi |
| profile | 12m | 144m | 51Mi | 52Mi |
| kb | 4m | 5m | 117Mi | 118Mi |
| scorer | 6m | 14m | 41Mi | 42Mi |
| ollama | 11m | 27m | 26Mi | 36Mi |
| postgres | 22m | 140m | 32Mi | 36Mi |
| redis | 13m | 36m | 4Mi | 7Mi |
| qdrant | 1m | 2m | 70Mi | 71Mi |

Other containers' measured values are in `data/phase10/resource-summary-20261202.json`. The separate full Validate attempt loaded KB to about 1.4Gi but ended in `ECONNRESET`; those values must not be merged into the passing gateway-load table.

## Manual demonstrations

- **NetworkPolicy:** set kubectl context to `k3d-idea-validator`, then run `python scripts/verify_network_policy.py`. The verifier checks DNS, observes consecutive internet denials from an ordinary pod, confirms internet access from an M5-labelled pod, and deletes its temporary pods.
- **HPA:** in one PowerShell window run `kubectl get hpa gateway -n idea-validator -w`. From another, run `docker run --rm -v "${PWD}/scripts:/scripts:ro" -e BASE_URL=http://host.docker.internal:18080 -e VUS=6 -e DURATION=2m -e SETUP_USERS=1 grafana/k6:0.57.0 run /scripts/loadtest.js`. The setup creates a disposable smoke account; record the final replica count and k6 summary.
- **Good update / rollback:** deploy a good SHA first. Then set `gateway` to an unavailable `:bad1` image, capture the stalled rollout, run `kubectl rollout undo deployment/gateway -n idea-validator`, wait for readiness, and capture `kubectl rollout history`.
- **Jenkins failure demonstration:** use an isolated demo branch only. Make `scripts/smoke_test.sh` return non-zero after deployment, capture the failed Smoke stage and automatic rollback, restore the script, then capture a green run. Never perform this exercise on `main` or `dev`.
- **Nightly evaluation:** first obtain the team's reviewed labelled cases and baseline. Create `eval-labels` with key `labelled.jsonl` and `eval-baseline` with key `baseline.json`; the Jenkins evaluator deliberately refuses to run without these inputs.
- **Disk cleanup:** after saving evidence, run `docker system df`; stop the cluster when the lab is idle with `k3d cluster stop idea-validator`.

After each demonstration, record the date/time, branch, commit SHA, cluster context, Jenkins build or command result, and screenshot filename here. Redact tokens, passwords, kubeconfig contents, and API keys before saving evidence.
