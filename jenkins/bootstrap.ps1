$ErrorActionPreference = 'Stop'

if ((kubectl config current-context).Trim() -ne 'k3d-idea-validator') {
    throw 'Refusing to configure Jenkins for a non-lab Kubernetes context.'
}
$cluster = kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
if ($LASTEXITCODE -ne 0 -or $cluster -notmatch '^https://127\.0\.0\.1:[0-9]+$') {
    throw 'Expected a local k3d API endpoint.'
}
$port = ([uri]$cluster).Port
$config = (k3d kubeconfig get idea-validator) -join "`n"
if ($LASTEXITCODE -ne 0) { throw 'Could not export the local k3d kubeconfig.' }
$config = $config -replace 'server: https://[^\s]+', "server: https://host.docker.internal:$port`n    tls-server-name: 127.0.0.1"
$temporary = Join-Path $env:TEMP "gonogo-jenkins-kubeconfig-$PID"
try {
    [System.IO.File]::WriteAllText($temporary, $config, [System.Text.UTF8Encoding]::new($false))
    docker exec jenkins mkdir -p /var/jenkins_home/init.groovy.d
    if ($LASTEXITCODE -ne 0) { throw 'Jenkins container is unavailable.' }
    docker cp $temporary jenkins:/var/jenkins_home/bootstrap-kubeconfig
    if ($LASTEXITCODE -ne 0) { throw 'Could not copy kubeconfig to Jenkins.' }
    docker exec jenkins kubectl --kubeconfig /var/jenkins_home/bootstrap-kubeconfig get nodes
    if ($LASTEXITCODE -ne 0) { throw 'Jenkins cannot reach the k3d API with verified TLS.' }
    docker cp .\jenkins\bootstrap.groovy jenkins:/var/jenkins_home/init.groovy.d/bootstrap.groovy
    if ($LASTEXITCODE -ne 0) { throw 'Could not copy Jenkins bootstrap script.' }
    docker restart jenkins | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Jenkins restart failed.' }
    Write-Host 'Jenkins is restarting. The admin password remains in the container initialAdminPassword file.'
    Write-Host 'Configured job: go-no-go-dev (SCM branch dev), credential: kubeconfig.'
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
}
