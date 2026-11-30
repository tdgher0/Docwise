param([int]$Port = 8000)

$ErrorActionPreference = "Stop"

$ApiDir = Join-Path $PSScriptRoot "api"
$Python = Join-Path $ApiDir ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    throw "The API virtual environment is missing. From the project folder, run: py -m venv api\.venv; api\.venv\Scripts\python.exe -m pip install -r api\requirements.lock"
}

$Listeners = @(
    Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
)
if ($Listeners.Count -gt 0) {
    $Health = $null
    try {
        $Health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 3
    } catch {
        # A different service may own this port; report it below without stopping it.
    }

    if ($Health.status -eq "ok") {
        Write-Host "Docwise API is already healthy at http://127.0.0.1:$Port/health. Reusing it."
        return
    }

    # Windows may report the base Python executable behind a virtualenv.
    # Match the exact app, loopback host, and port used by this launcher instead.
    $ProjectApiProcesses = @(
        Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
            Where-Object {
                $_.CommandLine -match '(?i)-m\s+uvicorn\s+app\.main:app' -and
                $_.CommandLine -match '(?i)--host\s+127\.0\.0\.1' -and
                $_.CommandLine -match "(?i)--port\s+$Port(?:\s|$)"
            }
    )
    $ProjectApiProcessIds = @($ProjectApiProcesses | Select-Object -ExpandProperty ProcessId)
    $ListenerBelongsToProject = @($Listeners | Where-Object { $ProjectApiProcessIds -contains $_ }).Count -gt 0

    if ($ListenerBelongsToProject) {
        Write-Host "Port $Port is held by an unresponsive Docwise API process from this project's virtual environment. Restarting that API process..."
        foreach ($ProcessId in $ProjectApiProcessIds) {
            Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
        }

        for ($Attempt = 0; $Attempt -lt 10; $Attempt++) {
            Start-Sleep -Milliseconds 300
            $Listeners = @(
                Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
                    Select-Object -ExpandProperty OwningProcess -Unique
            )
            if ($Listeners.Count -eq 0) { break }
        }
    }

    if ($Listeners.Count -gt 0) {
        $Owners = foreach ($ProcessId in $Listeners) {
            $ProcessInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
            if ($ProcessInfo) { "PID $ProcessId ($($ProcessInfo.Name), $($ProcessInfo.ExecutablePath))" } else { "PID $ProcessId (details unavailable)" }
        }
        throw "Port $Port is still in use by $($Owners -join ', '), and it did not return the Docwise health response. No unrelated process was stopped."
    }
}

Push-Location $ApiDir
try {
    & $Python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE -ne 0) { throw "The Docwise API could not start on port $Port. Check the error above, then confirm http://127.0.0.1:$Port/health responds before starting the website." }
} finally {
    Pop-Location
}
