# Final live audit, 2 December 2026

This record separates a running implementation from the project brief's final acceptance evidence. All measurements are local observations, not rubric marks.

| Check | Observed result | Acceptance scope |
|---|---|---|
| Kubernetes | 14 application Deployments and three data StatefulSets Ready; UI and gateway HTTP 200 | Full local overlay running |
| Data services | Redis PONG, PostgreSQL SELECT 1, Qdrant collections status ok | Live data path available |
| Model services | Scorer ready, M5 model tools ready with Ollama | Local model path available |
| Gateway smoke | Authenticated registration, profile, market, Validate start and owned-run checks passed | Basic user path passed |
| Python | 282 passed, five skipped in the explicit suite | Reviewed retrieval gate excluded; labels and baseline missing |
| UI | 14 tests passed; lint, TypeScript and Vite build passed | Component and build checks passed |
| GitHub PR #30 | Expired disposable JWT redacted from load JSON; corrected PR merged into `dev` | Secrets check fixed; merged into `dev` |
| Jenkins | Build #12 delivered merged `dev` SHA `6ab3dfe` with Build, Push, Deploy, Smoke success; Build #5 rolled back 14 Deployments after failure | New report PR is not merged or delivered |
| Data collection | 2,393 live cards: RubyGems 850, Hacker News 848, crates.io 601, GitHub 94 | Four sources and 1,500-card floor passed |
| Discover | Analyst `/gaps` returned zero cited gaps | Ranked validated idea list unproven |
| Validate | Saved CARD after clarification; one of six final scores supported, `INSUFFICIENT_EVIDENCE` | Six cited scores unproven |
| Load | 60 readings over ten minutes; 361 k6 checks passed, zero failed, 92.09 ms p95; HPA one to four | Covers gateway/profile/market, not heavy Validate |

The load data are in `data/phase10/resource-summary-20261202.json` and `data/phase10/k6-paced-20261202.json`; the latter has a redacted expired test JWT. Jenkins Build #12 screenshots are `docs/screenshots/29-jenkins-build12-success.png` and `30-jenkins-build12-console.png`. The cluster `delivery-state` ConfigMap had tag `6ab3dfe`, matching the Build #12 revision. Full Validate and Discover evidence are in `docs/evidence/phase12/`.

The reviewed retrieval query file remains `pending` with empty relevance labels; `eval/retrieval/baseline.json` and cluster `eval-labels`/`eval-baseline` ConfigMaps are absent. The fine-tuning release URL, checksum and training curve remain pending in `jobs/finetune/MODEL.md`. The nightly Jenkins evaluation stage is configured but cannot produce a valid comparison without these inputs. Neither the test harness nor AI review can substitute for the required independent team labels.

The PDF evidence draft contains the measured state and 27 actual screenshots. PRs #30 and #31 merged into `dev` during this audit. Jenkins subsequently delivered that `dev` SHA in Build #12, including the full image build and smoke. Required final student review, signatures, cited Discover ideas, a fully supported Validate verdict, reviewed model evaluation and nightly run remain open. The workstation had about 0.21 GiB free on C: at the final check, so another manual full image build was not attempted.
