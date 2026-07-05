# Stop all Small Town Liars dev processes (Django :8000 + Reverie + launcher windows).
# Pattern: saved PIDs -> window title -> cmd hosts -> TCP port -> python command line.
param(
    [string]$Root = "",
    [int[]]$Ports = @(8000),
    [int[]]$ExcludePids = @()
)

$ErrorActionPreference = "SilentlyContinue"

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
$RootLower = $Root.ToLowerInvariant()
$RunStatePath = Join-Path $Root ".stl_run.json"

function Write-StopMsg([string]$Msg) {
    Write-Host $Msg
}

function Test-ExcludedPid([int]$ProcessId) {
    return ($ProcessId -gt 0) -and ($ExcludePids -contains $ProcessId)
}

function Stop-ProcessTree {
    param([int]$ProcessId)
    if ($ProcessId -le 0 -or (Test-ExcludedPid -ProcessId $ProcessId)) { return }
    & taskkill.exe /PID $ProcessId /F /T 2>$null | Out-Null
}

function Stop-FromRunState {
    param([string]$StatePath)
    if (-not (Test-Path $StatePath)) { return }
    try {
        $state = Get-Content $StatePath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($key in @("django_cmd_pid", "reverie_cmd_pid")) {
            $pidVal = [int]$state.$key
            if ($pidVal -gt 0) {
                Write-StopMsg "[STOP] Saved $key PID $pidVal"
                Stop-ProcessTree -ProcessId $pidVal
            }
        }
    } catch {
        # ignore corrupt state file
    }
}

function Stop-ByWindowTitle {
    $patterns = @("STL-Django", "STL-Reverie", "STL-Launcher", "Small Town Liars")
    Get-Process -ErrorAction SilentlyContinue |
        Where-Object {
            $title = $_.MainWindowTitle
            if (-not $title) { return $false }
            foreach ($pat in $patterns) {
                if ($title -like "*$pat*") { return $true }
            }
            return $false
        } |
        ForEach-Object {
            if (Test-ExcludedPid -ProcessId $_.Id) { return }
            Write-StopMsg "[STOP] Window '$($_.MainWindowTitle)' PID $($_.Id)"
            Stop-ProcessTree -ProcessId $_.Id
        }

    foreach ($title in $patterns) {
        & taskkill.exe /FI "WINDOWTITLE eq $title" /F /T 2>$null | Out-Null
        & taskkill.exe /FI "WINDOWTITLE eq ${title}*" /F /T 2>$null | Out-Null
    }
}

function Stop-ByPort {
    param([int]$Port)
    $killed = @{}
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            $pid = [int]$c.OwningProcess
            if ($pid -gt 0 -and -not $killed.ContainsKey($pid)) {
                $killed[$pid] = $true
                Write-StopMsg "[STOP] Port $Port listener PID $pid"
                Stop-ProcessTree -ProcessId $pid
            }
        }
    } catch {
        # Fallback below
    }
    if ($killed.Count -eq 0) {
        $lines = & netstat.exe -ano | Select-String ":$Port\s" | Select-String "LISTENING"
        foreach ($line in $lines) {
            $parts = ($line -split '\s+') | Where-Object { $_ -ne "" }
            $pid = [int]$parts[-1]
            if ($pid -gt 0 -and -not $killed.ContainsKey($pid)) {
                $killed[$pid] = $true
                Write-StopMsg "[STOP] Port $Port listener PID $pid (netstat)"
                Stop-ProcessTree -ProcessId $pid
            }
        }
    }
}

function Stop-ByCommandLine {
    param([string]$ProjectRoot)
    $norm = $ProjectRoot.ToLowerInvariant()
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            $_.CommandLine -and
            $_.CommandLine.ToLowerInvariant().Contains($norm) -and (
                $_.CommandLine -match 'reverie\\backend_server\\reverie\.py' -or
                ($_.CommandLine -match 'manage\.py' -and $_.CommandLine -match 'runserver') -or
                $_.CommandLine -match 'start\.bat' -or
                $_.CommandLine -match 'start_all\.ps1'
            )
        } |
        ForEach-Object {
            if (Test-ExcludedPid -ProcessId $_.ProcessId) { return }
            Write-StopMsg "[STOP] $($_.Name) PID $($_.ProcessId)"
            Stop-ProcessTree -ProcessId $_.ProcessId
        }
}

function Stop-StlCmdHosts {
    Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" -ErrorAction SilentlyContinue |
        Where-Object {
            $_.CommandLine -and (
                $_.CommandLine -match 'STL-Django' -or
                $_.CommandLine -match 'STL-Reverie' -or
                $_.CommandLine -match 'STL-Launcher' -or
                (
                    $_.CommandLine.ToLowerInvariant().Contains($RootLower) -and
                    (
                        $_.CommandLine -match 'reverie\.py' -or
                        ($_.CommandLine -match 'manage\.py' -and $_.CommandLine -match 'runserver')
                    )
                )
            )
        } |
        ForEach-Object {
            if (Test-ExcludedPid -ProcessId $_.ProcessId) { return }
            Write-StopMsg "[STOP] cmd host PID $($_.ProcessId)"
            Stop-ProcessTree -ProcessId $_.ProcessId
        }
}

Write-StopMsg "========================================"
Write-StopMsg "  STL - Stop all server processes"
Write-StopMsg "  Root: $Root"
Write-StopMsg "========================================"
Write-StopMsg ""

Stop-FromRunState -StatePath $RunStatePath
Stop-ByWindowTitle
Stop-StlCmdHosts
foreach ($p in $Ports) {
    Stop-ByPort -Port $p
}
Stop-ByCommandLine -ProjectRoot $Root

Start-Sleep -Milliseconds 500

Stop-ByWindowTitle
Stop-StlCmdHosts
Stop-ByCommandLine -ProjectRoot $Root
foreach ($p in $Ports) {
    Stop-ByPort -Port $p
}

if (Test-Path $RunStatePath) {
    Remove-Item $RunStatePath -Force -ErrorAction SilentlyContinue
}

$still = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object {
        $_.CommandLine -and
        $_.CommandLine.ToLowerInvariant().Contains($RootLower) -and (
            $_.CommandLine -match 'reverie\\backend_server\\reverie\.py' -or
            ($_.CommandLine -match 'manage\.py' -and $_.CommandLine -match 'runserver')
        )
    }
if ($still) {
    Write-StopMsg ""
    Write-StopMsg "[WARN] Still running:"
    $still | ForEach-Object { Write-StopMsg "  PID $($_.ProcessId) $($_.CommandLine)" }
} else {
    Write-StopMsg ""
    Write-StopMsg "[OK] No Django/Reverie processes for this project."
}

$portBusy = $false
foreach ($p in $Ports) {
    $listen = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if (-not $listen) {
        $listen = & netstat.exe -ano | Select-String ":$p\s" | Select-String "LISTENING"
    }
    if ($listen) {
        $portBusy = $true
        Write-StopMsg "[WARN] Port $p may still be in use."
    }
}
if (-not $portBusy) {
    Write-StopMsg "[OK] Ports $($Ports -join ', ') are free."
}
