# External runtimes

This project does **not** redistribute FFmpeg executables by default. Windows users with no FFmpeg/FFprobe installation can run `scripts/install-ffmpeg.ps1` once. The Windows validation workflow installs FFmpeg separately for testing. The desktop engine uses an external FFmpeg and FFprobe executable on `PATH`, or a supported explicit vendor path. Refer to [official FFmpeg download sources](https://ffmpeg.org/download.html#build-windows).

If a distributor chooses to package its own verified binaries here, place both `ffmpeg.exe` and `ffprobe.exe` in this directory. The exact build, upstream source and corresponding license notices must accompany those binaries as required by its configuration. Review FFmpeg's [license and legal considerations](https://ffmpeg.org/legal.html), including codec patent considerations, before commercial distribution. The out-of-process command interface does not remove distribution obligations for any binaries supplied.
