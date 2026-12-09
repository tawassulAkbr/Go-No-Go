# Screenshot captions and submission status

These images were captured from the running local services or the public merged PR on 2 December 2026. The pod status image renders the actual `kubectl get pods -n idea-validator -o wide` output in a local HTML page; it is a command-output capture, not a terminal window.

| Image | Caption |
|---|---|
| `01-kubernetes-ui.png` | Go / No-Go sign-in page served by the Kubernetes ingress on port 18080. |
| `02-jenkins-login.png` | Historical local Jenkins first-time unlock page, captured before the bootstrap configured the `go-no-go-dev` job. A delivery job has not run. |
| `03-agentops-dashboard.png` | Live AgenticOps dashboard with latency, budget and recent ingestion drift fields. |
| `04-pods-status.png` | Raw pod listing before removal of a stale temporary model import pod. Use only to discuss that diagnostic state; it is not proof that every pod was healthy. |
| `05-merged-pr.png` | PR #27 merged into `dev`, with 16 commits shown in GitHub. |
| `06-pr-checks.png` | Green checks for PR #27, including test, UI and Docker build jobs. |
| `07-workloads-ready.png` | Live command output showing all 14 application Deployments and three data StatefulSets Ready. |
| `08-networkpolicy.png` | Captured PASS output from the live NetworkPolicy verifier: ordinary pod blocked, M5-labelled pod allowed. |
| `09-ui-overview.png` | Overview page from the Kubernetes UI, signed in with a disposable account and two saved public records. |
| `10-ui-profile.png` | Authenticated profile page showing the saved skills and student constraints. |
| `11-ui-discover.png` | Discover page before search: snapshot recommendations and the model-call budget control. |
| `12-ui-discover-results.png` | Full Discover page after searching `study`; six linked snapshot records appeared. These are retrieval results, not validated generated ideas. |
| `13-ui-validate.png` | Validate input page before submitting a new idea. |
| `14-ui-history.png` | Private history page with two saved public records; neither has a scored Validate verdict. |
| `15-ui-compare.png` | Compare page for two saved records; blank scores show that these records were not evaluated. |
| `19-jenkins-dev-job.png` | Authenticated Jenkins `go-no-go-dev` job after Build #17, showing the build history. |
| `20-jenkins-job-success.png` | Live Jenkins job page after Build #6; green #6 and red #5 are visible in the Builds panel. |
| `21-jenkins-build6-success.png` | Jenkins Build #6 status page for PR revision `53d35ce`, showing a successful run. |
| `22-jenkins-build6-console.png` | End of Build #6 console: gateway Smoke passed, `delivery-state` created, and `Finished: SUCCESS`. |
| `23-jenkins-build5-failure.png` | Jenkins Build #5 status page showing the failed PR revision `038e337`. |
| `24-jenkins-build5-rollback.png` | Build #5 console showing rollback of all 14 Deployments and `Finished: FAILURE`. |
| `25-jenkins-build8-success.png` | Jenkins Build #8 status page showing merged `dev` SHA `0bcf437` and a green result. |
| `26-jenkins-build8-console.png` | Build #8 console showing gateway Smoke pass, release marker `0bcf437`, and `Finished: SUCCESS`. |
| `27-jenkins-build10-success.png` | Live Jenkins Build #10 status page: green result from rewritten `dev` SHA `678e710`. |
| `28-jenkins-build10-console.png` | Build #10 console showing gateway and Phase 2 Smoke passes, release marker `678e710`, and `Finished: SUCCESS`. |
| `29-jenkins-build12-success.png` | Jenkins Build #12 status page showing success on merged `dev` SHA `6ab3dfe`. |
| `30-jenkins-build12-console.png` | Build #12 console showing gateway and Phase 2 Smoke passed, release marker `6ab3dfe`, and `Finished: SUCCESS`. The nightly evaluation stage was skipped by its condition. |
| `31-jenkins-build13-success.png` | Jenkins Build #13 status page showing success on merged `dev` SHA `86dd4f8`. |
| `32-jenkins-build13-console.png` | Build #13 console showing gateway and Phase 2 Smoke passed, release marker `86dd4f8`, and `Finished: SUCCESS`. The nightly evaluation stage was skipped by its condition. |
| `33-jenkins-build15-success.png` | Jenkins Build #15 status page showing success on merged PR #33 and `dev` SHA `8f990bc`. |
| `34-jenkins-build15-console.png` | Build #15 console showing gateway and Phase 2 Smoke passed, release marker `8f990bc`, and `Finished: SUCCESS`. The nightly evaluation stage was skipped by its condition. |
| `16-jenkins-build-success.png` | Jenkins Build #16 status page showing success on merged `dev` SHA `cbcffba`, which includes PR #34. |
| `16-jenkins-build-console.png` | Build #16 console showing gateway and Phase 2 Smoke passed, release marker `cbcffba`, and `Finished: SUCCESS`. |
| `17-jenkins-build-success.png` | Jenkins Build #17 status page showing success on merged `dev` SHA `6766ae7`, which includes PR #35. |
| `17-jenkins-build-console.png` | Build #17 console showing gateway and Phase 2 Smoke passed, release marker `6766ae7`, and `Finished: SUCCESS`. |
| `43-finetune-training-curve.png` | Kaggle T4 QLoRA training and validation loss curve (`eval_loss = 0.3342` at epoch 2.0, 146 steps) for the balanced `Qwen/Qwen2.5-1.5B-Instruct` scorer adapter. |
| `44-phase12-confusion-matrix.png` | Phase 12 held-out before/after confusion matrix (`n=8` held-out from 30 adjudicated ideas, Cohen's kappa `0.7301`, `0` false GO on NO-GO, `w2` retained without over-fitting). |

Still to capture from actual results: completed Discover list, cited six-score Validate card, challenge and what-if version 2, reviewed retrieval score, real fine-tuning comparison, before/after confusion matrices, and signed contribution table. No screenshot should be made to imply a result that has not occurred.

## 6 December UI refresh

The 30 light and dark desktop and mobile captures in `services/ui/docs/screenshots/2026-12-06-refresh/` came from the local UI on port 5173, connected to the local gateway, using a disposable account. Eight representative images are copied here as `35` through `42` and included in the evidence PDF. The search image shows source-linked snapshot records, not generated or validated ideas. The responsive audit in the same folder checked six screens at 375, 768, 1024 and 1440 pixels; it found no measured horizontal overflow or text below 12 pixels. These are local browser captures, not proof of the Kubernetes host ingress on 6 December.
