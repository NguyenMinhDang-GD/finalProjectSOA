$ErrorActionPreference = "Stop"

Write-Host "=== B05 Storage-Aware Verification Runner ===" -ForegroundColor Cyan

# 1. Storage Preflight
$cDrive = Get-PSDrive C
$freeGb = [math]::Round($cDrive.Free / 1GB, 2)
Write-Host "C: Free Space Before: ${freeGb} GB" -ForegroundColor Yellow
if ($freeGb -lt 5.0) {
    throw "DISK_SAFETY_STOP: C: free space (${freeGb} GB) is below 5 GB threshold."
}
docker system df

# 2. Frontend production build check
Push-Location "$PSScriptRoot\..\frontend"
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
} finally {
    Pop-Location
}

$composeFile = "$PSScriptRoot\..\docker-compose.test.yml"
$project = "pkb-test"
$env:P01_BASE_URL = "http://localhost:18080"
$env:P01_MAILPIT_URL = "http://localhost:18025"
$env:B01_BASE_URL = "http://localhost:18080"
$env:B02_BASE_URL = "http://localhost:18080"
$env:B02_MAILPIT_URL = "http://localhost:18025"
$env:B03_BASE_URL = "http://localhost:18080"
$env:B03_MAILPIT_URL = "http://localhost:18025"
$env:B04_BASE_URL = "http://localhost:18080"
$env:B04_MAILPIT_URL = "http://localhost:18025"
$env:B05_BASE_URL = "http://localhost:18080"
$env:B05_MAILPIT_URL = "http://localhost:18025"

try {
    docker compose -p $project -f $composeFile down -v --remove-orphans | Out-Null
    docker compose -p $project -f $composeFile up -d --build --wait
    if ($LASTEXITCODE -ne 0) { throw "Isolated test stack failed to start" }

    $suites = @(
        "tests/test_p01_reliability.py",
        "tests/test_b01_concurrency_security.py",
        "tests/test_b02_financial_lifecycle.py",
        "tests/test_b02_v_acceptance.py",
        "tests/test_b03_business_operations.py",
        "tests/test_b03_v_acceptance.py",
        "tests/test_b04_weather_integration.py",
        "tests/test_b05_verification.py"
    )
    foreach ($s in $suites) {
        Write-Host "`n>>> Running $s ..." -ForegroundColor Green
        python "$PSScriptRoot\..\$s"
        if ($LASTEXITCODE -ne 0) { throw "$s failed with exit code $LASTEXITCODE" }
    }
} finally {
    docker compose -p $project -f $composeFile down -v --remove-orphans
    $afterGb = [math]::Round((Get-PSDrive C).Free / 1GB, 2)
    Write-Host "`nC: Free Space After Cleanup: ${afterGb} GB" -ForegroundColor Yellow
    docker system df
}
