$ErrorActionPreference = "Continue"

$pidFile = Join-Path $env:TEMP "safeannonce_v3_pids.json"

if (-not (Test-Path -LiteralPath $pidFile)) {
    "Aucune démonstration V3 à arrêter."
    exit 0
}

$processes = Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
foreach ($item in $processes) {
    $process = Get-Process -Id $item.id -ErrorAction SilentlyContinue
    if ($process -and $process.ProcessName -eq $item.name) {
        Stop-Process -Id $item.id -Force -ErrorAction SilentlyContinue
    }
}

Remove-Item -LiteralPath $pidFile -Force
"DEMO_STOPPED"
