$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$ApiDir = Join-Path $Root "api"
$WebDir = Join-Path $Root "web"
$VenvDir = Join-Path $ApiDir ".venv"
$Python = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -m venv $VenvDir
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv $VenvDir
    } else {
        throw "Install Python 3.11 or newer, then run this script again."
    }
    if ($LASTEXITCODE -ne 0) { throw "Could not create the Python virtual environment." }
}

& $Python -m pip install --disable-pip-version-check -r (Join-Path $ApiDir "requirements.lock")
if ($LASTEXITCODE -ne 0) { throw "Could not install the locked Python dependencies." }

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Install Node.js 20.9 or newer (which includes npm), then run this script again."
}

Push-Location $WebDir
try {
    & npm ci
    if ($LASTEXITCODE -ne 0) { throw "Could not install the locked web dependencies." }
} finally {
    Pop-Location
}

$ApiEnv = Join-Path $ApiDir ".env"
if (-not (Test-Path -LiteralPath $ApiEnv)) {
    Copy-Item -LiteralPath (Join-Path $ApiDir ".env.example") -Destination $ApiEnv
}

Write-Host "Setup complete. Python packages are in api\.venv; web packages are in web\node_modules."
Write-Host "Start the API and website using the commands in README.md."
