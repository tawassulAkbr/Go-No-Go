$ErrorActionPreference = 'Stop'

$namespace = 'idea-validator'
$envFile = Join-Path $PSScriptRoot '..\.env'
if (-not (Test-Path -LiteralPath $envFile)) {
    throw 'Create a local .env with POSTGRES_PASSWORD before deploying.'
}

kubectl get namespace $namespace *> $null
if ($LASTEXITCODE -ne 0) { throw "Namespace '$namespace' does not exist." }
$existing = kubectl get secret platform-secrets -n $namespace --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect platform-secrets.' }
if ($existing) {
    Write-Host 'platform-secrets already exists; leaving its values unchanged.'
    exit 0
}

$passwordLine = Get-Content -LiteralPath $envFile |
    Where-Object { $_ -match '^POSTGRES_PASSWORD=' } |
    Select-Object -First 1
if (-not $passwordLine) { throw '.env is missing POSTGRES_PASSWORD.' }
$password = $passwordLine.Substring('POSTGRES_PASSWORD='.Length).Trim().Trim('"', "'")
if (-not $password) { throw '.env has an empty POSTGRES_PASSWORD.' }

$jwtBytes = New-Object byte[] 32
$generator = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $generator.GetBytes($jwtBytes)
} finally {
    $generator.Dispose()
}
$jwt = -join ($jwtBytes | ForEach-Object { $_.ToString('x2') })
$temporary = New-TemporaryFile
try {
    [IO.File]::WriteAllText(
        $temporary.FullName,
        "POSTGRES_PASSWORD=$password`nJWT_SECRET=$jwt`n",
        [Text.Encoding]::UTF8
    )
    kubectl create secret generic platform-secrets -n $namespace --from-env-file=$($temporary.FullName)
    if ($LASTEXITCODE -ne 0) { throw 'Could not create platform-secrets.' }
} finally {
    Remove-Item -LiteralPath $temporary.FullName -ErrorAction SilentlyContinue
}
