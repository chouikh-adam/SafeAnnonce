# Relance UNIQUEMENT l'API (port 8010) avec le code à jour.
# Ne touche ni au MCP (8766), ni à l'interface (8510), ni à la base de démo.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"

$old = Get-NetTCPConnection -LocalPort 8010 -State Listen -ErrorAction SilentlyContinue
foreach ($c in $old) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2

Remove-Item Env:QDRANT_URL -ErrorAction SilentlyContinue
$env:MCP_TRANSPORT = "streamable-http"
$env:MCP_HOST = "127.0.0.1"
$env:MCP_PORT = "8766"
$env:MCP_URL = "http://127.0.0.1:8766/mcp"

$logDir = Join-Path $root "logs"
$api = Start-Process -FilePath $py `
    -ArgumentList @("-m", "uvicorn", "src.api:app", "--host", "127.0.0.1", "--port", "8010") `
    -WorkingDirectory $root -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logDir "api_stdout.log") `
    -RedirectStandardError (Join-Path $logDir "api_stderr.log")

$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:8010/health" -TimeoutSec 3
        if ($health.status -eq "ok") { $ready = $true; break }
    } catch { continue }
}
if (-not $ready) {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
    throw "API non disponible après 60 s ; voir logs\api_stderr.log"
}
"API relancée sur http://127.0.0.1:8010 (pid=$($api.Id)). Les erreurs éventuelles sont dans logs\api_stderr.log"
