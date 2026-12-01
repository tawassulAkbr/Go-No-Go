# Jenkins delivery lab

This container is a Windows/Docker Desktop lab helper. Jenkins runs as root so its Docker CLI can use the mounted host Docker socket. Anyone with Jenkins access can therefore control the host Docker daemon; keep this container local to the lab and do not expose its ports publicly.

## Start Jenkins

From the repository root in PowerShell, after creating the `idea-validator` k3d cluster:

```powershell
.\jenkins\run.ps1
docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

Open `http://localhost:8081`, install suggested plugins, then add **Pipeline**, **Git**, **Credentials Binding**, and **Timestamper** if they were not installed. The Docker daemon remains on the host; the container only provides the CLI.

For the local k3d lab, after those plugins are installed, run `./jenkins/bootstrap.ps1` from PowerShell at the repository root. It tests the exported kubeconfig from inside the Jenkins container with TLS verification, imports it as a secret-file credential, configures an `admin` login using Jenkins' existing initial password, and creates the `go-no-go-dev` Pipeline job from the `dev` branch. The temporary kubeconfig is removed after import. Restart the container once the script reports success; the script does this automatically. This bootstrap is local lab setup and does not replace a reviewed production Jenkins configuration.

## Credentials and Pipeline job

1. Export the kubeconfig in PowerShell as UTF-8 without a BOM (see `docs/Phases/P10_delivery_and_hardening.md`), set its server endpoint to `https://k3d-idea-validator-serverlb:6443`, and add it as a Jenkins **Secret file** credential with ID `kubeconfig`. Keep certificate verification enabled; use the lab-only insecure TLS workaround from the phase guide only if the local k3d certificate cannot be made valid.
2. Create a Jenkins **Username with password** credential with ID `github` for repository checkout. Do not put tokens in `Jenkinsfile`, command arguments, or this repository.
3. The local bootstrap creates a Pipeline job configured as **Pipeline script from SCM**, Git repository URL for Go-No-Go, branch `dev`, and script path `Jenkinsfile`. If the repository is private, add a scoped Git credential and attach it to the job before building.
4. Polling is configured in the Jenkinsfile. The default `SMOKE_BASE_URL` is `http://host.docker.internal:18080`, matching the local k3d ingress port. Change it if your cluster uses another host port.

The pipeline builds and pushes commit-SHA images for ordinary SCM/manual runs, deploys them, smoke-tests the deployment, and attempts a rollout undo after a post-deploy failure. Timer-triggered runs skip build, push, and deploy, then evaluate the last successfully deployed image. The evaluation requires reviewed `eval-labels` and `eval-baseline` ConfigMaps.

## Evidence still requires the team cluster

Save one successful pipeline screenshot and one failed Smoke-stage screenshot from an isolated demo branch, then save a successful run after restoring the script. Record the Jenkins build number, checked-out SHA, stage results, cluster context, and rollback result in `docs/evidence/phase10/README.md`. Do not deliberately break the integration branch or use production credentials for the failure demo.
