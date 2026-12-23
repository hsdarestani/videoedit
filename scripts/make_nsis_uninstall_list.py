"""Generate exact installed-file cleanup statements for optional NSIS cross-build."""
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument("app_directory",type=Path)
parser.add_argument("output_include",type=Path)
args=parser.parse_args()
base=args.app_directory.resolve()
if not (base/"Ayman Video Studio.exe").is_file(): raise SystemExit("Expected assembled app root")
def safe(p):
    rel=str(p.relative_to(base)).replace("/","\\")
    if any(c in rel for c in ('"','$','\n','\r')): raise ValueError(f"Invalid NSIS path: {rel}")
    return '$INSTDIR\\'+rel
files=[p for p in base.rglob("*") if p.is_file()]
dirs=sorted([p for p in base.rglob("*") if p.is_dir()],key=lambda p:len(p.parts),reverse=True)
args.output_include.write_text("\n".join([f'Delete "{safe(p)}"' for p in files]+[f'RMDir "{safe(p)}"' for p in dirs])+"\n",encoding="utf-8")
