param(
    [string]$BrowserPath = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'project-report.html')).Path
$output = Join-Path $PSScriptRoot 'project-report.pdf'
$tempPath = Join-Path ([IO.Path]::GetTempPath()) ('gonogo-report-' + [Guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $tempPath
$profile = Join-Path $tempPath 'profile'
$rendered = Join-Path $tempPath 'report.pdf'
$arguments = @(
    '--headless', '--disable-gpu', '--no-pdf-header-footer',
    ('--user-data-dir="' + $profile + '"'),
    ('--print-to-pdf="' + $rendered + '"'),
    ('"' + ([Uri]::new($source)).AbsoluteUri + '"')
)
$process = Start-Process -FilePath $BrowserPath -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
if ($process.ExitCode -ne 0 -or !(Test-Path -LiteralPath $rendered -PathType Leaf)) {
    throw "Browser failed to export the report. Inspect $tempPath."
}
Copy-Item -LiteralPath $rendered -Destination $output -Force
Write-Output "Exported $output"
