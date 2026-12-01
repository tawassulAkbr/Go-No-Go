# Phase 10 evidence ledger

This file tracks implementation separately from lab observations. The local k3d cluster and Jenkins container were running on 2 December 2026. Keep deployment checks distinct from a successful Jenkins delivery run.

## Runtime evidence

| Requirement | Result | Evidence to record |
|---|---|---|
| Jenkins container, `kubeconfig` and SCM job | Local bootstrap complete; no delivery build yet | `jenkins/bootstrap.ps1` tested the kubeconfig from inside the container; bootstrap log reported `go-no-go-dev` and credential `kubeconfig`. The job tracks `dev`. Public Git checkout and a delivery build still need a run. |
| Commit-SHA build, push, deploy and smoke | Pending | Green build number, checked-out SHA, stage log, rollout status |
| Fail-closed smoke and rollback path | Pending | Failing Smoke build number, rollback output, subsequent green build |
| Nightly evaluation | Pending | Timer build number, last-deployed SHA, evaluator summary and baseline result |
| M5-only egress policy | Passed on 2 December | [Captured verifier output](../../screenshots/08-networkpolicy.png) and the `k3d-idea-validator` context. |
| Gateway HPA under load | Pending | Before/after `kubectl get hpa`, k6 summary, cluster context |
| Rolling update and rollback demo | Passed on 2 December for UI | `ui:7330419` was pushed, rolled out successfully, undone to `ui:5504e74` (revision 5), then restored to `ui:7330419` (revision 6). Both rollout status checks succeeded. |
| Resource measurements | Pending | Raw `data/phase10/top.txt`, scenario description and completed table below |
| End-of-session cleanup | Pending | `docker system df` output and confirmation the k3d cluster was stopped when idle |

### Local resource incident during the acceptance pass

The workstation had 0.23 GB free on C: while Docker's VHDX occupied 45.55 GB. `docker system df` reported 3.159 GB of unused build cache, which was pruned; this freed space inside Docker but did not shrink the host VHDX. During concurrent Compose and k3d operation, gateway readiness fell to 0/4 and the ingress returned HTTP 503. The duplicate Compose containers were stopped, and the local gateway HPA was temporarily capped at one replica. All 14 Deployments subsequently returned Ready. The HPA cap is a local runtime patch; the manifest still has the original maximum. Do not describe the cluster as continuously healthy or the host disk issue as resolved.

After a later Validate attempt, several services again restarted. `kubectl describe pod profile` showed `GET /health` and `/ready` probe timeouts at the previous one-second default, followed by kubelet liveness restarts; the application log showed startup and a cancellation during shutdown rather than an application exception. `kubectl top pods` showed the Ollama sidecar using nearly three CPU cores while the 250m CPU-limited API containers had very little headroom. The local overlay now gives application probes at least three seconds and six liveness failures before restart. This change has a rendered-manifest regression test, but a stable long-duration Validate run still needs live proof.

## Resource measurements for the project report

Run `scripts/measure_resources.ps1` while a realistic Discover plus several Validate runs and the documented k6 load are active. The script records raw `kubectl top pods --containers` samples every ten seconds for ten minutes by default. Calculate typical and peak CPU/memory from those observations; do not use the existing manifest values as measured data. The report should include the populated table and explain the workload used.

| Workload/container | Typical CPU | Typical memory | Peak CPU | Peak memory | Configured request | Configured limit | Scenario/date |
|---|---:|---:|---:|---:|---|---|---|
| gateway | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| ui | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| profile | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| orchestrator | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| scouts | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| tools | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| kb | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| analyst | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| ideation | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| validators | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| scorer | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| ollama | Pending | Pending | Pending | Pending | 1 CPU / 2Gi | 3 CPU / 4Gi | Pending |
| verdict | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| critic | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| agentops | Pending | Pending | Pending | Pending | 25m / 64Mi | 250m / 256Mi | Pending |
| postgres | Pending | Pending | Pending | Pending | See `k8s/base/stateful.yaml` | See `k8s/base/stateful.yaml` | Pending |
| redis | Pending | Pending | Pending | Pending | See `k8s/base/stateful.yaml` | See `k8s/base/stateful.yaml` | Pending |
| qdrant | Pending | Pending | Pending | Pending | See `k8s/base/stateful.yaml` | See `k8s/base/stateful.yaml` | Pending |

## Manual demonstrations

- **NetworkPolicy:** set kubectl context to `k3d-idea-validator`, then run `python scripts/verify_network_policy.py`. The verifier checks DNS, observes consecutive internet denials from an ordinary pod, confirms internet access from an M5-labelled pod, and deletes its temporary pods.
- **HPA:** in one PowerShell window run `kubectl get hpa gateway -n idea-validator -w`. From another, run `docker run --rm -v "${PWD}/scripts:/scripts:ro" -e BASE_URL=http://host.docker.internal:8080 -e VUS=12 -e DURATION=2m grafana/k6 run /scripts/loadtest.js`. The setup creates disposable smoke accounts; record the final replica count and k6 summary.
- **Good update / rollback:** deploy a good SHA first. Then set `gateway` to an unavailable `:bad1` image, capture the stalled rollout, run `kubectl rollout undo deployment/gateway -n idea-validator`, wait for readiness, and capture `kubectl rollout history`.
- **Jenkins failure demonstration:** use an isolated demo branch only. Make `scripts/smoke_test.sh` return non-zero after deployment, capture the failed Smoke stage and automatic rollback, restore the script, then capture a green run. Never perform this exercise on `main` or `dev`.
- **Nightly evaluation:** first obtain the team's reviewed labelled cases and baseline. Create `eval-labels` with key `labelled.jsonl` and `eval-baseline` with key `baseline.json`; the Jenkins evaluator deliberately refuses to run without these inputs.
- **Disk cleanup:** after saving evidence, run `docker system df`; stop the cluster when the lab is idle with `k3d cluster stop idea-validator`.

After each demonstration, record the date/time, branch, commit SHA, cluster context, Jenkins build or command result, and screenshot filename here. Redact tokens, passwords, kubeconfig contents, and API keys before saving evidence.
