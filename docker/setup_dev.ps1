# needs docker/.env (from docker/.env.example) and Docker Desktop running
$ErrorActionPreference = 'Stop'

$dev = @("compose", "-f", "docker/compose.yaml")

# powershell 5.1 does not stop on a failed native command, so every docker call is checked
function Assert-Ok([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit code $LASTEXITCODE)" }
}

# Continue only inside this function: with Stop, powershell 5.1 turns a redirected stderr line of a native command
# into an error that ends the script
function Test-Docker {
    $ErrorActionPreference = 'Continue'
    & docker @args 2>&1 | Out-Null
    return $LASTEXITCODE -eq 0
}

Push-Location (Resolve-Path "$PSScriptRoot\..")
try {
    if (-not (Test-Path 'docker\.env')) {
        throw "missing: docker\.env. copy docker\.env.example to it and fill it in"
    }
    if (-not (Test-Docker version --format '{{.Server.Version}}')) {
        throw 'docker does not answer: open Docker Desktop and wait until the engine runs'
    }

    # before up, so up starts the new image
    Write-Host 'building the webapps and dev images'
    & docker @dev --profile dev build webapps dev
    Assert-Ok 'the build'

    Write-Host 'starting the web apps'
    & docker @dev up -d --wait
    Assert-Ok 'docker compose up'

    Write-Host 'dev setup done. the dev container: in vs code, Dev Containers: Rebuild Container'
}
finally {
    Pop-Location
}
