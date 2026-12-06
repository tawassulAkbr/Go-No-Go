# Runtime completion design

## Intent

Bring the existing Go / No-Go application from a local Compose demonstration to a repeatable, evidence-backed Kubernetes and Jenkins demonstration. Preserve the brief's rule that only the deterministic Verdict Engine decides a verdict and that unsupported evidence yields abstention.

## Constraints

- The workstation has less than 3 GB free on C: and its old k3d cluster has no server node.
- Human relevance judgments, team verdict labels, the trained GGUF, and the second workstation are not available in this repository. Automation must not impersonate either member or claim those acceptance items.
- Build from `dev`, use meaningful commits, and open a PR targeting `dev`.

## Approach

First make the live Compose workflow reliable: reproduce the scoring timeout, bound local model concurrency and timeout behavior, and ensure its outcome is visible to operators. Keep the analyst's evidence threshold; add a real complaint-data path only if collected records support cited gaps. Then make cluster creation, secret setup, image deployment, and Jenkins startup repeatable and verify each step on this machine. Record observed results separately from remaining human and GPU acceptance gates.

## Alternatives considered

- Lower the gap evidence threshold or synthesize complaints: rejected because it would invent support for Discover ideas.
- Increase all timeouts without measuring: rejected because four concurrent model calls can still exceed an arbitrary limit.
- Require the fine-tuned model before any runtime test: deferred; the available Ollama base model can validate the integration path, while the trained release remains a separate brief requirement.

## Acceptance

The local Validate workflow returns six cited scores or a specific, bounded abstention reason; Discover returns ranked validated ideas only when genuine gap evidence exists; the cluster has Ready pods and a passing ingress smoke test; Jenkins can execute a commit-SHA pipeline against it. Missing human labels, model training, and signed report evidence remain explicit blockers to final course sign-off.
