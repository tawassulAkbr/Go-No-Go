param(
    [string]$Namespace = 'idea-validator',
    [string]$K3dNode = 'k3d-idea-validator-server-0'
)

$ErrorActionPreference = 'Stop'
$envPath = Join-Path (Split-Path -Parent $PSScriptRoot) '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    throw 'A local .env file is required; no credentials are committed to Git.'
}

$wanted = @(
    'OPENAI_API_KEY', 'XAI_API_KEY',
    'OPENAI_INPUT_USD_PER_MILLION', 'OPENAI_OUTPUT_USD_PER_MILLION',
    'XAI_INPUT_USD_PER_MILLION', 'XAI_OUTPUT_USD_PER_MILLION'
)
$values = @{}
foreach ($line in Get-Content -LiteralPath $envPath) {
    if ($line -notmatch '^([A-Z0-9_]+)=(.*)$') { continue }
    $name = $Matches[1]
    if ($name -notin $wanted) { continue }
    $value = $Matches[2].Trim()
    if ($value.Length -ge 2 -and (
        ($value.StartsWith('"') -and $value.EndsWith('"')) -or
        ($value.StartsWith("'") -and $value.EndsWith("'"))
    )) {
        $value = $value.Substring(1, $value.Length - 2)
    }
    if ($value) { $values[$name] = $value }
}

$providers = @('OPENAI', 'XAI') | Where-Object { $values.ContainsKey("${_}_API_KEY") }
if (-not $providers) { throw 'No hosted model API key was found in the local .env.' }
foreach ($provider in $providers) {
    foreach ($side in @('INPUT', 'OUTPUT')) {
        $name = "${provider}_${side}_USD_PER_MILLION"
        $price = 0.0
        if (-not $values.ContainsKey($name) -or -not [double]::TryParse(
            $values[$name], [Globalization.NumberStyles]::Float,
            [Globalization.CultureInfo]::InvariantCulture, [ref]$price
        ) -or $price -lt 0) {
            throw "Missing or invalid pricing for $name."
        }
    }
}

function Sync-Secret([string]$name, [string[]]$keys) {
    $encoded = @{}
    foreach ($key in $keys) {
        $encoded[$key] = [Convert]::ToBase64String(
            [Text.Encoding]::UTF8.GetBytes($values[$key])
        )
    }
    $manifest = @{
        apiVersion = 'v1'
        kind = 'Secret'
        metadata = @{ name = $name; namespace = $Namespace }
        type = 'Opaque'
        data = $encoded
    } | ConvertTo-Json -Depth 5 -Compress
    $manifest | docker exec -i $K3dNode kubectl apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not sync $name." }
}

Sync-Secret 'api-keys' @($providers | ForEach-Object { "${_}_API_KEY" })
Sync-Secret 'llm-pricing' @($providers | ForEach-Object {
    "${_}_INPUT_USD_PER_MILLION"
    "${_}_OUTPUT_USD_PER_MILLION"
})
Write-Host 'M5 hosted-model Secrets are present; restart the tools Deployment to load them.'
