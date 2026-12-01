$ErrorActionPreference = "Stop"

$WebDir = Join-Path $PSScriptRoot "web"
$NextCli = Join-Path $WebDir "node_modules\next\dist\bin\next"

if (-not (Test-Path -LiteralPath $NextCli)) {
    throw "Web dependencies are missing. Install Node.js 20.9+ and run setup.ps1 first."
}

$NodeCommand = Get-Command node -ErrorAction SilentlyContinue
if ($NodeCommand) {
    $Node = $NodeCommand.Source
} else {
    $BundledNode = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
    if (Test-Path -LiteralPath $BundledNode) {
        $Node = $BundledNode
    } else {
        throw "Node.js is not on PATH and the Codex-bundled runtime was not found. Install Node.js 20.9+ and run setup.ps1 first."
    }
}

Push-Location $WebDir
try {
    & $Node $NextCli dev --hostname 127.0.0.1
    if ($LASTEXITCODE -ne 0) { throw "The Next.js development server stopped with an error." }
} finally {
    Pop-Location
}
