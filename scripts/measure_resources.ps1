param(
    [ValidateRange(1, 360)][int]$Samples = 60,
    [ValidateRange(1, 600)][int]$IntervalSeconds = 10,
    [string]$Namespace = 'idea-validator',
    [string]$OutputPath = 'data/phase10/top.txt'
)

$ErrorActionPreference = 'Stop'
$context = kubectl config current-context
if ($LASTEXITCODE -ne 0) { throw 'Could not read the active kubectl context.' }
if ($context.Trim() -ne 'k3d-idea-validator') {
    throw "Refusing to measure a non-lab cluster context: $($context.Trim())"
}

$outputDirectory = Split-Path -Parent $OutputPath
if ($outputDirectory) { New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null }
"# Samples=$Samples IntervalSeconds=$IntervalSeconds Namespace=$Namespace" |
    Set-Content -Encoding utf8 -Path $OutputPath

for ($sample = 1; $sample -le $Samples; $sample++) {
    "# sample=$sample timestamp=$([DateTime]::UtcNow.ToString('o'))" |
        Add-Content -Encoding utf8 -Path $OutputPath
    kubectl top pods -n $Namespace --containers --no-headers |
        Add-Content -Encoding utf8 -Path $OutputPath
    if ($LASTEXITCODE -ne 0) { throw 'kubectl top failed; verify Metrics Server is available.' }
    if ($sample -lt $Samples) { Start-Sleep -Seconds $IntervalSeconds }
}

Write-Host "Saved $Samples resource samples to $OutputPath. Run during the realistic Discover/Validate workload and record observed typical and peak values in the Phase 10 report."
