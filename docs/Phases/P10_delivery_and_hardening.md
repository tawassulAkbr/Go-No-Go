# P10. Delivery and hardening: **Member 1** (M14 part 2, M5 NetworkPolicy)

> **Owner:** Member 1  
> Part of the CS4032 *Idea Generator with Go / No-Go* project. [Rules](../rule.md) · [Checklist](../project_completion.md) · [Project index](../../README.md)


**Goal:** Jenkins delivers merged code to the cluster safely; the cluster is locked down and measured. **[B][G §8–9]**
**Depends on:** P2 (cluster, scripts), real services from P4–P7. **Done when:** a merge to `main` is built, pushed, deployed and smoke-tested by Jenkins; a nightly evaluation run exists; NetworkPolicy test, autoscaler, rollout and **rollback** are demonstrated.

### 10A. Jenkins in Docker on Windows
1. **Image** `jenkins/Dockerfile` (CLI tools inside, daemon from the host):
   ```dockerfile
   FROM jenkins/jenkins:lts-jdk17
   USER root
   RUN apt-get update && apt-get install -y docker.io curl git && rm -rf /var/lib/apt/lists/*
   RUN curl -fsSLo /usr/local/bin/kubectl https://dl.k8s.io/release/v1.30.0/bin/linux/amd64/kubectl && chmod +x /usr/local/bin/kubectl
   ```
   *(Jenkins runs as root here so it can use the Docker socket: a lab convenience; mention it in the report's limits.)*
2. **Run** (joins the k3d network so it can reach the cluster API):
   ```powershell
   docker build -t idea-jenkins .\jenkins
   docker run -d --name jenkins --restart unless-stopped --user root `
     --network k3d-idea-validator `
     -p 8081:8080 -p 50000:50000 `
     -v jenkins_home:/var/jenkins_home `
     -v /var/run/docker.sock:/var/run/docker.sock `
     idea-jenkins
   docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
   ```
   Open `http://localhost:8081`, finish the wizard, install suggested plugins + **Pipeline**, **Git**, **Credentials Binding**, **Timestamper**. *(If Git Bash rewrites the socket path, use `//var/run/docker.sock`.)*
3. **Kubeconfig as a Jenkins credential [G]:**
   ```powershell
   $kubeconfigPath = Join-Path $PWD 'kubeconfig-jenkins.yaml'
   $kubeconfigText = k3d kubeconfig get idea-validator
   if ($LASTEXITCODE -ne 0) { throw 'Could not export the k3d kubeconfig.' }
   [System.IO.File]::WriteAllText($kubeconfigPath, $kubeconfigText, [System.Text.UTF8Encoding]::new($false))
   kubectl config set-cluster k3d-idea-validator --server=https://k3d-idea-validator-serverlb:6443 --kubeconfig=$kubeconfigPath
   ```
   This writes UTF-8 without a BOM (PowerShell's `>` may write UTF-16). Keep the CA data and TLS verification when possible. If you get a TLS name error, use the insecure-skip workaround only as a lab-only fallback and record it in the report. Upload via *Manage Jenkins → Credentials → Global → Add → Secret file*, ID **`kubeconfig`**. **Delete the local file afterwards; never commit it.**
4. **GitHub access:** the P2 Jenkins Pipeline job (*Pipeline script from SCM*, repo URL, branch `main`, script path `Jenkinsfile`) and credentials should already exist for the early smoke run. Verify its GitHub token credential (*Username with password*, ID `github`) and update the job as needed for the full delivery pipeline.
5. **Trigger:** webhooks can't reach a laptop → **SCM polling** `H/2 * * * *`, or a tunnel (`ngrok http 8081`) if you prefer webhooks [G]. **Nightly eval:** `cron('H 2 * * *')`.

### 10B. Extend the P2 `Jenkinsfile` (guide's example)
```groovy
pipeline {
  agent any
  options { timestamps(); skipDefaultCheckout(true) }   // TAG is set after our explicit Checkout stage
  triggers { pollSCM('H/2 * * * *'); cron('H 2 * * *') }
  environment {
    PUSH_REG = "localhost:5001"              // used by the docker daemon on the host
    CLUSTER_REG = "k3d-idea-registry:5001"   // used by the cluster
    NS = "idea-validator"
  }
  stages {
    // Unit tests already ran as required checks in GitHub Actions before merge; Jenkins focuses on delivery.
    stage('Checkout') { steps { checkout scm; script { env.TAG = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim() } } }
    stage('Build')  { when { not { triggeredBy 'TimerTrigger' } } steps { sh './scripts/build_all.sh $TAG' } }               // docker build per service, tagged by SHA
    stage('Push')   { when { not { triggeredBy 'TimerTrigger' } } steps { sh './scripts/push_images.sh $TAG' } }
    stage('Deploy') {
      when { not { triggeredBy 'TimerTrigger' } }
      steps { withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
        sh './scripts/deploy.sh $TAG'          // kubectl set image deploy/<svc> <svc>=$CLUSTER_REG/<svc>:$TAG ; kubectl rollout status
      } }
    }
    stage('Smoke')  { steps { withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) { sh './scripts/smoke_test.sh' } } }
    stage('Eval')   {
      when { triggeredBy 'TimerTrigger' }
      steps { withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
        sh 'kubectl apply -f k8s/eval-job.yaml && ./scripts/check_eval.sh'          // compares with eval/baseline.json
      } }
    }
  }
  post {
    failure {
      withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
        sh './scripts/rollback.sh || true'     // kubectl rollout undo for services changed in this run
      }
      echo 'Pipeline failed, nothing promoted'
    }
  }
}
```
**Stages = the guide's list:** Checkout → Build (tag by SHA) → Push → Deploy → Smoke → (nightly) Eval. A timer (nightly) run skips Build/Push/Deploy and evaluates what is already deployed. **Rule [G]:** a failing stage stops the pipeline, so nothing later (deploy) runs. Make the shell scripts LF (`.gitattributes`), executable (`git update-index --chmod=+x scripts/*.sh`) and have them use `set -euo pipefail`.
**Screenshots:** one **green** and one **failing** Jenkins run (break `smoke_test.sh` on a branch on purpose, then fix).

### 10C. NetworkPolicy: only M5 reaches the internet [B][G §9.3]
`k8s/base/networkpolicy.yaml`:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: default-deny-egress, namespace: idea-validator }
spec: { podSelector: {}, policyTypes: [Egress] }
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: allow-dns-and-internal, namespace: idea-validator }
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress:
  - to: [{ namespaceSelector: { matchLabels: { kubernetes.io/metadata.name: kube-system } } }]
    ports: [{ protocol: UDP, port: 53 }, { protocol: TCP, port: 53 }]
  - to: [{ podSelector: {} }]                       # traffic between our own services
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: allow-internet-m5, namespace: idea-validator }
spec:
  podSelector: { matchLabels: { egress: internet } }   # ONLY the tool-layer pods carry this label
  policyTypes: [Egress]
  egress: [{ to: [{ ipBlock: { cidr: 0.0.0.0/0 } }] }]
```
**Test it (screenshot) [G]:**
```powershell
# 1) a normal pod (no egress=internet label) must FAIL to reach the internet
kubectl run nettest --image=busybox:1.36 --restart=Never --rm -it -n idea-validator -- wget -T 5 -qO- https://example.com
#    expected: timeout / "download timed out"
# 2) the tool layer must SUCCEED
kubectl exec -n idea-validator deploy/tools -- python -c "import urllib.request;print(urllib.request.urlopen('https://example.com',timeout=8).status)"
#    expected: 200
```
If the first command *succeeds*, your CNI is not enforcing policies; check `kubectl config current-context` is the **k3d** cluster (not Docker Desktop's built-in one). Make sure **no other pod** (scouts, agents, scorer) has the `egress: internet` label; they use M5.

### 10D. Kubernetes hardening checklist [G]
- [ ] Every workload: **liveness + readiness probes**, **non-root** (`securityContext.runAsNonRoot: true`), **pinned image tag (SHA)**, **requests and limits**.
- [ ] **Requests/limits from measurements:** `scripts/measure_resources.ps1`:
  ```powershell
  1..60 | ForEach-Object { kubectl top pods -n idea-validator --no-headers | Add-Content data\top.txt ; Start-Sleep 10 }
  ```
  Run it during a realistic workflow (a Discover + several Validate runs), take typical and peak CPU/memory per pod, set requests ≈ typical and limits ≈ 1.5× peak, and put the table in the report.
- [ ] **Autoscaler on the gateway:** `kubectl autoscale deploy gateway --cpu-percent=60 --min=1 --max=4 -n idea-validator` (or an HPA manifest). Load test with `docker run --rm -i grafana/k6 run - < loadtest.js`; capture `kubectl get hpa -w`.
- [ ] **Rolling update:** `strategy: { type: RollingUpdate, rollingUpdate: { maxUnavailable: 0, maxSurge: 1 } }` on stateless deployments.
- [ ] **Rollback demo:** build a deliberately bad image (fails readiness), then
  ```powershell
  kubectl set image deploy/gateway gateway=k3d-idea-registry:5001/gateway:bad1 -n idea-validator
  kubectl rollout status deploy/gateway -n idea-validator --timeout=60s     # stalls/fails
  kubectl rollout undo deploy/gateway -n idea-validator
  kubectl rollout history deploy/gateway -n idea-validator
  ```
  Screenshot the **rollout** (good update) and the **rollback**.
- [ ] ConfigMaps: `verdict-config` (weights, thresholds, floors), `rubric-versions`, `budgets`. Secrets: API keys, DB password (created by `kubectl create secret`, never committed).
- [ ] `docker system df` and `k3d cluster stop` when not working, to save RAM and disk.

### Deployment files added (runtime acceptance pending)

- `k8s/base/gateway-hpa.yaml` adds a 60% CPU target and 1–4 gateway replicas. `k8s/base/evaluation-job.yaml` runs the deterministic M11 evaluation with a hard deadline, no retry loop, resource limits and a baseline regression check.
- The evaluation Job requires reviewed `eval-labels` (`labelled.jsonl`) and `eval-baseline` (`baseline.json`) ConfigMaps. It deliberately fails when either input is missing. Once the team owns the data, create them with `kubectl create configmap eval-labels --from-file=labelled.jsonl=<reviewed-jsonl>` and `kubectl create configmap eval-baseline --from-file=baseline.json=<reviewed-baseline>`.
- `jenkins/Dockerfile` and `jenkins/run.ps1` create the Windows/Docker Desktop Jenkins lab image/container. The pipeline uses host-daemon registry address `PUSH_REG=localhost:5001` for build/push and cluster alias `CLUSTER_REG=k3d-idea-registry:5001` in manifests. The shell scripts keep `REGISTRY` as a backwards-compatible fallback.
- A successful deployment stores its SHA in the `delivery-state` ConfigMap. Nightly runs skip build/push/deploy, require reviewed `eval-labels` and `eval-baseline` ConfigMaps, and run the evaluator image from that last successful deployment. Rollback only undoes deployments currently running the failed SHA and restores the previous release marker.
- Kubernetes includes a `budgets` ConfigMap mounted by tools and orchestrator. Keep `k8s/base/config/budgets.yaml` synchronized with `config/budgets.yaml` when changing run limits. The scorer's Ollama sidecar now has startup, readiness and liveness probes; one-shot Jobs/CronJobs are bounded by their deadlines/restart policies instead of HTTP probes.
- `scripts/verify_network_policy.py`, `scripts/loadtest.js`, and `scripts/measure_resources.ps1` prepare the M5-only egress, gateway HPA, and pod resource measurement demonstrations. Save observed results to [the Phase 10 evidence ledger](../evidence/phase10/README.md); values are intentionally blank until measured on the team's cluster.
- Compose now includes ideation and agentops, and the CI/local build matrix includes the dedicated evaluation image. Do not mark P10 done until the team runs it on its k3d cluster and captures HPA, network-policy, rollout, rollback and green/failing CI/Jenkins evidence. No container or cluster was started for these file changes.
