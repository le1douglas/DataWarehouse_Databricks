# creates the env files .env (dev) and .env.prod next to compose.yaml
# - when some exist, one question: yes overwrites them all, no creates only the missing ones
# - asks for airflow's database password and the databricks sign-in of each environment
# double-click docker\01_setup_env.cmd, or from the repo root:
#   powershell -ExecutionPolicy Bypass -File docker\setup\01_setup_env.ps1
$ErrorActionPreference = 'Stop'

# where the env files go: docker\, next to compose.yaml, the folder above this script's
$dockerDir = Split-Path $PSScriptRoot

function Read-Password([string]$environment) {
    while ($true) {
        $first = Read-Host -AsSecureString "airflow's database password for $environment"
        $second = Read-Host -AsSecureString "again"
        $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($first))
        $repeated = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($second))
        if ($password -ne $repeated) { Write-Host 'the two passwords differ'; continue }
        if ($password -eq '') { Write-Host 'the password is empty'; continue }
        # compose reads the env file as is: no quotes, so no spaces, and $ and # would be read as a variable or a comment
        if ($password -match '[\s$#"'']') { Write-Host 'no spaces, quotes, $ or # in the password'; continue }
        return $password
    }
}

# one value of the databricks sign-in, such as the host or the client id. a secret is read without echo
# - compose reads the env file as is: no quotes, so no spaces, and $ and # would be read as a variable or a comment
function Read-Value([string]$prompt, [switch]$Secret) {
    while ($true) {
        if ($Secret) {
            $secure = Read-Host -AsSecureString $prompt
            $value = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
        }
        else { $value = Read-Host $prompt }
        if ($value -eq '') { Write-Host 'the value is empty'; continue }
        if ($value -match '[\s$#"'']') { Write-Host 'no spaces, quotes, $ or # in the value'; continue }
        return $value
    }
}

# the databricks lines of an env file: the pipeline's service principal, the web apps' and the sql warehouse
# - the names the databricks cli and sdk read; docker/compose.yaml passes them on (x-databricks-env)
# - the web apps' have names of their own (WEBAPPS_), which docker/compose.yaml passes to them as the sdk's. it can be
#   the same service principal: the same two values again
# - in the workspace: the host is its url, the client id and secret the service principal's (Settings > Identity and
#   access > Service principals), the http path the sql warehouse's (SQL Warehouses > Connection details)
function Read-Databricks([string]$environment) {
    $hostUrl = Read-Value "databricks host for $environment, such as https://<workspace>.cloud.databricks.com"
    $clientId = Read-Value "service principal client id for $environment"
    $clientSecret = Read-Value "service principal oauth secret for $environment" -Secret
    $webappsClientId = Read-Value "the web apps' service principal client id for $environment"
    $webappsClientSecret = Read-Value "the web apps' service principal oauth secret for $environment" -Secret
    $httpPath = Read-Value "sql warehouse http path for $environment, such as /sql/1.0/warehouses/<id>"
    return @"
# the databricks sign-in: the pipeline's service principal and its oauth secret, and the sql warehouse
DATABRICKS_HOST=$hostUrl
DATABRICKS_CLIENT_ID=$clientId
DATABRICKS_CLIENT_SECRET=$clientSecret
DATABRICKS_SQL_WAREHOUSE_HTTP_PATH=$httpPath
# the web apps' sign-in: their service principal, the pipeline's or one of their own
WEBAPPS_DATABRICKS_CLIENT_ID=$webappsClientId
WEBAPPS_DATABRICKS_CLIENT_SECRET=$webappsClientSecret
"@
}

# hex: safe in an env file, which compose reads as is
function New-Secret {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

# the newest git tag: the release prod runs
# - powershell 5.1 does not stop on a failed native command, so the exit code is checked
# - every tag is read first: Select-Object -First 1 would stop git early, with a failed exit code
function Get-LatestRelease {
    $tags = @(git -C $PSScriptRoot tag --sort=-creatordate)
    if ($LASTEXITCODE -ne 0 -or $tags.Count -eq 0) { throw 'no git tag found: run git fetch --tags, then this script again' }
    return $tags[0]
}

$names = '.env', '.env.prod'
$existing = @($names | Where-Object { Test-Path (Join-Path $dockerDir $_) })
$overwrite = $false
if ($existing.Count -gt 0) {
    Write-Host "these exist: $($existing -join ', ')"
    $overwrite = (Read-Host 'overwrite them all? [y/N]') -eq 'y'
}

function Confirm-Write([string]$name) {
    if ($overwrite -or ($existing -notcontains $name)) { return $true }
    Write-Host "skipped  $name"
    return $false
}

# utf-8 without BOM: a BOM would become part of the first variable name
function Save-EnvFile([string]$name, [string]$content) {
    [IO.File]::WriteAllText((Join-Path $dockerDir $name), ($content -replace "`r`n", "`n"), (New-Object Text.UTF8Encoding $false))
    Write-Host "written  $name"
}

if (Confirm-Write '.env') {
    $devPassword = Read-Password 'dev'
    $devDatabricks = Read-Databricks 'dev'
    Save-EnvFile '.env' @"
# dev's env file, not in git. compose finds it next to compose.yaml, with no --env-file
# airflow's database, never published to windows. applied only when its volume is created
POSTGRES_PASSWORD=$devPassword
# the web apps' page, on every address of the machine. prod is on 8081
NICEGUI_PORT=8080
# airflow's page, on localhost only. prod is on 8091
AIRFLOW_PORT=8090
# the key the airflow components sign each other's tokens with
AIRFLOW_JWT_SECRET=$(New-Secret)
RELEASE=dev
# the environment's catalog in the workspace
DBT_CATALOG=dev
$devDatabricks

"@
}

if (Confirm-Write '.env.prod') {
    $prodPassword = Read-Password 'prod'
    $prodDatabricks = Read-Databricks 'prod'
    $release = Get-LatestRelease
    Save-EnvFile '.env.prod' @"
# prod's env file, not in git. pass it explicitly: --env-file docker/.env.prod
# airflow's database, never published to windows. applied only when its volume is created: changing it later also
# needs ALTER USER
POSTGRES_PASSWORD=$prodPassword
# the web apps' page, on every address of the machine. dev is on 8080
NICEGUI_PORT=8081
# airflow's page, on localhost only. dev is on 8090
AIRFLOW_PORT=8091
# the key the airflow components sign each other's tokens with
AIRFLOW_JWT_SECRET=$(New-Secret)
# the git tag, the newest when this file was written. prod does not start before its image exists
RELEASE=$release
# the environment's catalog in the workspace
DBT_CATALOG=prod
$prodDatabricks

"@
}
