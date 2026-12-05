param(
    [string]$Python = ""
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$edgeCandidates = @(
    'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    'C:\Program Files\Microsoft\Edge\Application\msedge.exe'
)
$edge = $edgeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $edge) { throw 'Microsoft Edge is required to export the core report PDF.' }

if (-not $Python) {
    $venv = Join-Path $projectRoot '.venv312\Scripts\python.exe'
    $Python = if (Test-Path -LiteralPath $venv) { $venv } else { 'python' }
}

$source = Join-Path $projectRoot 'docs\Submission_Report_Draft.html'
$core = Join-Path $projectRoot 'docs\Submission_Report_Draft.pdf'
$profile = Join-Path $env:TEMP "gonogo-report-render-$PID"
$uri = ([System.Uri]::new($source)).AbsoluteUri
try {
    $render = Start-Process -FilePath $edge -ArgumentList @(
        '--headless=new', '--disable-gpu', '--no-first-run', '--no-pdf-header-footer',
        "--user-data-dir=$profile", "--print-to-pdf=$core", $uri
    ) -Wait -WindowStyle Hidden -PassThru
    if ($render.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $core)) {
        throw 'Edge could not export the core report PDF.'
    }

    Push-Location $projectRoot
    try {
        & $Python scripts/build_submission_evidence_pdf.py
        if ($LASTEXITCODE -ne 0) { throw 'The evidence appendix build failed.' }
    } finally {
        Pop-Location
    }
} finally {
    $tempRoot = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\')
    $profilePath = [System.IO.Path]::GetFullPath($profile)
    if (-not $profilePath.StartsWith($tempRoot + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove a browser profile outside the temp directory: $profilePath"
    }
    if (Test-Path -LiteralPath $profilePath) {
        Remove-Item -LiteralPath $profilePath -Recurse -Force
    }
}
