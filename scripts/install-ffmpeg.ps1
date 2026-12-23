# Installs FFmpeg as a separate user-managed runtime dependency via WinGet.
# Intentionally not bundled in our executable: FFmpeg GPL/LGPL obligations
# depend on its exact build and codecs. No source footage is uploaded.
$ErrorActionPreference = 'Stop'
if ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    & ffmpeg -version | Select-Object -First 1
    & ffprobe -version | Select-Object -First 1
    Write-Host 'FFmpeg and FFprobe are already installed.'
    exit 0
}
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw 'WinGet is unavailable. Install Microsoft App Installer, or install FFmpeg and add its bin directory to PATH: https://ffmpeg.org/download.html#build-windows'
}
& winget install --id Gyan.FFmpeg --exact --source winget --accept-package-agreements --accept-source-agreements
if ($LASTEXITCODE -ne 0) { throw "FFmpeg installation failed with exit code $LASTEXITCODE." }
Write-Host 'FFmpeg installation completed. Close and reopen Ayman Video Studio and any terminal windows to refresh PATH.'
