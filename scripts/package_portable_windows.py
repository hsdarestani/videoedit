"""Stage a Windows x64 CPython runtime without needing a Windows host.

The native Windows workflow is the preferred verified release route.
This creates a packaging candidate only, never proof of Windows runtime support.
"""
import os,sys,subprocess,shutil,tempfile,urllib.request,zipfile,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/"engine-dist"; PY=DIST/"portable-python"; WORKER=DIST/"portable-worker"
VERSION="3.12.10"
URL=f"https://www.python.org/ftp/python/{VERSION}/python-{VERSION}-embed-amd64.zip"
def main():
    PY.mkdir(parents=True,exist_ok=True); WORKER.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp); archive=temp/"python.zip"
        urllib.request.urlretrieve(URL,archive)
        print("Python ZIP",hashlib.sha256(archive.read_bytes()).hexdigest())
        with zipfile.ZipFile(archive) as z: z.extractall(PY)
        args=[sys.executable,"-m","pip","download","--only-binary=:all:","--platform","win_amd64","--python-version","312","--implementation","cp","-d",str(temp)]
        requirements=[x for x in (ROOT/"engine/requirements.txt").read_text().splitlines() if x and not x.startswith(("pytest","pyinstaller"))]
        subprocess.run(args+requirements,check=True)
        wheels=list(temp.glob("*.whl")); subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps","--only-binary=:all:","--platform","win_amd64","--python-version","312","--no-compile","--target",str(PY/"Lib/site-packages"),*map(str,wheels)],check=True)
        (DIST/"portable-runtime-manifest.json").write_text(json.dumps({"python":VERSION,"python_sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),"wheels":{w.name:hashlib.sha256(w.read_bytes()).hexdigest() for w in wheels}},indent=2))
    (PY/"python312._pth").write_text("python312.zip\n.\nLib/site-packages\n../portable-worker\nimport site\n")
    for p in (ROOT/"engine").glob("*.py"): shutil.copy2(p,WORKER/p.name)
    print("Staged Windows x64 embedded runtime; Windows execution still needs verification.")
if __name__=="__main__": main()
