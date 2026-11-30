$ErrorActionPreference = "Stop"

$WebDir = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "web")).Path
$NextCli = Join-Path $WebDir "node_modules\next\dist\bin\next"
$ListenerPids = @(
    Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
)

foreach ($ProcessId in $ListenerPids) {
    $ProcessInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
    if (-not $ProcessInfo -or -not $ProcessInfo.CommandLine -or
        $ProcessInfo.CommandLine.IndexOf($NextCli, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
        $Details = if ($ProcessInfo) { $ProcessInfo.CommandLine } else { "process details unavailable" }
        throw "Port 3000 is held by PID $ProcessId, which is not confirmed as this project's Next.js server. Nothing was stopped. Details: $Details"
    }

    Write-Host "Stopping this project's old Next.js server (PID $ProcessId)..."
    Stop-Process -Id $ProcessId -Force
}

Write-Host "Starting Docwise with the current API setting (http://127.0.0.1:8000)..."
& (Join-Path $PSScriptRoot "start-web.ps1")
