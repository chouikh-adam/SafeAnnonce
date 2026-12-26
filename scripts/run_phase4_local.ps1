$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$ports = @(8010, 8510, 8766)

foreach ($port in $ports) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $port déjà occupé ; aucune action effectuée."
    }
}

Remove-Item Env:QDRANT_URL -ErrorAction SilentlyContinue
$env:MCP_TRANSPORT = "streamable-http"
$env:MCP_HOST = "127.0.0.1"
$env:MCP_PORT = "8766"
$env:MCP_URL = "http://127.0.0.1:8766/mcp"
$env:API_URL = "http://127.0.0.1:8010"

& $py (Join-Path $root "scripts\seed_mcp_db.py") --force

$mcp = Start-Process -FilePath $py -ArgumentList @("-m", "mcp_server") -WorkingDirectory $root -WindowStyle Hidden -PassThru
$api = Start-Process -FilePath $py -ArgumentList @("-m", "uvicorn", "src.api:app", "--host", "127.0.0.1", "--port", "8010") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $root "logs\api_stdout.log") -RedirectStandardError (Join-Path $root "logs\api_stderr.log")
$ui = Start-Process -FilePath $py -ArgumentList @("-m", "streamlit", "run", "app\streamlit_app.py", "--server.address", "127.0.0.1", "--server.port", "8510", "--server.headless", "true") -WorkingDirectory $root -WindowStyle Hidden -PassThru

$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:8010/health" -TimeoutSec 3
        if ($health.status -eq "ok") {
            $ready = $true
            break
        }
    } catch {
        continue
    }
}

if (-not $ready) {
    Stop-Process -Id $mcp.Id, $api.Id, $ui.Id -Force -ErrorAction SilentlyContinue
    throw "API non disponible après 60 s ; processus locaux arrêtés."
}

"Phase 4 locale prête : api=8010 ui=8510 mcp=8766 pid=$($api.Id),$($ui.Id),$($mcp.Id)"
