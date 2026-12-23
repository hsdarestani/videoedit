$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Install Python 3.12 x64 first.' }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Install Node.js LTS first.' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { & "$PSScriptRoot\scripts\install-ffmpeg.ps1" }
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r engine/requirements.txt
& .\.venv\Scripts\python.exe scripts/fetch_assets.py
npm ci
npm run build
Write-Host 'Setup finished. Launch using Launch-Ayman-Studio.cmd.'
