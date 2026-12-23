"""Collect installed runtime dependency license and attribution files for packaging.

Python notice inventory follows installed metadata; JavaScript inventory follows
production paths recorded in package-lock.json. This is a notice inventory, not
an automated determination of legal compliance.
"""
from __future__ import annotations

from importlib import metadata
import json
from pathlib import Path
import shutil
import sys

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ("LICENSE", "LICENCE", "NOTICE", "COPYING", "COPYRIGHT")
PY_ROOTS = ("mediapipe", "opencv-contrib-python", "numpy", "Pillow")


def is_notice(path: Path) -> bool:
    return path.name.upper().startswith(PREFIXES) and path.is_file()


def copy_record(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def python_notices(out: Path) -> list[dict[str, object]]:
    pending = list(PY_ROOTS)
    visited: set[str] = set()
    results = []
    while pending:
        name = canonicalize_name(pending.pop())
        if name in visited:
            continue
        visited.add(name)
        dist = metadata.distribution(name)
        destination = out / f"{name}-{dist.version}"
        notices = []
        for entry in dist.files or []:
            relative = Path(str(entry))
            if relative.is_absolute() or ".." in relative.parts:
                continue
            source = Path(dist.locate_file(entry))
            if is_notice(source):
                copy_record(source, destination / relative)
                notices.append(str(relative))
        for raw in dist.requires or []:
            req = Requirement(raw)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                pending.append(req.name)
        results.append({"package": name, "version": dist.version,
                        "license": dist.metadata.get("License-Expression", dist.metadata.get("License", "unspecified")),
                        "notices": sorted(notices)})
    for filename in ("LICENSE", "LICENSE.txt", "LICENSE.rst"):
        path = Path(sys.base_prefix) / filename
        if path.is_file():
            copy_record(path, out / "python" / filename)
    return sorted(results, key=lambda x: str(x["package"]))


def javascript_notices(out: Path) -> list[dict[str, object]]:
    packages = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    results = []
    for relative, lock in sorted(packages.items()):
        if not relative or lock.get("dev") or lock.get("link"):
            continue
        path = ROOT / relative
        if not (path / "package.json").is_file():
            if lock.get("optional"):
                continue
            raise RuntimeError(f"Missing installed production package: {relative}")
        package = json.loads((path / "package.json").read_text(encoding="utf-8"))
        destination = out / relative.replace("node_modules/", "")
        notices = []
        for child in path.iterdir():
            if is_notice(child):
                copy_record(child, destination / child.name)
                notices.append(child.name)
        results.append({"package": package.get("name"), "version": package.get("version"),
                        "license": package.get("license", "unspecified"), "notices": sorted(notices)})
    # Electron's own license and Chromium notices come from the version-specific
    # binary distribution. Electron-builder also keeps these in installed builds.
    electron = ROOT / "node_modules" / "electron" / "dist"
    if electron.is_dir():
        for child in electron.iterdir():
            if is_notice(child):
                copy_record(child, out / "electron-runtime" / child.name)
    return results


def main() -> int:
    out = ROOT / "vendor" / "generated-notices"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    inventory = {"python": python_notices(out / "python"),
                 "javascript": javascript_notices(out / "javascript")}
    (out / "inventory.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    print(f"Runtime notice inventory: {out.relative_to(ROOT)}")
    for ecosystem, packages in inventory.items():
        missing = [p["package"] for p in packages if not p["notices"]]
        if missing:
            print(f"Review {ecosystem} distributions without separate notices: {', '.join(map(str, missing))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
