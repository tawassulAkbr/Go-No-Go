# Screenshot captions and submission status

These images were captured from the running local services or the public merged PR on 2 December 2026. The pod status image renders the actual `kubectl get pods -n idea-validator -o wide` output in a local HTML page; it is a command-output capture, not a terminal window.

| Image | Caption |
|---|---|
| `01-kubernetes-ui.png` | Go / No-Go sign-in page served by the Kubernetes ingress on port 18080. |
| `02-jenkins-login.png` | Local Jenkins container serving its first-time unlock page on port 8081; a delivery job has not run. |
| `03-agentops-dashboard.png` | Live AgenticOps dashboard with latency, budget and recent ingestion drift fields. |
| `04-pods-status.png` | Raw pod listing before removal of a stale temporary model import pod. Use only to discuss that diagnostic state; it is not proof that every pod was healthy. |
| `05-merged-pr.png` | PR #27 merged into `dev`, with 16 commits shown in GitHub. |
| `06-pr-checks.png` | Green checks for PR #27, including test, UI and Docker build jobs. |
| `07-workloads-ready.png` | Live command output showing all 14 application Deployments and three data StatefulSets Ready. |
| `08-networkpolicy.png` | Captured PASS output from the live NetworkPolicy verifier: ordinary pod blocked, M5-labelled pod allowed. |

Still to capture from actual results: green and failing Jenkins runs, controlled rollout and rollback, completed Discover list, cited six-score Validate card, challenge and what-if version 2, reviewed retrieval score, real fine-tuning comparison, before/after confusion matrices, and signed contribution table. No screenshot should be made to imply a result that has not occurred.
