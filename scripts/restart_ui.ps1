# Relance UNIQUEMENT l'interface Streamlit (port 8510) avec la bonne adresse d'API.
# Ne touche ni à l'API (8010), ni au MCP (8766), ni à la base de démo.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$old = Get-NetTCPConnection -LocalPort 8510 -State Listen -ErrorAction SilentlyContinue
foreach ($c in $old) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
$env:API_URL = "http://127.0.0.1:8010"
Start-Process -FilePath $py -ArgumentList @("-m", "streamlit", "run", "app\streamlit_app.py", "--server.address", "127.0.0.1", "--server.port", "8510", "--server.headless", "true") -WorkingDirectory $root -WindowStyle Hidden
"Interface relancée sur http://127.0.0.1:8510 (API_URL=$env:API_URL)"
