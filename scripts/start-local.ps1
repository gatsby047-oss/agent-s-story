param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$RuntimeDir = Join-Path $ProjectRoot ".codex-runtime"
$PidFile = Join-Path $RuntimeDir "ui.pid"
$StdoutLog = Join-Path $RuntimeDir "ui.stdout.log"
$StderrLog = Join-Path $RuntimeDir "ui.stderr.log"
$HealthUrl = "http://${BindHost}:$Port/api/health"
$AppUrl = "http://${BindHost}:$Port"

New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null

function Get-PythonPath {
    $candidates = New-Object System.Collections.Generic.List[string]
    $firstWorkingCandidate = $null

    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPython) {
        $candidates.Add($venvPython)
    }

    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $candidates.Add($pythonCommand.Source)
    }

    $pyCommand = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCommand) {
        try {
            $resolved = & $pyCommand.Source -3.11 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $resolved) {
                $candidates.Add($resolved.Trim())
            }
        } catch {
        }
    }

    $candidateRoots = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python"),
        "C:\Users\醉爱雨声\AppData\Local\Programs\Python"
    )

    foreach ($root in $candidateRoots) {
        if (-not (Test-Path $root)) {
            continue
        }

        $matches = Get-ChildItem -Path $root -Filter python.exe -Recurse -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending
        foreach ($match in $matches) {
            $candidates.Add($match.FullName)
        }
    }

    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        try {
            & $candidate -c "import sys" *> $null
            if ($LASTEXITCODE -ne 0) {
                continue
            }

            if (Test-Dependencies -PythonPath $candidate) {
                return $candidate
            }

            if (-not $firstWorkingCandidate) {
                $firstWorkingCandidate = $candidate
            }
        } catch {
        }
    }

    if ($firstWorkingCandidate) {
        return $firstWorkingCandidate
    }

    throw "No working Python interpreter found. Install Python 3.11+ or repair .venv first."
}

function Test-Dependencies {
    param(
        [string]$PythonPath
    )

    try {
        & $PythonPath -c "import fastapi, uvicorn, openai" *> $null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Test-Health {
    param(
        [string]$Url
    )

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        return $response.StatusCode -eq 200
    } catch {
        return $false
    }
}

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

function Write-Status {
    param(
        [string]$Message
    )

    Write-Output $Message
}

if (Test-Path $PidFile) {
    $existingPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if ($existingPid) {
        $existingProcess = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
        $listenerPid = Get-ListenerProcessId -TargetPort $Port
        if ($existingProcess -and $listenerPid -eq [int]$existingPid -and (Test-Health -Url $HealthUrl)) {
            Write-Status "Local UI is already running."
            Write-Status "URL: $AppUrl"
            Write-Status "PID: $existingPid"
            if ($OpenBrowser) {
                Start-Process $AppUrl | Out-Null
            }
            exit 0
        }

        Remove-Item $PidFile -ErrorAction SilentlyContinue
    }
}

if (Get-ListenerProcessId -TargetPort $Port) {
    if (Test-Health -Url $HealthUrl) {
        $listenerPid = Get-ListenerProcessId -TargetPort $Port
        if ($listenerPid) {
            Set-Content -Path $PidFile -Value $listenerPid
        }
        Write-Status "Port $Port is already serving the app."
        Write-Status "URL: $AppUrl"
        if ($listenerPid) {
            Write-Status "PID: $listenerPid"
        }
        if ($OpenBrowser) {
            Start-Process $AppUrl | Out-Null
        }
        exit 0
    }

    throw "Port $Port is already in use by another process."
}

$pythonPath = Get-PythonPath
Write-Status "Using Python: $pythonPath"

if (-not (Test-Dependencies -PythonPath $pythonPath)) {
    Write-Status "Installing local dependencies from requirements.txt..."
    & $pythonPath -m pip install -r (Join-Path $ProjectRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "Dependency installation failed."
    }
}

$arguments = @(
    "main.py",
    "--ui",
    "--host",
    $BindHost,
    "--port",
    $Port
)

$process = Start-Process `
    -FilePath $pythonPath `
    -ArgumentList $arguments `
    -WorkingDirectory $ProjectRoot `
    -RedirectStandardOutput $StdoutLog `
    -RedirectStandardError $StderrLog `
    -PassThru

Set-Content -Path $PidFile -Value $process.Id

$started = $false
for ($attempt = 0; $attempt -lt 15; $attempt++) {
    Start-Sleep -Seconds 1

    $currentProcess = Get-Process -Id $process.Id -ErrorAction SilentlyContinue
    if (-not $currentProcess) {
        break
    }

    if (Test-Health -Url $HealthUrl) {
        $started = $true
        break
    }
}

if (-not $started) {
    Remove-Item $PidFile -ErrorAction SilentlyContinue
    Write-Status "Failed to start local UI."
    if (Test-Path $StderrLog) {
        Write-Status "Error log:"
        Get-Content $StderrLog
    }
    exit 1
}

$listenerPid = Get-ListenerProcessId -TargetPort $Port
$resolvedPid = if ($listenerPid) { $listenerPid } else { $process.Id }
Set-Content -Path $PidFile -Value $resolvedPid

Write-Status "Local UI started successfully."
Write-Status "URL: $AppUrl"
Write-Status "PID: $resolvedPid"
Write-Status "Stop command: powershell -ExecutionPolicy Bypass -File scripts/stop-local.ps1"
Write-Status "Stdout log: $StdoutLog"
Write-Status "Stderr log: $StderrLog"

if ($OpenBrowser) {
    Start-Process $AppUrl | Out-Null
}
