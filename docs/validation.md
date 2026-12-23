# Validation status

Validation was performed in the Linux development environment against actual exercise footage from Wikimedia Commons. The original source SHA-256 values were checked and an FFmpeg decode succeeded for both files.

## Verified technical evidence

- The Python integration suite exercises import, duplicate-path detection, proxies, filmstrips, metadata, aspect-preserving geometry, real MediaPipe pose detection, distinct phase suggestions, queued processing, real H.264 and WebP/JPEG assets, color correction preview, tracking/text rendering, audio normalization on the portrait source, source integrity, approval, JSON/CSV manifests, persistence, failed-job retry and interrupted-job recovery.
- The React DOM interaction test invokes the real local Python backend (the Electron bridge is substituted in this test). It selects actual source footage, changes exposure through the inspector, renders three phase images, queues an export, verifies the MP4 exists and approves the render after review confirmation.
- The React/TypeScript build succeeded and generated the production local interface.
- Three technical variants were rendered from the actual licensed weighted squat source. Each package contains MP4, three source-derived WebP images, thumbnail, JSON settings/QA, combined image, and checksums documented in `sample/validation.json`. The output is 5.83 seconds. The guided and educational rendered frames were visually inspected. All three are pending review and have crop/visibility warnings due to test-source framing.
- NVIDIA hardware was not available in the test environment. Auto encoding fell back to libx264 and succeeded.
- Electron desktop startup on this restricted Linux cloud host was attempted but local GUI/socket access was blocked. The Windows CI workflow includes native Electron startup and proxy playback smoke test. These have not yet been run on the target Windows computer.

## Release gates

Install and open the Windows candidate on Windows 11; run actual footage through GPU and CPU paths; visually inspect tracked overlays, frame accuracy, text readability, SVG logo and custom font handling; test dozens of mixed-format videos and interruption/recovery at scale; confirm storage and performance; complete exact native dependency/codec licensing and installer signing. Supply actual Ayman footage and real brand logo/color/font assets, then make three review samples for client approval. There is no client footage in this repository.

The included test samples deliberately remain unapproved. No automated pose estimate is a determination of medically correct movement.
