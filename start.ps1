[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Write-GhostLog([string]$Source, [object]$Message) {
  $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'
  Write-Host "$timestamp [$Source] $Message"
}

function Require-Command([string]$Name, [string]$InstallHint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "$Name is required. $InstallHint" }
}

function Receive-GhostJob($Job, [string]$Source) {
  if ($null -eq $Job) { return }
  Receive-Job -Job $Job -ErrorAction SilentlyContinue | ForEach-Object { Write-GhostLog $Source $_ }
}

function Test-GhostHttp([string]$Url) {
  try { return (Invoke-WebRequest -UseBasicParsing $Url -TimeoutSec 2).StatusCode -eq 200 } catch { return $false }
}

function Wait-GhostHttp([string]$Url, $Backend, $Frontend, [int]$Seconds = 45) {
  $deadline = (Get-Date).AddSeconds($Seconds)
  while ((Get-Date) -lt $deadline) {
    Receive-GhostJob $Backend 'BACKEND'
    Receive-GhostJob $Frontend 'FRONTEND'
    if (Test-GhostHttp $Url) { return }
    Start-Sleep -Milliseconds 250
  }
  throw "Timed out waiting for $Url"
}

Require-Command python 'Install Python 3.12 or later and restart Ghost.'
Require-Command node 'Install Node.js 18 or later and restart Ghost.'
Require-Command ollama 'Install Ollama, run ollama pull llama3.2, then restart Ghost.'

$models = (& ollama list 2>$null | Out-String)
if ($models -notmatch 'llama3\.2') { throw 'Ollama model llama3.2 is missing. Run: ollama pull llama3.2  Then restart Ghost.' }
Write-GhostLog 'OLLAMA' 'Connected. Using local model llama3.2 for factual evidence narration; routing remains deterministic.'

if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -q -e '.[dev]'
if (-not (Test-Path 'frontend\node_modules')) { Push-Location frontend; npm install; Pop-Location }

$backend = Start-Job -Name 'GhostBackend' -ScriptBlock {
  param($ProjectRoot)
  Set-Location $ProjectRoot
  & .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --log-level info 2>&1
} -ArgumentList $root

if (Test-GhostHttp 'http://127.0.0.1:3000') {
  $frontend = $null
  Write-GhostLog 'FRONTEND' 'A healthy frontend is already listening on port 3000; reusing it.'
} else {
  $frontend = Start-Job -Name 'GhostFrontend' -ScriptBlock {
    param($ProjectRoot)
    Set-Location (Join-Path $ProjectRoot 'frontend')
    & npm.cmd run dev -- --hostname 127.0.0.1 --port 3000 2>&1
  } -ArgumentList $root
}

try {
  Wait-GhostHttp 'http://127.0.0.1:8000/api/v1/health' $backend $frontend
  Wait-GhostHttp 'http://127.0.0.1:3000' $backend $frontend
  Start-Process 'http://127.0.0.1:3000'
  Write-GhostLog 'GHOST' 'Ready. Press Ctrl+C to stop both services.'
  Write-GhostLog 'GHOST' 'Mission Control: http://127.0.0.1:3000 | Swagger: http://127.0.0.1:8000/docs | Health: http://127.0.0.1:8000/health'
  while ($true) {
    Receive-GhostJob $backend 'BACKEND'
    Receive-GhostJob $frontend 'FRONTEND'
    if ($backend.State -in @('Failed', 'Stopped', 'Completed')) { throw "Backend job ended: $($backend.State)" }
    if ($null -ne $frontend -and $frontend.State -in @('Failed', 'Stopped', 'Completed')) { throw "Frontend job ended: $($frontend.State)" }
    Start-Sleep -Milliseconds 150
  }
}
finally {
  Write-GhostLog 'GHOST' 'Stopping local services…'
  $jobs = @($backend, $frontend | Where-Object { $null -ne $_ })
  Stop-Job -Job $jobs -ErrorAction SilentlyContinue
  Remove-Job -Job $jobs -Force -ErrorAction SilentlyContinue
}
