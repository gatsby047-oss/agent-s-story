param(
    [int]$Port = 8000,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$PidFile = Join-Path $ProjectRoot ".codex-runtime\ui.pid"

function Get-ListenerProcessId {
    param(
        [int]$TargetPort
    )

    $listener = Get-NetTCPConnection -LocalPort $TargetPort -ErrorAction SilentlyContinue |
        Where-Object { $_.State -eq "Listen" } |
        Select-Object -First 1

    if ($listener) {
        return $listener.OwningProcess
    }

    return $null
}

if (-not (Test-Path $PidFile)) {
    $listenerPid = Get-ListenerProcessId -TargetPort $Port
    if (-not $listenerPid) {
        Write-Output "No PID file found. The local UI may already be stopped."
        exit 0
    }

    Stop-Process -Id $listenerPid -Force:$Force
    Write-Output "Stopped local UI process $listenerPid."
    exit 0
}

$pidValue = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
if (-not $pidValue) {
    Remove-Item $PidFile -ErrorAction SilentlyContinue
    Write-Output "PID file was empty. Cleaned it up."
    exit 0
}

$process = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
if (-not $process) {
    $listenerPid = Get-ListenerProcessId -TargetPort $Port
    Remove-Item $PidFile -ErrorAction SilentlyContinue
    if ($listenerPid) {
        Stop-Process -Id $listenerPid -Force:$Force
        Write-Output "Stopped local UI process $listenerPid."
        exit 0
    }

    Write-Output "Process $pidValue is not running. Cleaned up stale PID file."
    exit 0
}

$listenerPid = Get-ListenerProcessId -TargetPort $Port
if ($listenerPid -and $listenerPid -ne [int]$pidValue) {
    Stop-Process -Id $listenerPid -Force:$Force
    Remove-Item $PidFile -ErrorAction SilentlyContinue
    Write-Output "Stopped local UI process $listenerPid."
    exit 0
}

Stop-Process -Id $pidValue -Force:$Force
Remove-Item $PidFile -ErrorAction SilentlyContinue
Write-Output "Stopped local UI process $pidValue."
