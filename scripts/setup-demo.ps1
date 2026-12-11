param([switch]$Apply, [switch]$Validate)
$ErrorActionPreference = "Stop"
if ($Apply -and $Validate) { throw "Choose -Apply or -Validate." }
. (Join-Path $PSScriptRoot "demo-env.ps1")
Assert-DemoConfig
Start-DemoDatabase
Assert-DemoDatabase

Push-Location (Join-Path $DemoRoot "backend")
try {
    & $DemoPython -m scripts.seed_demo --dry-run
    if ($LASTEXITCODE -ne 0) { throw "Seed preview failed; no database write was attempted." }
    if (-not $Apply -and -not $Validate) { return }

    if ($Apply) {
        $docker = Get-DemoDocker
        $backupDir = Join-Path (Split-Path -Parent $DemoRoot) "english-center-ai-archive\backups"
        New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $archiveName = "pororo-demo-before-seed-$stamp.dump"
        $inside = "/tmp/$archiveName"
        $backup = Join-Path $backupDir $archiveName
        $env:PGPASSWORD = $env:PORORO_DEMO_DB_PASSWORD
        try {
            & $docker exec -e PGPASSWORD pororo_demo_db pg_dump -U english_demo -d english_center_demo -Fc -f $inside
            if ($LASTEXITCODE -ne 0) { throw "Database backup failed." }
            & $docker cp "pororo_demo_db:$inside" $backup
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $backup) -or
                (Get-Item -LiteralPath $backup).Length -lt 100) { throw "Backup copy is invalid." }
            $checkInside = "/tmp/check-$archiveName"
            & $docker cp $backup "pororo_demo_db:$checkInside"
            if ($LASTEXITCODE -ne 0) { throw "Could not verify the backup copy." }
            & $docker exec -e PGPASSWORD pororo_demo_db pg_restore --list $checkInside *> $null
            if ($LASTEXITCODE -ne 0) { throw "Backup table of contents is invalid." }
            & $docker exec -e PGPASSWORD pororo_demo_db pg_restore --file /dev/null $checkInside
            if ($LASTEXITCODE -ne 0) { throw "Backup payload could not be read." }
            Write-Host "Verified demo database backup: $backup"
        } finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
    }

    $secure = Read-Host "Enter the demo account password (12-128 characters)" -AsSecureString
    $handle = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $env:DEMO_SEED_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($handle) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($handle) }
    try {
        & $DemoPython -m scripts.seed_demo $(if ($Apply) { "--apply" } else { "--validate" })
        if ($LASTEXITCODE -ne 0) { throw "Seed operation stopped; database was not reset." }
        if ($Apply) {
            & $DemoPython -m scripts.seed_demo --validate
            if ($LASTEXITCODE -ne 0) { throw "Post-seed validation failed; inspect the demo database and backup." }
        }
        $loginCheck = @'
import os
from fastapi.testclient import TestClient
from app.main import app
from scripts.seed_demo import address
with TestClient(app) as client:
    results = {role: client.post('/auth/login', json={
        'email': address(key), 'password': os.environ['DEMO_SEED_PASSWORD'],
    }).status_code for role, key in (
        ('admin', 'admin'), ('consultant', 'consultant1'),
        ('teacher', 'teacher1'), ('student', 'student1'),
    )}
assert all(results[role] == 200 for role in ('consultant', 'teacher', 'student'))
print('Login API: Consultant, Teacher, Student passed; Admin ' +
      ('passed.' if results['admin'] == 200 else 'uses its existing password and needs a separate login check.'))
'@
        & $DemoPython -c $loginCheck
        if ($LASTEXITCODE -ne 0) { throw "Login API verification failed." }
    } finally { Remove-Item Env:DEMO_SEED_PASSWORD -ErrorAction SilentlyContinue }
} finally { Pop-Location }
