# prod setup: builds the images of the git tag in RELEASE (docker/.env.prod), starts the stack and builds every relation
# (the dag setup_warehouse)
# - the images are built from the tag's files (git archive): the repo is not switched, its working copy never built
# - images of RELEASE that exist are not rebuilt
# - safe to run again. silver keeps what it holds
# - not during a load: up can recreate the scheduler, and the build touches silver
# - loads nothing: start the dag load_dataset in airflow, once per file
# needs the prod env file (01_setup_env.ps1), Docker Desktop running, and prod's bundle deployed from the same tag
# (databricks_bundle/README.md, step 3) when the release changed it: setup_warehouse needs its schemas
# double-click docker\03_setup_prod.cmd, or from the repo root:
#   powershell -ExecutionPolicy Bypass -File docker\setup\03_setup_prod.ps1
$ErrorActionPreference = 'Stop'

. "$PSScriptRoot\setup_common.ps1"

$prod = @("compose", "-f", "docker/compose.yaml", "-f", "docker/compose.prod.yaml", "--env-file", "docker/.env.prod")

# the paths below are from the repo root
Push-Location (Resolve-Path "$PSScriptRoot\..\..")
try {
    Assert-Ready 'docker\.env.prod'

    $line = Select-String -Path docker\.env.prod -Pattern '^RELEASE=(.+)$' | Select-Object -First 1
    if (-not $line) { throw 'no RELEASE= line in docker\.env.prod' }
    $release = $line.Matches[0].Groups[1].Value.Trim()
    Write-Host "release $release"

    if (Test-Docker image inspect "pipeline:$release") {
        Write-Host "the images of $release exist, not rebuilt"
    }
    else {
        git rev-parse -q --verify "refs/tags/$release" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "no git tag ${release}: run git fetch --tags, or fix RELEASE in docker\.env.prod" }

        Build-Release $release
    }

    Start-Warehouse $prod

    Invoke-SetupWarehouse 'docker\.env.prod'

    Write-Host "prod setup done, on $release"
}
finally {
    Pop-Location
}
