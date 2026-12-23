# Windows release and deployment

This application uses a locally packaged Electron interface and a native Windows Python worker. All editing takes place on the machine. An internet connection is needed initially to obtain the installer or install the separate FFmpeg dependency, not for rendering or pose analysis.

## Install on a Windows 11 computer

1. Download the `Ayman-Video-Studio-Windows-x64` artifact from a successful private repository **Windows validation and installer** workflow, extract it, and compare the installer SHA-256 hash with `SHA256SUMS.txt`.
2. If FFmpeg/FFprobe are not installed, open PowerShell in the extracted artifact folder and run `powershell -NoProfile -File .\install-ffmpeg.ps1`. This uses WinGet to install FFmpeg as an external program. If WinGet is unavailable, install FFmpeg from an [officially listed Windows build provider](https://ffmpeg.org/download.html#build-windows) and ensure its `bin` folder is on the user's `PATH`. Restart Explorer or sign out and back in if newly installed programs are not found.
3. Run the Ayman Video Studio installer `.exe` and select the installation directory. The app and its Python worker/model are packaged together; no separate Python install should be necessary.
4. Open Ayman Video Studio using its Start menu shortcut. In Settings, verify FFmpeg and FFprobe and test a small source video before bulk processing.

## Build and test from source on Windows

Prerequisites: Windows x64, Python 3.12, Node.js 22, FFmpeg/FFprobe and Git. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r engine/requirements.txt
npm ci
npm test
npm run build
python scripts/collect_notices.py
python scripts/package_engine.py
npm run dist:win -- --publish never
```

The native worker is generated under `engine-dist/ayman-engine/ayman-engine.exe` (and associated libraries). Electron packages it beneath the application's `resources/engine` directory. This is a one-directory PyInstaller build because native dependencies are easier to inspect, troubleshoot, and update that way. The model is packaged as a separate local resource. The NSIS installer is generated under `release/`.

## Current limitations and release gates

- Version 0.1.0 passed the Windows Actions build and native packaged playback test; the installer is available in [run 51421528290](https://github.com/hsdarestani/videoedit/actions/runs/51421528290). The newer version 0.1.1 has its own Windows validation run. Installation on the target Windows 11 machine remains a release gate.
- Optional NVIDIA acceleration depends on the exact FFmpeg build, GPU driver, and availability of `h264_nvenc`. The core workflow must remain usable with software encoding when NVIDIA encoding is unavailable. Verify both on the specified GTX 1650 SUPER PC.
- Installers are unsigned unless a publisher code-signing certificate has been configured. Windows SmartScreen may therefore display warnings; sign release packages with an appropriate publisher certificate before general distribution.
- FFmpeg is an external dependency, not part of our redistributed installer. This avoids shipping a third-party binary without its exact corresponding source/license materials. The OpenCV wheel may itself include FFmpeg libraries, requiring independent review. See `docs/dependency-licenses.md`, `vendor/README.md` and FFmpeg's [licensing guidance](https://ffmpeg.org/legal.html).
- A passing build is not sufficient proof of production readiness. An operator must check import, preview, export, recovery and GPU/CPU fallback on the actual target before processing commercial assets.

## Optional cross-build candidate

The native Windows Actions workflow is the supported path. A Linux-built Windows package may use the portable CPython/wheel stage instead of PyInstaller, but it does not establish Windows runtime correctness. Electron Builder's conventional NSIS cross-build requires Wine for uninstaller generation; do not mistake a partial setup executable for a valid installer. The optional custom NSIS recipe requires an exact generated file list from `scripts/make_nsis_uninstall_list.py` so uninstallation removes only installed files. Native Windows validation remains required.
