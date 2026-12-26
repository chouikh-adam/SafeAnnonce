# Teste puis lance SafeAnnonce en local. Resultats dans logs\validation_*.log
# Usage : double-clic sur LANCER_SAFEANNONCE.cmd (ASCII volontaire pour PowerShell 5.1)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$summary = Join-Path $logs "validation_resume.log"
Set-Content -Path $summary -Value ("DEBUT " + (Get-Date -Format s)) -Encoding ascii
function Note($text) { Write-Host $text; Add-Content -Path $summary -Value $text -Encoding ascii }

Note "[1/5] Arret des anciens processus Python de SafeAnnonce"
foreach ($port in 8010, 8510, 8766) {
    $found = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($processId in ($found | Select-Object -ExpandProperty OwningProcess -Unique)) {
        $p = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if ($p -and $p.ProcessName -like "python*") {
            Stop-Process -Id $processId -Force
            Note "  port $port libere (python pid=$processId)"
        } elseif ($p) {
            Note "ECHEC port $port occupe par un autre programme : $($p.ProcessName)"
            exit 1
        }
    }
}
Start-Sleep -Seconds 3

Note "[2/5] Tests pytest"
& $py -m pytest -q *> (Join-Path $logs "validation_pytest.log")
$pytestCode = $LASTEXITCODE
Note "  pytest code=$pytestCode"

Note "[3/5] Tests de securite"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "run_security_tests.ps1") *> (Join-Path $logs "validation_securite.log")
$securityCode = $LASTEXITCODE
Note "  securite code=$securityCode"

Note "[4/5] Ollama"
function Test-Ollama { try { Invoke-RestMethod "http://127.0.0.1:11434/api/tags" -TimeoutSec 4 } catch { $null } }
$tags = Test-Ollama
if (-not $tags) {
    if (-not $env:OLLAMA_MODELS) { $env:OLLAMA_MODELS = "$env:USERPROFILE\.cache\ollama\models" }
    $exe = (Get-Command ollama -ErrorAction SilentlyContinue).Source
    if (-not $exe) { $exe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
    if (Test-Path $exe) { Start-Process -FilePath $exe -ArgumentList "serve" -WindowStyle Hidden }
    for ($i = 0; $i -lt 20 -and -not $tags; $i++) { Start-Sleep -Seconds 1; $tags = Test-Ollama }
}
$names = if ($tags) { ($tags.models | ForEach-Object { $_.name }) -join ", " } else { "INACCESSIBLE" }
Note "  modeles : $names"

Note "[5/5] Lancement API, MCP et interface"
try {
    & (Join-Path $PSScriptRoot "run_phase4_local.ps1") *> (Join-Path $logs "validation_lancement.log")
    $health = Invoke-RestMethod "http://127.0.0.1:8010/health" -TimeoutSec 5
    Note "  API : $($health.status)"
} catch {
    Note "ECHEC lancement : $($_.Exception.Message)"
}
Note ("FIN " + (Get-Date -Format s))
Write-Host ""
Write-Host "Interface : http://127.0.0.1:8510   (vous pouvez fermer cette fenetre)"
