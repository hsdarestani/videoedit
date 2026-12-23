# User guide and troubleshooting

## Installation

See `windows-release.md`. Install once, launch Ayman Video Studio from the Start menu. FFmpeg/FFprobe must be installed separately (the optional install helper uses WinGet). No Python installation is needed for a packaged build. For source development, run the setup and launch scripts.

## Production editor

Projects lists imported exercise IDs, instructor, collection, category and status. Assign metadata in the Edit inspector and use search/filter. Drop videos or import a folder; the originals remain untouched. Proxies store a smaller H.264 version for smooth playback. If a video is moved, restore it at its original path or import the new source into a project.

Video Studio uses a source monitor and timeline. Move the playhead and step frames; set In/Out or type exact times and use speed to ensure the output lasts 3–8 seconds. Use normalized crop (left/top/width/height), zoom, rotation and aspect; letterbox padding prevents stretching. Adjust color gently. Compare renders a real processed still; Preview edit renders a separate actual MP4 with corrections and overlays so you can watch it before final export. Drag trim handles or use precise time and frame controls. The mobile icon scales the comparison to a phone-width preview. Click Render frames after changing crop, corrections or phase choices. Until rendered, each phase displays a clearly labeled source thumbnail placeholder.

Tracking contains local visualization overlays, not a medical assessment. Landmark indices follow MediaPipe conventions; choosing joint/angle/path type sets an initial triplet. Use normalized manual points or keyframes where tracking is incorrect. Check Approve correctness annotation only after manual qualified review. Settings allows custom movement triplets for different exercises.

Text accepts five editable educational facts; time, position, color/font, safe margins, optional background and fade can be controlled. Keep text readable and put longer material in metadata only. In Brand Kit, import actual client logo and TTF/OTF and specify the internal font family name. Save and apply a brand to selected exercises. SVG support depends on the installed FFmpeg build; use a high-resolution transparent PNG when uncertain.

Batch queue: choose multiple exercise rows via checkboxes, select template and preset, analyze and export. Use few parallel workers (1–2 on the target machine), pause dispatch, cancel and retry. Low-confidence suggestions are not applied automatically. Manual trim and phase capture remain usable even with no detected pose.

Review: filter for low-confidence, pending or approved assets. Open Export, click an exercise to inspect both actual videos and three images, review warnings, verify text/crop/landmarks, and manually confirm approval. Reprocess after edits. Export manifest includes only currently approved assets. Do not approve commercial footage until client branding and instruction are verified.

## Troubleshooting

- **FFmpeg unavailable**: run the optional setup helper or install the external binary from a listed FFmpeg provider. Relaunch the app so updated PATH is visible.
- **No pose model**: check the bundled model; source development can run `python scripts/fetch_assets.py`. Manual editing and exports do not need a successful analysis.
- **GPU encoder fails**: Auto falls back to CPU. Set CPU explicitly if NVIDIA drivers or selected FFmpeg build lack NVENC.
- **Output too short/long**: adjust trim markers or speed until within 3–8 s.
- **Missing original**: ensure source path remains accessible; the proxy is not a replacement for the source.
- **Disk space**: Settings shows free space on the cache/export drives; choose a different folder. Expired previews can be cleaned. Do not delete the project database.
- **Interrupted run**: restart the app. Running jobs are returned to the queue. Failed jobs can be retried after reading logs.
- **Wrong text font / logo**: confirm the imported font family is correct and logo format supported. Validate real rendered frame, not only mobile brand mock preview.
- **Unexpected crop or weak tracking**: choose manual normalized crop, phase timestamps and overlays; check all three exported images and video.
- **SmartScreen**: development installer is unsigned; verify the checksum and source, and use the native Windows build workflow before commercial distribution.
