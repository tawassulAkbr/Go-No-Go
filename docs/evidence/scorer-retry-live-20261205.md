# Live scorer retry check — 5 December 2026

The source fix `b0211f4` adds a corrective prompt to the second local model
attempt after a schema or evidence-validation error. The existing scorer image
was rebuilt and pushed as `localhost:5001/scorer:3c632f9` (registry digest
`sha256:5d537bd8ff1cddfe8e86e0a1dcacced609c4b35a86df8829aefcd8782ac1d5b7`).
The local Kubernetes `scorer` Deployment was updated to
`k3d-idea-registry:5001/scorer:3c632f9` and rolled out successfully. All 14
application Deployments and three data StatefulSets were Ready after rollout.

A new authenticated Validate attempt for an offline-queue library started as
run `9e4f0355-d7bf-4c40-b3ea-fb45c856c7ae`. It accepted a clarification,
retrieved 11 records, and reached `CARD`. The final verdict was
`INSUFFICIENT_EVIDENCE`: six score slots were present and **zero were
supported**. Scorer logs showed local `ValueError` responses followed by
HTTP 503 fallback failures in all four scoring groups. M5 `/llm/ready`
reported only the local Ollama provider ready; a hosted fallback was not
available to rescue those failures.
After the heavy run, all 14 application Deployments and three data StatefulSets
still reported Ready. This establishes recovery/readiness, not scoring quality.
The three k3d containers started for this check were then stopped; readiness
above is a point-in-time observation.

The corrective retry is implemented, tested (12 focused scorer tests and 301
CI-equivalent Python tests passed), and deployed locally, but this run did not
pass the brief's six-supported-score criterion. It also does not establish a
fine-tuned model result; the deployed scorer still uses the local base model.

One separate local-model diagnostic used the run's four demand citations. The
raw response assigned demand a score of 5 with confidence 1.0 and inferred a
paid, urgent need and spending evidence instead of copying a cited source
sentence. That output fails the existing exact-quote gate. The guard is working
as intended; accepting this response would turn an unsupported inference into
submission evidence. A reviewed training set or a genuinely available stronger
model is needed to test whether six supported scores are achievable.
