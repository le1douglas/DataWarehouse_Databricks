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
        throw "missing: ${envFile}. double-click docker\01_setup_env.cmd"
    }
    if (-not (Test-Docker version --format '{{.Server.Version}}')) {
        throw 'docker does not answer: open Docker Desktop and wait until the engine runs'
    }
}

# prod's images of a git tag, from the tag's files: the repo is not switched, its working copy never built
# - git archive sends the tag's tracked files as a tar, the build context
# - a piped tar skips Dockerfile.dockerignore. the images get the same files: the stages copy only the folders it
#   keeps, and what it drops in them (__pycache__, .user.yml) is gitignored, so never in the tar
# - through cmd's pipe: powershell 5.1 would pass the tar on as text and break it
# - the targets prod runs: runtime for the airflow services, webapps for the web apps. compose.prod.yaml builds none
function Build-Release([string]$release) {
    foreach ($image in @(@{ name = 'pipeline'; target = 'runtime' }, @{ name = 'webapps'; target = 'webapps' })) {
        Write-Host "building $($image.name):$release from the tag"
        cmd /c "git archive --format=tar $release | docker build -f docker/Dockerfile --target $($image.target) -t $($image.name):$release -"
        Assert-Ok "the build of $($image.name):$release"
    }
}

function Start-Warehouse([string[]]$Compose) {
    # every service, in compose's order: postgres, airflow's database, then airflow-init
    # - --wait returns once each service is healthy or its one-shot exited 0, and fails when one does not
    Write-Host 'starting airflow'
    & docker @Compose up -d --wait
    Assert-Ok 'docker compose up'
}

# a NAME=value line of the env file, such as RELEASE or AIRFLOW_PORT
function Get-EnvValue([string]$envFile, [string]$name) {
    $line = Select-String -Path $envFile -Pattern "^$name=(.+)$" | Select-Object -First 1
    if (-not $line) { throw "no $name= line in $envFile" }
    return $line.Matches[0].Groups[1].Value.Trim()
}

# the dag setup_warehouse (airflow/dags/setup_warehouse.py): every relation built, in airflow, in the publish pool
# - through airflow's rest api on its localhost port: no login (x-airflow-env)
# - waits for the dag first: the dag-processor sees a new dag file only every refresh_interval, 300 s
# - then one run, waited for: the setup fails unless it succeeds. its log is in the airflow ui
# - it builds what a load builds: never during a load
function Invoke-SetupWarehouse([string]$envFile) {
    $api = "http://localhost:$(Get-EnvValue $envFile 'AIRFLOW_PORT')/api/v2/dags/setup_warehouse"

    Write-Host 'waiting for airflow to read the dag setup_warehouse'
    $deadline = (Get-Date).AddMinutes(10)
    while ($true) {
        try { Invoke-RestMethod -Uri $api | Out-Null; break }
        catch {
            if ((Get-Date) -gt $deadline) { throw "airflow has not read setup_warehouse after 10 minutes: $_" }
            Start-Sleep -Seconds 10
        }
    }

    Write-Host 'building the seeds, every model and elementary: the dag setup_warehouse'
    $body = @{ logical_date = $null } | ConvertTo-Json
    $run = Invoke-RestMethod -Method Post -Uri "$api/dagRuns" -Body $body -ContentType 'application/json'
    $runUri = "$api/dagRuns/$([uri]::EscapeDataString($run.dag_run_id))"
    do {
        Start-Sleep -Seconds 10
        $state = (Invoke-RestMethod -Uri $runUri).state
    } while ($state -notin 'success', 'failed')
    if ($state -ne 'success') { throw "setup_warehouse run $($run.dag_run_id) $state`: see its log in the airflow ui" }
    Write-Host "setup_warehouse run $($run.dag_run_id) succeeded"
}
