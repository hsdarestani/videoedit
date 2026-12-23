"""Package the local Python engine for Electron's native child-process boundary.

Run from the checkout with Python 3.12 and engine/requirements.txt installed.
The output is architecture-specific; build a Windows installer on Windows.
"""
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "engine" / "worker.py"
DIST = ROOT / "engine-dist"
BUILD = ROOT / "build" / "engine"


def main() -> int:
    if not ENTRY.is_file():
        raise SystemExit(f"Engine entry point missing: {ENTRY}")
    DIST.mkdir(exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--name", "ayman-engine", "--noupx",
        "--distpath", str(DIST), "--workpath", str(BUILD / "work"),
        "--specpath", str(BUILD), "--paths", str(ROOT),
        "--collect-all", "mediapipe", "--collect-binaries", "cv2",
        "--collect-data", "cv2", str(ENTRY),
    ]
    subprocess.run(command, cwd=ROOT, check=True)
    command_name = "ayman-engine.exe" if platform.system() == "Windows" else "ayman-engine"
    binary = DIST / "ayman-engine" / command_name
    if not binary.is_file() or binary.stat().st_size == 0:
        raise SystemExit(f"PyInstaller did not produce the native worker: {binary}")
    print(f"Native engine staged: {binary.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
