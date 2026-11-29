# Idea Generator with Go / No-Go

**CS4032 Software Construction and Development — Semester Project** (group of 2)
National University of Computer and Emerging Sciences, Department of Software Engineering

An interactive multi-agent system that helps a student choose a project. It collects startup ideas and products from public sources into a searchable knowledge base, then works in two modes:

- **Discover:** the student gives a profile (skills, hours per week, weeks available, team size, compute, goal: startup / portfolio / course project). Agents debate and propose ideas that fit, including new ideas built from gaps found in the data.
- **Validate:** the student brings an idea. The system returns **GO / PIVOT / NO-GO / INSUFFICIENT EVIDENCE**, with the evidence behind it, what would change it, and how stable the verdict is.

> **The verdict is made by code, not by a language model.** Models produce six evidence-backed scores (0–5). A deterministic, unit-tested engine (M11) applies hard gates, weights, thresholds, confidence and a sensitivity check. This is decision support, not a prediction of success.

The target deployment uses Kubernetes, GitHub Actions and Jenkins. Code for Phases 0–8 is present at different levels of maturity. The dated [Phase 0–8 audit](docs/phase0-8-audit.md) distinguishes implemented code from acceptance evidence. In particular, the retrieval baseline needs human-written queries and labels, Phase 7 still needs a live hosted-model and target-cluster run, and Phase 8 needs an actual trained model and measured comparison.

---

## Documentation index

| File | What it is |
|---|---|
| [Project brief](docs/Project.pdf) and [project guide](docs/Project_Guide.pdf) | Course requirements and implementation guidance |
| [Rules](docs/rule.md) | Rules, requirements and limits (tags: **[B]** brief, **[G]** guide, **[T]** our convention). §19 holds our decisions A1–A10 |
| [Completion checklist](docs/project_completion.md) | Master plan: acceptance checklist U1–U10, module checklist M1–M14, submission checklist, timeline |
| [Phase 0–8 audit](docs/phase0-8-audit.md) | Evidence-backed status against the brief, rules, Figure 1 and phase plans (2026-11-29) |
| [Phase plans P00–P13](docs/Phases/) | What each member builds, in order, with Windows setup |
| [Service interfaces](docs/api.md) | Gateway and internal endpoints used by the modules |
| [Commands and ports](docs/Phases/Appendix_commands_and_ports.md) | Command cheat-sheet and port map |
| `docs/decisions/` | Design decision records (at least 3) |
| `docs/ai-usage-log.md` | Log of what AI tools wrote, what we changed and why |
| `docs/screenshots/` | Report screenshots with captions in `captions.md` |

---

## Table of contents

1. [Current implementation status](#current-implementation-status)
2. [What the user can do](#what-the-user-can-do)
3. [Architecture](#architecture)
4. [How the verdict is decided](#how-the-verdict-is-decided)
5. [Requirements](#requirements)
6. [Quick start (Windows)](#quick-start-windows)
7. [Step-by-step start](#step-by-step-start)
8. [Intended integrated user flow](#intended-integrated-user-flow)
9. [Development](#development)
10. [Testing](#testing)
11. [CI/CD](#cicd)
12. [Operating the cluster](#operating-the-cluster)
13. [Repository layout](#repository-layout)
14. [Ports and service names](#ports-and-service-names)
15. [Data collection and ethics](#data-collection-and-ethics)
16. [Troubleshooting](#troubleshooting)
17. [Team](#team)
18. [Known limits](#known-limits)

---

## Current implementation status

| Phase | Current state | Main acceptance gap |
|---|---|---|
| P0–P2 | Setup, contracts, CI, Docker and Kubernetes manifests are in the repository | Both-workstation, project-cluster and Jenkins demonstrations are not recorded |
| P3 | Deterministic M11 verdict engine and versioned rules implemented | Team sign-off and labelled-set threshold tuning remain |
| P4 | M2/M4/M5/M6i code and a 2,297-card snapshot from three public sources | On-cluster scout and M5-only internet policy need measured proof |
| P5 | Authenticated gateway and UI merged to `dev` | Full Discover/Challenge acceptance depends on later phases |
| P6 | M6 hybrid retrieval and M7 endpoints implemented | 20 human-written, human-labelled queries and an enforced baseline are absent |
| P7 | Validate state machine, scorers, critic, replay tests and browser evidence implemented | Hosted-model and target Kubernetes end-to-end run unverified; Phase 7 PR still open |
| P8 | Dataset, QLoRA, GGUF export, scorer and comparison code implemented | 300 examples, 60 human checks, trained GGUF and comparison results absent |

See the [audit](docs/phase0-8-audit.md) for evidence and remaining work. This table reports repository status as of **2026-11-29**, not a claim that the full project is complete.

---

## What the user can do

| # | The user can… |
|---|---|
| U1 | Sign up, log in and save a profile (changes later recommendations) |
| U2 | Ask for ideas in a niche or in general (Discover): a ranked list, each with a verdict and short reason |
| U3 | Watch the agents work live: running agent, tool calls and spend as they happen |
| U4 | Approve or decline an expensive deep search; the system states the cost and waits |
| U5 | Submit their own idea (Validate) and answer only the clarifying questions that change the result |
| U6 | Read a verdict card: verdict, gates, six scores with evidence links, weights, confidence, stability |
| U7 | Ask "what would make this GO?" and apply a change to get **version 2**, computed by the engine |
| U8 | Press **Challenge** on a claim; the critic re-checks it against evidence and defends or removes it |
| U9 | Compare ideas and see history; two ideas compare on all six dimensions |
| U10 | See why a verdict is INSUFFICIENT EVIDENCE: the card says what was missing and does not guess |

The same idea can get different verdicts for different students: a large idea can be GO for a team with 200 free hours and NO-GO for a solo student with 20.

---

## Architecture

Fourteen modules plus two jobs, each in its own container on Kubernetes (namespace `idea-validator`).

| Module | Service folder | Role |
|---|---|---|
| **M1** Web UI + API Gateway | `gateway`, `ui` | Only entrance: login, rate limits, validation, live progress (SSE), verdict card, approval prompt, history |
| **M2** Profile, Session, Cache | `profile` | Postgres (users, profiles, ideas, versions, runs) + Redis (cached verdicts and retrieval); migrations; layered routes → services → repositories |
| **M3** Orchestrator | `orchestrator` | Runs Discover and Validate as testable state machines: parallel agents, retries, timeouts, budget stop, re-run only what changed, full tracing |
| **M4** Scout agents | `scouts` | Bring in new data from ≥ 3 sources; CronJob and on demand |
| **M5** Tool Layer | `tools` | The **single** controlled exit to the internet: allow-list, robots.txt, rate limits, cache, sanitiser, LLM connector |
| **M6** Knowledge Base (RAG) | `kb` | Hybrid search (vector + keyword + RRF) with cross-encoder reranking, filters, citations, freshness and coverage tracking |
| **M6i** Ingestion jobs | `jobs/ingestion` | Raw items → idea cards → dedupe → chunk → embed → index |
| **M7** Niche & Trend Analyst | `analyst` | Named niches, monthly time series, rising / flat / saturated labels, gaps |
| **M8** Idea Generator agents | `ideation` | Ideator, Gap Analyst and Skeptic debate (≤ 3 rounds); defeated ideas are dropped |
| **M9** Validation agents | `validators` | Four scorers in parallel: Demand & Pain, Competition & Differentiation, Feasibility (+ Learning), Risk |
| **M10** Scoring Model | `scorer` | Fine-tuned 1B–3B model (QLoRA, GGUF) with a hosted fallback |
| **M10t** Fine-tuning pipeline | `jobs/finetune` | Offline: data, training, evaluation |
| **M11** Verdict Engine | `verdict` | Plain code, no LLM: gates, weights, thresholds, confidence, sensitivity, what-if |
| **M12** Critic & Guardrails | `critic` | Claim check against evidence, injection defence, input rail, approval above budget |
| **M13** AgenticOps | `agentops` | Traces, budgets, prompt/rubric registry, evaluation harness, drift reports, dashboard |
| **M14** Platform | `.github/`, `Jenkinsfile`, `k8s/` | GitHub protected `main`, GitHub Actions, Jenkins, registry, Kubernetes |

Rules that shape the design:

- The Kubernetes NetworkPolicy is designed so only **M5** can reach the internet. Its enforcement still needs a target-cluster test. Hosted-LLM calls are routed through M5, which holds the LLM key.
- The browser talks only to **M1**.
- Every score and claim cites evidence ids, otherwise the scorer abstains.
- Fetched text is data, never instructions.

---

## How the verdict is decided

```
idea + profile + six scored dimensions
 └─ Evidence gate    (≥ 3 sources on ≥ 2 platforms)?   no → INSUFFICIENT EVIDENCE
 └─ Feasibility gate (fits the student's hours)?       no → NO-GO (hours gap stated)
 └─ Risk gate        (no legal/safety blocker)?        no → NO-GO (blocker named)
 └─ Duplicate gate   (no same-user clone, unless Differentiation ≥ 3)? no → NO-GO (product named)
 └─ weighted score 0–100 from the profile's weights
 └─ overall confidence < 0.5 ?                         yes → INSUFFICIENT EVIDENCE
 └─ score ≥ T_go and no first-five score below floor?
        yes → sensitivity check → GO (STABLE) or GO, BORDERLINE (shows what flips it)
        no  → score ≥ T_no ? yes → PIVOT (names weakest dimension) · no → NO-GO
```

- **Six dimensions**, each 0–5 with a confidence and evidence ids: Demand & pain, Competition, Differentiation, Feasibility for this student, Risk, Learning & portfolio value.
- **Weights** come from the goal and sum to 100:

  | Goal | Demand | Compet. | Differ. | Feasib. | Risk | Learn. |
  |---|---|---|---|---|---|---|
  | Startup | 25 | 20 | 20 | 15 | 15 | 5 |
  | Portfolio | 15 | 15 | 15 | 25 | 10 | 20 |
  | Course project | 10 | 10 | 15 | 35 | 10 | 20 |

- **Thresholds** (starting values; labelled-set tuning pending): `T_go = 70`, `T_no = 50`, `floor = 1.5` (first five dimensions only; Learning is exempt).
- **Confidence** = 0.7 × mean(dimension confidence) + 0.3 × min(1, sources / 5).
- **Challenge:** each critic-accepted objection lowers the matching score by 0.5 (max 1.0) and its confidence by 0.1.
- **Sensitivity:** 14 runs (6 weights × ±20 % + the least-confident score ±1). Any flip → BORDERLINE.
- **What-if:** the smallest change that gives a stable GO; applying it creates version 2.
- **Worked example** (Portfolio, scores 3.5 / 2.0 / 3.0 / 4.0 / 3.5 / 4.5): 70.5 → GO; with the Feasibility weight 25 → 20 the score is ≈ 69.9 → PIVOT, so the card says **GO, BORDERLINE**; raising Competition to 3.0 gives 73.5 (≈ 73.1 under the same weight change) → stable GO. This is a unit test.

The rules live in `config/verdict.yaml`, deployed as a ConfigMap. Rubrics are versioned files in `rubrics/`.

---

## Requirements

**Machine:** Windows 10 22H2 (build 19045+) or Windows 11, **16 GB RAM recommended** (8 GB is very tight), **≥ 40 GB free disk**, virtualization enabled in BIOS/UEFI.

**Tools** (full instructions in [Phase 0](docs/Phases/P00_windows_setup.md)):

| Tool | Notes |
|---|---|
| WSL 2 + Docker Desktop | WSL 2 backend on. **Do not** enable Docker Desktop's built-in Kubernetes |
| k3d | Local Kubernetes (k3s in Docker). It enforces NetworkPolicy, which this project needs |
| kubectl, Helm | Cluster tooling |
| Git, GitHub CLI | `gh auth login` once |
| Python 3.12, Node.js LTS | For services, tests and the UI |

Cap WSL memory in `%UserProfile%\.wslconfig` (6–8 GB), then `wsl --shutdown`.

Keep the repo on a short path such as `C:\dev\idea-validator` (not OneDrive or Desktop).

**API keys** (put them only in your local `.env`, never commit): GitHub token (public read, no scopes), Product Hunt developer token, a hosted-LLM API key, and optionally Reddit client id/secret if its current API terms allow it. Copy `.env.example` to `.env` and fill the names in.

---

## Quick start (Windows)

The application startup below is planned for P13. For the current workstation setup, follow [Phase 0](docs/Phases/P00_windows_setup.md).

```powershell
git clone https://github.com/<OWNER>/idea-validator.git C:\dev\idea-validator
cd C:\dev\idea-validator
Copy-Item .env.example .env          # then edit .env and fill in your keys
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
```

`scripts\bootstrap.ps1` does everything in [Step-by-step start](#step-by-step-start): checks tools, starts the dev stack, creates the registry and cluster, builds and pushes every image, creates secrets from `.env`, deploys, waits for pods and prints the URL.

When it finishes, open **http://localhost:8080** and run the smoke test:

```powershell
bash scripts/smoke_test.sh      # Git Bash or WSL; checks /api/health and that no pod is not Ready
```

---

## Step-by-step start

Use this if you prefer to run each step yourself or if `bootstrap.ps1` stops somewhere.

**1. Check your machine**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1     # every line must say [OK]
```

**2. Dev stack (Postgres, Redis, Qdrant)**

```powershell
docker compose up -d
docker compose ps
```

**3. Registry and cluster**

```powershell
k3d registry create idea-registry --port 5001
k3d cluster create idea-validator --servers 1 --agents 2 `
    --registry-use k3d-idea-registry:5001 `
    -p "8080:80@loadbalancer"
kubectl config current-context        # must print k3d-idea-validator
kubectl create namespace idea-validator
kubectl config set-context --current --namespace=idea-validator
```

**4. Build and push all images** (tagged by commit SHA, never only `latest`)

```powershell
scripts\build_push.ps1
```

**5. Create secrets** (values come from your `.env`, never from the repo)

```powershell
kubectl create secret generic api-keys -n idea-validator `
  --from-literal=GITHUB_TOKEN=$env:GITHUB_TOKEN `
  --from-literal=PRODUCTHUNT_TOKEN=$env:PRODUCTHUNT_TOKEN `
  --from-literal=LLM_API_KEY=$env:LLM_API_KEY
```

Also create the database password and JWT secret the same way (names are listed in `.env.example`).

**6. Deploy**

```powershell
kubectl apply -k k8s/overlays/local
kubectl get pods -n idea-validator         # wait until every pod is Running/Ready
```

**7. Load the knowledge base without internet** (uses the committed snapshot)

```powershell
python -m ingestion --from-snapshot
```

Alternatively, collect fresh data by triggering a scout manually:

```powershell
kubectl create job --from=cronjob/scout-hn scout-hn-manual -n idea-validator
kubectl logs job/scout-hn-manual -n idea-validator
```

**8. Scoring model (M10)**

Prepare the M10t dataset on the laptop only after both members have added the P12 reserved IDs to `eval/labelled/ids.txt`. Follow [`jobs/finetune/README.md`](jobs/finetune/README.md) to draft, human-check, validate and split the examples. Training runs in the committed Colab/Kaggle notebook on a GPU; the laptop and cluster only serve the exported GGUF. The current model release record is [`jobs/finetune/MODEL.md`](jobs/finetune/MODEL.md).

After training, publish the fine-tuned GGUF as a GitHub Release asset and record its link and SHA-256 in `jobs/finetune/MODEL.md`. This has **not happened yet**. Once the artifact exists, download it. On a new cluster, create the PVC and import the model before starting the scorer deployment:

```powershell
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/scorer-model-pvc.yaml
kubectl wait --for=jsonpath='{.status.phase}'=Bound pvc/scorer-models -n idea-validator --timeout=120s
kubectl apply -f k8s/model-import-pod.yaml
kubectl wait --for=condition=Ready pod/model-import -n idea-validator --timeout=120s
kubectl cp .\model.gguf idea-validator/model-import:/models/model.gguf
kubectl delete pod model-import -n idea-validator
kubectl apply -k k8s/overlays/local
```

If the model is not loaded, M10 falls back to the hosted model and logs each fallback.

Run the checked-set comparison with `BASE_SCORER_URL` and `TUNED_SCORER_URL` set to local llama-server endpoints, plus M5 configured for the hosted model:

```bash
python jobs/evaluation/compare_models.py --test jobs/finetune/data/test.jsonl --failure-note "Explain this measured case using its evidence and rubric."
```

This writes `eval/results/model_comparison.json` and `.md`. The comparison script requires at least 60 checked test rows. Do not treat the pending model record or decision table as measured results.

**9. Open the app**

Browse to **http://localhost:8080**. The API answers at `http://localhost:8080/api/health`.

**Pause and resume** to save RAM:

```powershell
k3d cluster stop idea-validator
k3d cluster start idea-validator
```

---

## Intended integrated user flow

The steps below describe the target experience. See [current implementation status](#current-implementation-status) before treating each step as demonstrated end to end.

1. **Sign up** and log in, then fill in your **profile**: skills, hours per week, weeks available, team size, compute, goal, interests.
2. **Discover:** choose a niche (or general) and start a run. Watch the live panel; approve or decline if the system asks to go over budget.
3. **Validate:** submit your own idea and answer any clarifying question.
4. Read the **verdict card**: verdict, the four gates, six scores with evidence links, weights, confidence and stability.
5. Press **Challenge** on a claim, or ask **"what would make this GO?"** and apply a change to get version 2.
6. Use **History** and **Compare** to see past ideas and two ideas side by side on all six dimensions.
7. Operators: open the AgenticOps dashboard with `kubectl port-forward svc/agentops 8113:8000 -n idea-validator`, then browse to http://localhost:8113/dashboard.

---

## Development

For Phase 1, run these commands from the repository root on each Windows workstation.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e libs/contracts pytest pre-commit
pre-commit install
python -m pytest -q libs/contracts
```

After editing a shared model, regenerate its schemas with `python -m contracts.export libs/contracts/schemas` before running the tests. The service commands below apply once the corresponding services exist.

```powershell
# one service, e.g. the verdict engine
cd services\verdict
py -3.12 -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r ..\..\requirements-dev.txt
pip install -e ..\..\libs\contracts
uvicorn src.main:app --reload --port 8111      # Swagger at http://localhost:8111/docs
```

- Local dev port for module Mn is **8100 + n** (see the port table below). The UI dev server runs on 5173.
- Shared schemas live in `libs/contracts` (Pydantic, one file per record; JSON Schema exported to `libs/contracts/schemas/`). Shared tracing and LLM clients live in `libs/tracing` and `libs/llm`.
- Images are built with the **repo root as build context** so every image can copy `libs/contracts`:
  `docker build -f services/<name>/Dockerfile -t localhost:5001/<name>:$(git rev-parse --short HEAD) .`
- Settings come from environment variables or ConfigMaps. Never hard-code `localhost` or an address in an image.
- Commits follow conventional commits (`feat(verdict): add duplicate gate`). Branches: `feat/<module>-<what>`, `fix/…`, `test/…`, `docs/…`.
- Install the hooks once on each PC: `pre-commit install` (ruff, ruff-format, gitleaks).
- Line endings are LF (`.gitattributes`). Shell scripts must stay LF or they fail inside Linux containers.

---

## Testing

```powershell
pytest services/verdict libs/contracts -q          # Verdict Engine + contracts (includes the worked example)
pytest --import-mode=importlib eval/retrieval/test_metrics.py -q # retrieval metric unit tests
cd services\ui ; npm ci ; npm run lint ; npm test -- --run     # UI component tests
ruff check . ; mypy services libs
```

- **Verdict Engine tests** cover every gate (pass and fail), gate order, each threshold edge (69.99 / 70.00, 49.99 / 50.00, floor 1.5), confidence, the challenge cap, the 14 sensitivity runs, what-if, determinism, abstained-dimension handling and the worked example.
- **Behaviour tests** replay recorded model responses (no live model): invalid JSON from a scorer, a tool timeout, an empty source and a poisoned page.
- **Retrieval quality gate:** `eval/retrieval/test_gate.py` is conditional in PR CI until `eval/retrieval/baseline.json` is produced from human-written queries and human relevance labels. The [AI pre-review workbook](eval/retrieval/review_sheet_ai_prereview.xlsx) is only a review aid; it is not the required baseline.
- **Evaluation tooling** in `jobs/evaluation/` includes the model comparison runner. Labelled end-to-end results, confusion matrix, and a verified nightly Kubernetes/Jenkins run have not been produced yet.
- **Leakage guard:** `python scripts\check_leakage.py` fails if any labelled idea appears in the fine-tuning training set.

---

## CI/CD

**GitHub Actions** defines pull-request lint and type checks, Python and UI tests, Docker builds and Trivy scans, Kubernetes manifest validation, and a secret scan. The retrieval quality gate is currently conditional because the human-reviewed baseline is missing. Required-check and review protection settings must be verified in GitHub; workflow files alone do not establish protection.

**Jenkinsfile** defines the intended checkout → build → registry → deploy → smoke-test pipeline and a nightly evaluation path. A successful run on the target cluster and a measured nightly comparison still need to be captured.

The deployment design keeps kubeconfig in a Jenkins credential. On a laptop, SCM polling can trigger Jenkins without a public webhook.

The rules require `main` protection, passing checks and one review from the other member. Verify the current repository settings and reviews before counting this as acceptance evidence.

---

## Operating the cluster

```powershell
kubectl get pods,svc,cronjob,hpa -n idea-validator
kubectl logs deploy/<name> -n idea-validator --tail=100
kubectl describe pod <pod> -n idea-validator
kubectl top pods -n idea-validator

# rollout and rollback
kubectl rollout status deploy/gateway -n idea-validator
kubectl rollout history deploy/gateway -n idea-validator
kubectl rollout undo deploy/gateway -n idea-validator

# NetworkPolicy test: a normal pod must FAIL to reach the internet, M5 must succeed
kubectl run nettest --image=busybox:1.36 --restart=Never --rm -it -n idea-validator -- wget -T 5 -qO- https://example.com
kubectl exec -n idea-validator deploy/tools -- python -c "import urllib.request;print(urllib.request.urlopen('https://example.com',timeout=8).status)"
```

Every workload has liveness and readiness probes, runs as non-root with a pinned image tag, and has CPU and memory requests and limits taken from `kubectl top` measurements. The gateway is autoscaled (HPA) and stateless deployments use a rolling update with `maxUnavailable: 0`.

---

## Repository layout

```
.
├── README.md                     this file
├── services/                     gateway, ui, profile, orchestrator, scouts, tools, kb,
│                                 analyst, ideation, validators, scorer, verdict, critic, agentops
├── jobs/                         ingestion, finetune, evaluation
├── libs/                         contracts, tracing, llm
├── rubrics/                      one versioned file per dimension (e.g. demand_pain@v3.yaml)
├── config/                       verdict.yaml (weights, thresholds), budgets.yaml
├── eval/                         retrieval/, labelled/, results/, baseline.json
├── data/snapshot/                cards.jsonl.gz (offline snapshot of the card data)
├── k8s/                          base/ and overlays/local (Kustomize)
├── jenkins/                      Jenkins image
├── scripts/                      bootstrap, build/push, deploy, smoke test, rollback, tune, leakage check
├── docs/                         brief and guide PDFs, Phases/, rules, checklist, AI log and planned report materials
├── .github/                      workflows/, PR and issue templates
├── Jenkinsfile
├── docker-compose.yml            development only; the target is Kubernetes
└── .env.example                  names only, no secrets
```

---

## Ports and service names

| Module | Service | Local dev port | Cluster Service |
|---|---|---|---|
| M1 | `gateway`, `ui` | 8101, 5173 | `gateway:8000`, `ui:80` |
| M2 | `profile` | 8102 | `profile:8000` |
| M3 | `orchestrator` | 8103 | `orchestrator:8000` |
| M4 | `scouts` | 8104 | `scouts:8000` |
| M5 | `tools` (label `egress=internet`) | 8105 | `tools:8000` |
| M6 | `kb` | 8106 | `kb:8000` |
| M7 | `analyst` | 8107 | `analyst:8000` |
| M8 | `ideation` | 8108 | `ideation:8000` |
| M9 | `validators` | 8109 | `validators:8000` |
| M10 | `scorer` (+ `llama-server` sidecar) | 8110 | `scorer:8000` |
| M11 | `verdict` | 8111 | `verdict:8000` |
| M12 | `critic` | 8112 | `critic:8000` |
| M13 | `agentops` | 8113 | `agentops:8000` |

Infrastructure: Postgres 5432 · Redis 6379 · Qdrant 6333 · Jenkins 8081 · registry 5001 · ingress 8080.

Every service exposes `/health` (alive), `/ready` (can serve now) and `/metrics`.

---

## Data collection and ethics

- The phase-four snapshot contains 2,297 cards from Hacker News, crates.io and RubyGems. GitHub, Product Hunt and Reddit connectors are available subject to source permissions and credentials. See the [phase-four run instructions and verification results](docs/Phases/P04_data_foundation.md#branch-implementation-and-verification-2026-11-28).
- We obey `robots.txt`, apply per-domain rate limits, send a clear `User-Agent`, cache responses and back off on errors.
- No logins and no private data. Each card keeps only a name, public text, public URL and its source; the verdict card links back to the sources.
- Fetched text may contain instructions aimed at models. M5's sanitiser neutralises them, M12 never obeys them, and a poisoned page can never change a score or verdict.
- A snapshot of the card data is committed so the system does not depend on a website being up.
- No keys or passwords are committed. If a secret is ever committed, rotate it first, then clean the history.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `docker: error during connect` | Docker Desktop or WSL is not running |
| `bad interpreter: /bin/sh^M` in a container | CRLF in a `.sh` file: check `.gitattributes`, then `git add --renormalize .` |
| Port already in use (5432, 6379, 8080) | `netstat -ano \| findstr :5432`, stop the process or change the host port |
| `.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| NetworkPolicy test succeeds from a normal pod | You are not on the k3d cluster: `kubectl config current-context` must print `k3d-idea-validator`, and no other pod may carry the `egress: internet` label |
| `/api/health` returns 404 | Traefik middleware API version differs: `kubectl api-resources \| findstr -i middleware` |
| Pods `Pending` or `OOMKilled` | Lower replicas, cap WSL memory, stop unused containers, `docker system df` |
| Rollout stalls | The new image fails readiness: `kubectl rollout undo deploy/<name> -n idea-validator` |
| A pod cannot download a model | Pods have no internet by design: models are baked into images or copied into a PVC |

Never run `kubectl` against a cluster you did not create. Check the context first.

---

## Team

| | Member 1 (Data & Platform) | Member 2 (Product & Intelligence) |
|---|---|---|
| Name / roll no. | _fill in_ | _fill in_ |
| Modules | M2, M4, M5, M6, M6i, M7, M13, M14 | M1, M3, M8, M9, M10, M10t, M11, M12 |

Both members commit code, review each other's pull requests and can explain the whole system. The signed contribution table is in the report and matches `git shortlog -sn --all`.

---

## Known limits

- Decision support only: the verdict is explainable and repeatable, but it is not a prediction of success.
- The current weights and thresholds are starting values. Tuning on the team's own labelled set remains pending.
- The fine-tuned scorer pipeline exists, but there is no trained release or measured base-versus-tuned-versus-hosted comparison yet.
- Jenkins runs as root with the host Docker socket, a lab convenience for a single laptop.
- The system is sized for a development laptop (k3d, CPU-only model serving).
