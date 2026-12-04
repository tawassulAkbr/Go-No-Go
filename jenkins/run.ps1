$ErrorActionPreference = 'Stop'

$network = 'k3d-idea-validator'
$container = 'jenkins'

$networks = docker network ls --format '{{.Name}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker is not available.' }
if ($networks -notcontains $network) {
    throw "Docker network '$network' was not found. Create the k3d cluster first."
}

$existing = docker container ls -a --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) { throw 'Could not list Docker containers.' }
if ($existing -contains $container) {
    throw "Container '$container' already exists. Inspect it with 'docker ps -a' before replacing it."
}

docker build -t idea-jenkins .\jenkins
if ($LASTEXITCODE -ne 0) { throw 'Jenkins image build failed.' }

docker run -d --name $container --restart unless-stopped --user root `
    --network $network `
    -p 8081:8080 -p 50000:50000 `
    -v jenkins_home:/var/jenkins_home `
    -v /var/run/docker.sock:/var/run/docker.sock `
    idea-jenkins
if ($LASTEXITCODE -ne 0) { throw 'Jenkins container failed to start.' }

Write-Host 'Wait for Jenkins to finish starting, then get its initial password with:'
Write-Host '  docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword'
Write-Host 'Open http://localhost:8081 and install the suggested plugins plus Pipeline, Git, Credentials Binding, and Timestamper.'
