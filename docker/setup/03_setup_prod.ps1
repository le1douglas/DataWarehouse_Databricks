# prod setup: builds the web apps' image of the git tag in RELEASE (docker/.env.prod) and starts it
# - the image is built from the tag's files (git archive): the repo is not switched, its working copy never built
# - an image of RELEASE that exists is not rebuilt
# - safe to run again
# - builds nothing in databricks: the warehouse's relations are the job setup_warehouse's (databricks/README.md)
# needs the env file docker/.env.prod (from docker/.env.example), Docker Desktop running, and prod's bundle deployed from the same tag
# (databricks/README.md, step 3) when the release changed it: the web apps start its job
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

    if (Test-Docker image inspect "webapps:$release") {
        Write-Host "the image of $release exists, not rebuilt"
    }
    else {
        git rev-parse -q --verify "refs/tags/$release" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "no git tag ${release}: run git fetch --tags, or fix RELEASE in docker\.env.prod" }

        Build-Release $release
    }

    Start-Stack $prod

    Write-Host "prod setup done, on $release"
}
finally {
    Pop-Location
}
