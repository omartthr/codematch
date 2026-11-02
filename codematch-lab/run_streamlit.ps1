$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv-recovery\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python sanal ortamı bulunamadı (.venv-recovery veya .venv)."
}

$env:PYTHONPATH = Join-Path $PSScriptRoot "src"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_HOME = Join-Path $PSScriptRoot ".runtime_cache\huggingface"
$env:HF_MODULES_CACHE = Join-Path $env:HF_HOME "modules"

& $python -m streamlit run streamlit_app.py

