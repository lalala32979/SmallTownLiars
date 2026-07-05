# Start Small Town Liars: stop old instances, then launch Django + Reverie + browser.
param(
    [string]$Root = ""
)

$ErrorActionPreference = "Stop"

function Resolve-ProjectRoot([string]$MaybeRoot) {
    if ($MaybeRoot) {
        $clean = $MaybeRoot.Trim().Trim('"').TrimEnd('\', '/')
        if ($clean -and (Test-Path -LiteralPath $clean)) {
            return (Resolve-Path -LiteralPath $clean).Path
        }
    }
    return (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

$Root = Resolve-ProjectRoot -MaybeRoot $Root

$Python = Join-Path $Root "venv\Scripts\python.exe"
$DjangoDir = Join-Path $Root "environment\frontend_server"
$ReverieDir = Join-Path $Root "reverie\backend_server"
$RunStatePath = Join-Path $Root ".stl_run.json"
$StopScript = Join-Path $Root "scripts\stop_all.ps1"

function Write-StartMsg([string]$Msg) {
    Write-Host $Msg
}

function Test-PortListening([int]$Port) {
    $listen = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listen) { return $true }
    $netstat = & netstat.exe -ano | Select-String ":$Port\s" | Select-String "LISTENING"
    return [bool]$netstat
}

function Wait-PortFree {
    param(
        [int]$Port,
        [int]$TimeoutSec = 15
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-PortListening -Port $Port)) {
            return $true
        }
        Start-Sleep -Milliseconds 400
    }
    return -not (Test-PortListening -Port $Port)
}

if (-not (Test-Path -LiteralPath $Python)) {
    Write-StartMsg "[ERROR] venv not found: $Python"
    Write-StartMsg "Run: python -m venv venv; venv\Scripts\pip install -r requirements.txt"
    exit 1
}

Write-StartMsg "========================================"
Write-StartMsg "  Small Town Liars - Live Simulator"
Write-StartMsg "  Django + Reverie + Browser"
Write-StartMsg "========================================"
Write-StartMsg ""

$excludePids = @($PID)
try {
    $self = Get-CimInstance Win32_Process -Filter "ProcessId=$PID" -ErrorAction SilentlyContinue
    if ($self -and $self.ParentProcessId -gt 0) {
        $excludePids += [int]$self.ParentProcessId
    }
} catch {
    # ignore
}

Write-StartMsg "[STOP] Closing previous STL windows and processes..."
& $StopScript -Root $Root -ExcludePids $excludePids
Start-Sleep -Seconds 2

if (-not (Wait-PortFree -Port 8000)) {
    Write-StartMsg "[WARN] Port 8000 still busy; trying one more stop pass..."
    & $StopScript -Root $Root -ExcludePids $excludePids
    Start-Sleep -Seconds 2
    if (-not (Wait-PortFree -Port 8000)) {
        Write-StartMsg "[ERROR] Port 8000 is still in use. Close the blocking process and retry."
        exit 1
    }
}

Write-StartMsg ""
Write-StartMsg "[START] Launching Django and Reverie..."

$djangoCmd = "title STL-Django & cd /d `"$DjangoDir`" & `"$Python`" manage.py runserver"
$djangoProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList @("/k", $djangoCmd) `
    -WorkingDirectory $DjangoDir `
    -PassThru `
    -WindowStyle Normal

Write-StartMsg "[START] Django window PID $($djangoProc.Id); waiting for server..."
Start-Sleep -Seconds 4

$reverieCmd = "title STL-Reverie & cd /d `"$ReverieDir`" & `"$Python`" reverie.py"
$reverieProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList @("/k", $reverieCmd) `
    -WorkingDirectory $ReverieDir `
    -PassThru `
    -WindowStyle Normal

Write-StartMsg "[START] Reverie window PID $($reverieProc.Id)"

@{
    django_cmd_pid  = $djangoProc.Id
    reverie_cmd_pid = $reverieProc.Id
    root            = $Root
    started_at      = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $RunStatePath -Encoding UTF8

Start-Sleep -Seconds 2
Write-StartMsg "[START] Opening browser..."
Start-Process "http://localhost:8000/simulator/"

Write-StartMsg ""
Write-StartMsg "Browser: http://localhost:8000/simulator/  (launcher — NPC count + BYOK)"
Write-StartMsg "         http://localhost:8000/simulator/?mode=detective  (detective)"
Write-StartMsg ""
Write-StartMsg "Keep STL-Django and STL-Reverie windows open while playing."
Write-StartMsg "Re-run start.bat to restart (old windows are closed automatically)."
Write-StartMsg "To stop only: double-click stop_all.bat"
