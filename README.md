# Ayman Video Studio

Local-first desktop exercise-video production. Import real videos, inspect sampled pose analysis and repetition suggestions, edit non-destructively, render short H.264 demonstrations and three actual source-derived stills, and review exports before approving them. No mandatory paid API, account or cloud inference.

**Release status: 0.1.1 development / validation candidate.** The local media pipeline and editor interaction tests have passed on Linux using licensed real test footage. Versions 0.1.0 and 0.1.1 passed the native Windows runner build and desktop playback smoke test. Installation and NVENC on the specified Windows 11 / GTX 1650 SUPER computer still require verification. Version 0.1.1 adds rendered video previews, draggable trim handles and review filters. This is not a claim that every requested advanced operation is production validated. This is not a claim that every requested advanced operation is production validated.

## Quick start (Windows development)

Prerequisites: Python 3.12 x64, Node 22+, FFmpeg and FFprobe on PATH. The application uses a locally stored pose model. One-time setup:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r engine/requirements.txt
npm ci
python scripts/fetch_assets.py
npm run build
npm start
```

Or use the included launch/setup scripts. FFmpeg is an external dependency so the exact build's license and codec obligations are not hidden in the installer. After setup the editing and inference are offline. Use the private/public GitHub Actions Windows workflow to build the installer and read [Windows deployment](docs/windows-release.md).

## Workflow

1. Open a project folder; import videos or a folder from Import, or drop files into the app. A cache stores H.264 proxies and contact sheets. The SQLite database retains source paths; source files are never overwritten.
2. Select a video in Video Studio. Use Space to play/pause, ←/→ to step source timestamps, I/O to mark trim. Select preset, transform and color controls. Source proxy playback is distinct from the actual processed still in Compare; Preview edit renders and plays a low-resolution edited MP4 without approving or replacing the final asset.
3. Analyze with the local MediaPipe model and exercise template. Inspect confidence and suggested beginning/middle/end. Correct every decision manually when necessary. Use the playhead to replace phase frames.
4. Add optional tracked landmarks, angle guides, movement trails or text. Change landmark IDs, manual coordinates and keyframes. Do not use correctness annotations until a qualified reviewer approves them. Add verified German educational text or store longer facts as metadata.
5. Configure brand assets, reusable presets and export settings. Render an H.264 MP4 plus three WebP stills, thumbnail and JSON metadata. Default 1080p / 30 fps / muted. Every output remains pending review.
6. In Batch Processing, select exercises, apply a preset and queue analysis/export. Pause dispatch, cancel and retry jobs. Review logs. In Export, compare source and actual render, check warnings and approve or reject. Only approved current revisions enter JSON/CSV manifests.

## Validate

```bash
python scripts/fetch_assets.py
python -m pytest -q
npm run test:ui
npm run build
python scripts/validate_samples.py
```

The sample script generates three technical variants from FitnessScape's CC BY 3.0 exercise clip. See [source attribution](sample/source/LICENSE-and-attribution.md). These are not client-approved samples and must not be used as Ayman's production videos.

## Architecture / documentation

- [Technical architecture and feature status](docs/architecture.md)
- [User guide and troubleshooting](docs/user-guide.md)
- [Windows installer and release](docs/windows-release.md)
- [Dependencies and licensing](docs/dependency-licenses.md)
- [Validation results and outstanding checks](docs/validation.md)
- [Sample licensing](sample/source/LICENSE-and-attribution.md)

No final logo, client color palette, typography or medical instruction is invented. Supply actual client video and brand material for first commercial samples.
