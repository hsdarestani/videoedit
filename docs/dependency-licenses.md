# Third-party license review

This inventory concerns upstream software/model licenses—not a grant of rights to Ayman's brand, likeness or exercise footage. Application source must not be published to a public repository without the owner's permission.

| Direct dependency | Upstream license and source |
|---|---|
| React / React DOM | [MIT](https://github.com/facebook/react/blob/main/LICENSE) |
| Electron | [MIT](https://github.com/electron/electron/blob/main/LICENSE), Chromium and bundled third-party notices must also ship |
| Lucide icons | [ISC / MIT notices](https://github.com/lucide-icons/lucide/blob/main/LICENSE) |
| OpenCV | [Apache-2.0](https://github.com/opencv/opencv/blob/5.x/LICENSE); installed Python wheels additionally bundle other libraries, including FFmpeg. Review each platform wheel's `LICENSE-3RD-PARTY.txt`. |
| MediaPipe | [Apache-2.0](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE) |
| Pose model | Apache-2.0 per [BlazePose GHUM model card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf). Exact model provenance, hash and license under `vendor/`. |
| NumPy | [BSD-3-Clause and bundled dependencies](https://github.com/numpy/numpy/blob/main/LICENSE.txt) |
| Pillow | [HPND / associated notices](https://github.com/python-pillow/Pillow/blob/main/LICENSE) |
| SQLite | [Public domain](https://www.sqlite.org/copyright.html) |
| PyInstaller | [GPL-2.0 commercial bundle exception, also Apache-2.0 for certain files](https://pyinstaller.org/en/stable/license.html). The application bundle still must comply with its own dependency licenses. |
| FFmpeg CLI | [LGPL-2.1 or later by default; optional elements may require GPL](https://ffmpeg.org/legal.html). Installed by the user from a separate package, not automatically redistributed by this application. |

Before creating a commercial release, generate the bundled dependency notices with `python scripts/collect_notices.py` after npm/Python dependency installation. `vendor/generated-notices/inventory.json` records installed runtime package versions and available notice files. Review any missing notices and separately review the actual native binaries (in particular `opencv-contrib-python`, NumPy/OpenBLAS, Pillow and Electron/Chromium) and the precise source distribution and license obligations of the selected build. Include any required corresponding source/offers and ensure all applicable notices actually appear in the installer. H.264 and other codecs may also raise patent/licensing obligations separate from copyright licensing. Consult the responsible commercial distributor's licensing review process before distribution.

The sample exercise assets have separate attribution and license records under `sample/source/`; no sample licence grants rights to Ayman client content.
