$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$logDir = Join-Path $root "logs"
$pidFile = Join-Path $env:TEMP "safeannonce_v3_pids.json"
$processes = @()

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Environnement virtuel introuvable : $venvPython"
}

New-Item -ItemType Directory -Force -Path $logDir | Out-Null

if (-not (Get-Process -Name "ollama" -ErrorAction SilentlyContinue)) {
    $ollama = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru
    $processes += [pscustomobject]@{ id = $ollama.Id; name = "ollama" }
}

& $venvPython (Join-Path $root "scripts\seed_mcp_db.py")

$api = Start-Process -FilePath $venvPython `
    -ArgumentList @("-m", "uvicorn", "src.api:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $root `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir "demo_api.log") `
    -RedirectStandardError (Join-Path $logDir "demo_api.err.log") `
    -PassThru
$processes += [pscustomobject]@{ id = $api.Id; name = "python" }

$streamlit = Start-Process -FilePath $venvPython `
    -ArgumentList @("-m", "streamlit", "run", "app\streamlit_app.py", "--server.address", "127.0.0.1", "--server.port", "8501") `
    -WorkingDirectory $root `
    -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir "demo_streamlit.log") `
    -RedirectStandardError (Join-Path $logDir "demo_streamlit.err.log") `
    -PassThru
$processes += [pscustomobject]@{ id = $streamlit.Id; name = "python" }

$processes | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $pidFile -Encoding UTF8

"DEMO_READY api=http://127.0.0.1:8000 streamlit=http://127.0.0.1:8501"
