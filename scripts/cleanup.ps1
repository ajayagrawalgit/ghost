<#
.SYNOPSIS
    Remove generated cruft that should never be pushed to GitHub.

.DESCRIPTION
    By default clears Python/tooling caches and build artifacts.
    Pass -Deep to ALSO remove the regenerable heavyweights: virtualenvs
    (.venv / .venv2 / venv) and frontend/node_modules.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\cleanup.ps1
    powershell -ExecutionPolicy Bypass -File scripts\cleanup.ps1 -Deep
#>
param(
    [switch]$Deep
)

$ErrorActionPreference = "Stop"

# Always operate from the repo root, no matter where this is called from.
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = (Resolve-Path (Join-Path $ScriptDir "..")).Path
Set-Location $Root

Write-Host "Cleaning repo at: $Root"

$CacheDirs = @(
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".ipynb_checkpoints",
    ".next",
    ".turbo"
)

$CacheFilePatterns = @(
    "*.pyc",
    "*.pyo",
    "*.pyd",
    "*.egg-info",
    "*.tsbuildinfo",
    ".DS_Store",
    ".coverage",
    "coverage.xml",
    ".dmypy.json",
    "dmypy.json"
)

$removed = 0

function Remove-Item-Logged($path) {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "  removed $path"
        $script:removed++
    }
}

Write-Host "-> caches and build artifacts"

# Directories by name (skip the .git folder).
foreach ($name in $CacheDirs) {
    Get-ChildItem -Path $Root -Recurse -Directory -Force -Filter $name -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\\.git\\" } |
        ForEach-Object { Remove-Item-Logged $_.FullName }
}

# Files / dir patterns by pattern (egg-info matches directories too).
foreach ($pat in $CacheFilePatterns) {
    Get-ChildItem -Path $Root -Recurse -Force -Filter $pat -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\\.git\\" } |
        ForEach-Object { Remove-Item-Logged $_.FullName }
}

if ($Deep) {
    Write-Host "-> deep clean: virtualenvs and node_modules"
    foreach ($d in @(".venv", ".venv2", "venv", "env")) {
        Remove-Item-Logged (Join-Path $Root $d)
    }
    Get-ChildItem -Path $Root -Recurse -Directory -Force -Filter "node_modules" -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\\.git\\" } |
        ForEach-Object { Remove-Item-Logged $_.FullName }
}

Write-Host "Done. Removed $removed item(s)."
if (-not $Deep) {
    Write-Host "Tip: run with -Deep to also remove .venv* and node_modules."
}
