param(
    [string]$Member = 'Tawassul',
    [string]$OutputPath = 'docs/evidence/phase0-5/workstation-tawassul.md'
)

$ErrorActionPreference = 'Continue'
$checker = Join-Path $PSScriptRoot 'check_env.ps1'
$checkOutput = @(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $checker 2>&1 | ForEach-Object { $_.ToString().TrimEnd() })
$checkExit = $LASTEXITCODE
$dockerOutput = @(& docker run --rm hello-world 2>&1 | ForEach-Object { $_.ToString().TrimEnd() })
$dockerExit = $LASTEXITCODE
$drive = [IO.DriveInfo]::new((Get-Location).Path.Substring(0, 1))
$freeGb = [math]::Round($drive.AvailableFreeSpace / 1GB, 1)
$destination = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $OutputPath))
$directory = Split-Path -Parent $destination
New-Item -ItemType Directory -Path $directory -Force | Out-Null

$lines = @(
    "# Phase 0 workstation evidence - $Member",
    '',
    "Captured: $(Get-Date -Format o)",
    "Repository drive free space: $freeGb GB",
    "Checker exit code: $checkExit",
    "Docker hello-world exit code: $dockerExit",
    '',
    '## Environment checker',
    '```text'
) + $checkOutput + @('```', '', '## Docker hello-world', '```text') + $dockerOutput + @('```')
[IO.File]::WriteAllLines($destination, [string[]]$lines, [Text.UTF8Encoding]::new($false))
Write-Output "Evidence written to $destination"
if ($checkExit -ne 0 -or $dockerExit -ne 0) { exit 1 }
