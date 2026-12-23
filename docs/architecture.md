# Architecture and production boundaries

## Choice

Electron + React/TypeScript was selected over a Tauri/Rust shell with a separate Python sidecar. Electron is larger on disk but provides predictable Chromium H.264 proxy playback, desktop file dialogs/drag-and-drop, a maintained Windows packaging path, and context-isolated IPC. Tauri would reduce shell overhead but introduces WebView2 differences and a Rust/toolchain integration layer; the target's 32 GB RAM makes an Electron renderer reasonable. Video decoding/encoding is handled by established FFmpeg/FFprobe executables; the editor never implements its own codec. Python SQLite stores metadata, edits, analyses, brands, jobs, review and project configuration with WAL. A single-instance desktop dispatches bounded independent worker processes. Each job persists state and logs, so restarting recovers interrupted work. FFmpeg NVENC is attempted where available with a CPU libx264 fallback. Pose runs via MediaPipe's local small model and OpenCV, with no paid inference service.

## Boundaries

- Electron main: project selection, restricted command bridge, registered media protocol and queue dispatcher. Renderer is sandboxed with no Node integration. No remote page is loaded. Preload exposes specific methods; all external media processing uses argv-only subprocesses.
- `engine/worker.py`: database schema, durable job queue, import, state and metadata, approval, manifests and preview commands. One JSON request/response per worker invocation. Worker stdout is JSON; diagnostic media logs go to stderr or persistent jobs.
- `engine/analysis.py`: sampled local landmarks, visibility, angle computation, camera motion heuristics, sharpness, exposure suggestions and configurable movement cycles. Phase estimation is a heuristic, not authoritative biomechanics. Manual phase selection and overlay correction remain available when a model fails.
- `engine/media.py`: metadata and source time stamps, proxies, filmstrips, non-distorting crop/scale/pad, color filters, actual low-resolution edited preview clips, ASS-based vector and timed text overlays, normalized tracking and keyframes, actual source frame extraction, encoding, decode verification, atomic export staging and warning generation.
- `src/`: editing application, project library, source monitor and frame navigation, phases, inspector, batch queue, brand profile, export comparison, settings.
- `scripts/`: pinned asset download/checksums, sample exports, Windows packaging, bundled notices and independent FFmpeg setup.
- `tests/` and `src/app.test.tsx`: integration tests executing real media and SQLite, plus editor interaction test invoking the real Python worker.

## Data

Project database `project.sqlite`, proxy/image cache, `brand/` imported logo/font copies and separate `exports/exercise_ID`. Source files are referenced by absolute path and never rewritten. Stable exercise IDs are generated on import; duplicate source paths are detected. Each edit increments a revision. Approval applies to a specific rendered revision and does not silently flow to later edits. Export packages are staged in a temporary directory, decoded and validated, then renamed into place. A previous successful output is kept if replacement fails. Interrupted processing is requeued at restart; expired previews and abandoned old stages are cleaned up.

## Tested versus outstanding

Core media, persistence, real test output, frontend logic and native Windows 0.1.0 playback were exercised. A 24-copy batch load test completed. Actual target-PC installation, real-user desktop UX, GPU encoding on GTX 1650 SUPER, diverse large collection load testing, cross-machine relocation of projects and unusual media formats remain release gates. Version 0.1.1 adds actual edited preview clips and is undergoing its own Windows build. Queue pause stops dispatch and permits already running jobs to finish; cancel terminates active FFmpeg work or checks between analysis frames. Automatic loop endpoint checking is advisory; it does not invent a seamless transition. Auto color is a conservative exposure suggestion; highlights/shadows/white balance remain manual. Stability/quality warnings are heuristic and require visual review. SVG decoding/font rendering depends on the chosen FFmpeg build and installed/bundled typefaces. Text templates are editable reused preset definitions. Image previews and overlays are rendered with the same core filters; effects such as deshake need manual visual validation on client footage.

## Licensing / security

The project ships no paid APIs, private source footage or invented client branding. The OpenCV distribution bundles native third-party libraries; before public commercial redistribution review exact corresponding source/codec requirements and sign the installer. Native Windows workflow and cross-compiled candidate are unsigned unless a publisher certificate is provided. Use the [third-party license review](dependency-licenses.md).
