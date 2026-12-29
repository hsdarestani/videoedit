# Validation status

Validation was performed in the Linux development environment against actual exercise footage from Wikimedia Commons. The original source SHA-256 values were checked and an FFmpeg decode succeeded for both files.

## Verified technical evidence

- The Python integration suite exercises import, duplicate-path detection, proxies, filmstrips, metadata, aspect-preserving geometry, real MediaPipe pose detection, distinct phase suggestions, queued processing, real H.264 and WebP/JPEG assets, color correction preview, tracking/text rendering, audio normalization on the portrait source, source integrity, approval, JSON/CSV manifests, persistence, failed-job retry and interrupted-job recovery.
- The React DOM interaction test invokes the real local Python backend (the Electron bridge is substituted in this test). It selects actual source footage, changes exposure through the inspector, renders three phase images, queues an export, verifies the MP4 exists and approves the render after review confirmation.
- The React/TypeScript build succeeded and generated the production local interface.
- Three technical variants were rendered from the actual licensed weighted squat source. Each package contains MP4, three source-derived WebP images, thumbnail, JSON settings/QA, combined image, and checksums documented in `sample/validation.json`. The output is 5.83 seconds. The guided and educational rendered frames were visually inspected. All three are pending review and have crop/visibility warnings due to test-source framing.
- NVIDIA hardware was not available in the test environment. Auto encoding fell back to libx264 and succeeded.
- Electron desktop startup on this restricted Linux cloud host was attempted but local GUI/socket access was blocked. The first native Windows CI workflow (run 51421528290) subsequently passed the packaged Electron startup and proxy playback smoke test with real sample footage. This is a Windows runner, not the target Windows 11/GTX 1650 SUPER computer.

## Release gates

Install and open the Windows candidate on Windows 11; run actual footage through GPU and CPU paths; visually inspect tracked overlays, frame accuracy, text readability, SVG logo and custom font handling; test dozens of mixed-format videos and interruption/recovery at scale; confirm storage and performance; complete exact native dependency/codec licensing and installer signing. Supply actual Ayman footage and real brand logo/color/font assets, then make three review samples for client approval. There is no client footage in this repository.

The included test samples deliberately remain unapproved. No automated pose estimate is a determination of medically correct movement.

## Batch load test

The optional `python scripts/stress_batch.py --count 24 --workers 2` generated 24/24 valid, fully decoded MP4 and three-image packages in roughly 38 seconds on this development host, with all outputs remaining pending review. Each input is a separate copy of the same licensed video: evidence for multi-process queue throughput and storage, not generalization to diverse motion or target-PC speed. See `sample/batch-validation.json`.

The first Windows Actions run passed dependency setup, pinned media acquisition, the six integration tests, the editor interaction test, the TypeScript build and native packaged worker startup. The installer, native desktop playback, sample exports, checksums and artifact upload all subsequently succeeded. [Verified Windows x64 artifact](https://github.com/hsdarestani/videoedit/actions/runs/51421528290/artifacts/17700642957). Version 0.1.1 additionally passes the local editor test for an actual rendered preview clip and tests that preview does not overwrite final export; Windows CI run 51422823068 also passed the build, native worker startup, desktop playback smoke test, technical samples, checksums and artifact upload. [Verified v0.1.1 Windows x64 artifact](https://github.com/hsdarestani/videoedit/actions/runs/51422823068/artifacts/17701995200).
