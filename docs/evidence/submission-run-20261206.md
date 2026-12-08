# Submission run evidence — 6 December 2026

This records checks made against the local workspace and existing lab cluster. It is an AI-assisted evidence draft for the two project members to review. Historical Jenkins screenshots and earlier load results remain dated evidence, not new results from this run.

## Follow-up live walk on 6 December

Docker Desktop restarted after disposable pytest caches and temporary report renders were removed; the host then had about 157 MB free, falling below 100 MB during checks. The duplicate Compose profile container was stopped because it kept restarting without its Compose Postgres dependency. The k3d server and registry ran. Its existing load balancer remained stopped, and host `kubectl` could not reach API port 58064. A temporary Nginx container on the k3d network exposed the existing ingress at `127.0.0.1:18080` for browser testing. The UI and `/api/health` each returned HTTP 200. Inside the server, all 14 application Deployments and three data StatefulSets were Ready; the sole non-running pod was a completed ingestion job.

Edge exercised a disposable account through login screen, overview, profile, Discover search and results, Validate, history, compare, sign out, and sign in. A full Validate run reached a saved card with `INSUFFICIENT_EVIDENCE`, six score slots and six abstentions. The challenge and what-if panels opened. This verifies the abstention path, not the six cited scores or a GO/PIVOT/NO-GO result. The deployed UI image remained `ui:6766ae7`, older than current `dev`, and labeled that unscored result `STABLE`; the source UI was corrected to display `NOT ASSESSED` for insufficient evidence. The running cluster has not received that source correction.

Jenkins `/login` returned HTTP 200. The authenticated job API reported build 19 still building; its console ended in a resumed Docker image assembly step, with no completed result. No new pipeline success, rollout, rollback or nightly evaluation is claimed. The remaining human review, dataset, model and submission gates below remain open.

## Source and local UI

| Check | Observed result |
|---|---|
| Python tests, scoped to `services libs jobs scripts eval`, using `--import-mode=importlib` and a workspace temp directory | 301 passed, five skipped; `eval/retrieval/test_gate.py` excluded because its reviewed `baseline.json` is absent |
| UI unit tests | 24 passed |
| UI ESLint, TypeScript and Vite production build | Passed |
| Local UI proxy to gateway | Authentication succeeded. Idea generation returned 422 because the Compose snapshot had no qualifying cited gaps in any of its eight niches; the earlier 503 was not reproduced. |
| Browser screenshots | 30 new PNGs in `services/ui/docs/screenshots/2026-12-06-refresh/`, with eight representatives in `docs/screenshots/35`–`42`; light and dark themes, desktop and 375-pixel mobile views |
| Responsive audit | Six screens at 375, 768, 1024 and 1440 pixels; no measured horizontal overflow or visible text below 12 pixels. JSON: `services/ui/docs/screenshots/2026-12-06-refresh/ui-audit.json`. |

## Docker, Kubernetes and Jenkins

Docker Desktop reported `running`. The duplicate Compose application stack was left stopped while the k3d deployment was checked to avoid concurrent CPU load. The registry, server and tools containers started sequentially. The existing k3d load-balancer container failed to bind its host API port 58064 because Windows excludes 58049–58148. The host kubeconfig and ingress therefore could not be used for this check.

Inside the k3d server, `kubectl get deployments,statefulsets -n idea-validator` reported 14/14 application Deployments and 3/3 data StatefulSets Ready. The UI service returned HTML, and a request from its pod to `http://gateway:8000/ready` returned HTTP 200. A disposable authenticated smoke from the gateway pod recorded registration 201, profile 200, market search 200 with three results. Analyst `/gaps?niche=niche_1` returned 200 with two cited gaps. The two gaps share the same two issue cards, as recorded in `discover-20261204.md`; ranked validation was not rerun.

Jenkins started and `/login` returned HTTP 200. Its `go-no-go-dev` Build #18 was still marked building after an earlier Docker/Jenkins shutdown; the console tail ended with a paused build resuming, not a completed delivery. Build #17 remained the last completed successful build. No new Jenkins deployment, ingress smoke, or nightly reviewed evaluation is claimed here.

After the live checks, C: reached zero free bytes and Docker's engine became unavailable. Disposable pytest outputs, duplicate temporary captures and 20 temporary report/browser profiles were removed without touching project data or Docker volumes; about 184 MB was free afterward. Docker was not restarted with so little headroom, so the Ready count above is a point-in-time result. The report renderer now removes its own temporary Edge profile; a rerender left the profile count at zero. GitHub Actions push workflows completed successfully for both the `dev` submission commit and the `main` merge commit.

## Missing submission inputs

Fine-tuning preparation refused the empty `eval/labelled/ids.txt` list. There is no reviewed 300-example training set, 60 hand-checked test examples, released GGUF, checksum or measured base/fine-tuned/hosted comparison. Retrieval query authorship and independent relevance review are incomplete, so no human-rated baseline exists. The independent Phase 12 verdict decisions, confusion matrices, contribution signatures and second-PC fresh-clone check are also absent. These require actual team review or external GPU/model resources; no fixture or AI draft is substituted for them.

The updated core report has four pages. The evidence PDF has 48 pages: the core report, one dated update page and 43 captioned screenshots. Screenshots are separate from the brief's ten-page core report limit.
