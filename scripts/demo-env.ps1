$ErrorActionPreference = "Stop"
$DemoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DemoEnvFile = Join-Path $DemoRoot ".env.demo"
if (-not (Test-Path -LiteralPath $DemoEnvFile)) { throw "Missing .env.demo." }
foreach ($line in Get-Content -LiteralPath $DemoEnvFile -Encoding UTF8) {
    if ($line -match '^\s*([A-Z][A-Z0-9_]*)=(.*)$') {
        $value = $matches[2].Trim()
        if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or
            ($value.StartsWith("'") -and $value.EndsWith("'")))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        [Environment]::SetEnvironmentVariable($matches[1], $value, "Process")
    }
}
$DemoPython = Join-Path $DemoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $DemoPython)) { throw "Missing backend virtual environment." }

function Assert-DemoConfig {
    Push-Location (Join-Path $DemoRoot "backend")
    try {
        & $DemoPython -c "import os,sys; from sqlalchemy.engine import make_url; from app.database import DATABASE_MODE,DATABASE_URL; u=DATABASE_URL; s=make_url(os.getenv('DEMO_SEED_DATABASE_URL','')); ok=(DATABASE_MODE=='demo' and os.getenv('DEMO_SEED_ENV') in ('local','development') and u==s and u.host=='127.0.0.1' and u.port==5434 and u.database=='english_center_demo' and u.username=='english_demo' and bool(u.password) and bool(os.getenv('PORORO_DEMO_DB_PASSWORD'))); sys.exit(0 if ok else 1)"
        if ($LASTEXITCODE -ne 0) { throw "Invalid demo database configuration; no fallback is allowed." }
    } finally { Pop-Location }
}

function Get-DemoDocker {
    if ($env:PORORO_DOCKER_EXE -and (Test-Path -LiteralPath $env:PORORO_DOCKER_EXE)) {
        return (Resolve-Path -LiteralPath $env:PORORO_DOCKER_EXE).Path
    }
    $command = Get-Command docker -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $userInstall = Join-Path $env:LOCALAPPDATA "Programs\DockerDesktop\resources\bin\docker.exe"
    if (Test-Path -LiteralPath $userInstall) { return $userInstall }
    $standard = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    if (Test-Path -LiteralPath $standard) { return $standard }
    throw "Docker CLI is unavailable. Start Docker Desktop and make docker.exe available."
}

function Start-DemoDatabase {
    $docker = Get-DemoDocker
    & $docker info --format '{{.ServerVersion}}' *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker Desktop is not running." }
    $container = & $docker inspect pororo_demo_db 2>$null | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or -not $container) { throw "Existing container pororo_demo_db was not found; no new database was created." }
    & $docker volume inspect pororo_demo_pgdata *> $null
    if ($LASTEXITCODE -ne 0) { throw "Existing volume pororo_demo_pgdata was not found." }
    $mount = @($container[0].Mounts | Where-Object { $_.Name -eq "pororo_demo_pgdata" })
    $port = @($container[0].HostConfig.PortBindings.'5432/tcp' | Where-Object {
        $_.HostIp -eq "127.0.0.1" -and $_.HostPort -eq "5434"
    })
    if (-not $mount -or -not $port) { throw "Demo container volume or port mapping differs from the approved configuration." }
    if (-not $container[0].State.Running) {
        & $docker start pororo_demo_db *> $null
        if ($LASTEXITCODE -ne 0) { throw "Could not start pororo_demo_db." }
    }
    for ($i = 0; $i -lt 30 -and -not (Test-LocalPort 5434); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Test-LocalPort 5434)) { throw "Demo PostgreSQL port 5434 is not ready." }
}

function Assert-DemoDatabase {
    Push-Location (Join-Path $DemoRoot "backend")
    try {
        & $DemoPython -c "from sqlalchemy.orm import Session; from scripts.seed_demo import database_engine,check_revision,require_connected_target; e=database_engine(); check_revision(e); s=Session(e); require_connected_target(s,e.url); s.close(); e.dispose()"
        if ($LASTEXITCODE -ne 0) { throw "Demo database is unreachable or its Alembic revision is not head." }
    } finally { Pop-Location }
}

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $result = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        return ($result.AsyncWaitHandle.WaitOne(300) -and $client.Connected)
    } catch { return $false }
    finally { $client.Close() }
}
