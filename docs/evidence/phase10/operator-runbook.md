# Phase 10 lab run order

This operator checklist supplements the [evidence ledger](README.md). It describes what to verify and record; it does not claim that a Jenkins or Kubernetes run has already occurred.

## 1. Prepare the lab

Confirm Docker Desktop, k3d, kubectl, and the project prerequisites are ready before starting Jenkins. Keep this guide beside the Phase 10 evidence ledger.

## 2. Verify the active cluster

Run `kubectl config current-context` and proceed only when it prints `k3d-idea-validator`. Record the context with each deployment or policy observation.

## 3. Keep registry endpoints distinct

Use `localhost:5001` from the host Docker daemon for image pushes. Use `k3d-idea-registry:5001` in Kubernetes manifests so k3d nodes can resolve the registry.

## 4. Start Jenkins once

Run `jenkins/run.ps1` from the repository root. If the named container already exists, inspect it instead of deleting its Jenkins home volume.

## 5. Finish Jenkins first boot

Read the initial password from the running container, complete the setup wizard, and verify the Pipeline, Git, Credentials Binding, and Timestamper plugins.

## 6. Store credentials safely

Add `kubeconfig` as a Jenkins Secret file and repository access as the `github` credential. Never put either credential value in a Jenkinsfile, command line, or evidence screenshot.

## 7. Configure the pipeline job

Use Pipeline script from SCM, point it to this repository and `Jenkinsfile`, and confirm the job checks out the intended source branch before enabling automatic triggers.

## 8. Check scheduled runs

The two-minute SCM poll handles source changes. A timer-triggered build is reserved for nightly evaluation and skips image build, push, and deployment.

## 9. Choose a reachable smoke URL

Set `SMOKE_BASE_URL` to an address reachable from inside the Jenkins container. `localhost` refers to Jenkins itself; use the documented host alias or the lab ingress address.

## 10. Read build tags consistently

The pipeline tags images with the checked-out seven-character commit SHA. Record that SHA with the build number so the deployed image can be traced to source.

## 11. Wait for rollout completion

A successful `kubectl apply` is not sufficient evidence. Capture the deployment and stateful-set rollout results before judging the deploy stage.

## 12. Mark only smoke-tested releases

`delivery-state` is written after the Smoke stage passes and all expected deployments report the current SHA. A deployment alone does not make a release green.

## 13. Understand rollback scope

Rollback inspects current Deployment images and undoes only workloads still using the failed tag. Review its output and rollout status; do not treat the attempted command as proof of recovery.

## 14. Supply reviewed evaluation data

Create `eval-labels` with the reviewed `labelled.jsonl` key and `eval-baseline` with `baseline.json`. Keep the actual source data under the project’s review and privacy rules.

## 15. Inspect a nightly result

Record the timer build number, selected last-green SHA, evaluator output, and baseline comparison. A missing or empty ConfigMap input is an intentional failure.

## 16. Capture resource samples

Run `scripts/measure_resources.ps1` while the described workload is active. Keep raw samples and calculate typical and peak values from observations rather than copying manifest requests.

## 17. Run the load profile

Set `BASE_URL`, `VUS`, and `DURATION` for the lab target. The setup creates disposable accounts; note that cleanup policy before repeating a long series.

## 18. Verify autoscaling evidence

Capture the gateway HPA before and during load, plus the final replica count and load summary. Record the active context and workload parameters.

## 19. Verify egress policy evidence

Run the network policy verifier in the k3d context. Record the ordinary pod denial and M5 tool-layer success; a manifest alone does not prove CNI enforcement.

## 20. Name evidence artifacts

Use filenames that include the date, branch, short SHA, and requirement (for example `2026-11-30-phase10-<sha>-jenkins-green.png`). Redact all secrets before saving.

## 21. Close the lab cleanly

After saving evidence, inspect `docker system df` and stop the k3d cluster when idle. Keep the Jenkins home volume only if the team still needs the local job history.
