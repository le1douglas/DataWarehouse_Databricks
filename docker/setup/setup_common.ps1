# the steps of the dev and prod setups, most of them shared. not run by itself: each setup loads it, then calls these
# functions with its own compose arguments, from the repo root

# powershell 5.1 does not stop on a failed native command, so every docker and git call is checked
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

function Assert-Ready([string]$envFile) {
    if (-not (Test-Path $envFile)) {
        throw "missing: ${envFile}. copy docker\.env.example to it and fill it in"
    }
    if (-not (Test-Docker version --format '{{.Server.Version}}')) {
        throw 'docker does not answer: open Docker Desktop and wait until the engine runs'
    }
}

# prod's image of a git tag, from the tag's files: the repo is not switched, its working copy never built
# - git archive sends the tag's tracked files as a tar, the build context
# - a piped tar skips Dockerfile.dockerignore. the image gets the same files: its stages copy only what it keeps, and
#   __pycache__ is gitignored, so never in the tar
# - through cmd's pipe: powershell 5.1 would pass the tar on as text and break it
# - the target prod runs: webapps. compose.prod.yaml builds none
function Build-Release([string]$release) {
    Write-Host "building webapps:$release from the tag"
    cmd /c "git archive --format=tar $release | docker build -f docker/Dockerfile --target webapps -t webapps:$release -"
    Assert-Ok "the build of webapps:$release"
}

function Start-Stack([string[]]$Compose) {
    # --wait returns once the web apps' container runs, and fails when it does not
    Write-Host 'starting the web apps'
    & docker @Compose up -d --wait
    Assert-Ok 'docker compose up'
}
