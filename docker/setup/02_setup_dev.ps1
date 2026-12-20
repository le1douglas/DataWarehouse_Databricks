# dev setup: builds the images and starts the web apps
# - safe to run again
# - builds nothing in databricks: the warehouse's relations are the job setup_warehouse's, run from the dev container
#   (databricks/README.md)
# needs the env file docker/.env (from docker/.env.example) and Docker Desktop running
# double-click docker\02_setup_dev.cmd, or from the repo root:
#   powershell -ExecutionPolicy Bypass -File docker\setup\02_setup_dev.ps1
$ErrorActionPreference = 'Stop'

. "$PSScriptRoot\setup_common.ps1"

$dev = @("compose", "-f", "docker/compose.yaml", "-f", "docker/compose.dev.yaml")

# the paths below are from the repo root
Push-Location (Resolve-Path "$PSScriptRoot\..\..")
try {
    Assert-Ready 'docker\.env'

    # before up, so up starts the new image
    Write-Host 'building the webapps and dev images'
    & docker @dev --profile dev build webapps dev
    Assert-Ok 'the build'

    Start-Stack $dev

    Write-Host 'dev setup done. the dev container: in vs code, Dev Containers: Rebuild Container'
}
finally {
    Pop-Location
}
