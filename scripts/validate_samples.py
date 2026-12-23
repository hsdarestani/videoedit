"""Generate documented test assets using actual reusable footage, not client footage."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from worker import Project
from media import probe
BASE=Path(__file__).resolve().parents[1]
p=Project(BASE/"sample/work"); imported=p.import_paths([str(BASE/"sample/source/weighted-squat.webm")]); a=imported["imported"][0]; id=a["id"]
if not a["analysis"]:
    j=p.enqueue({"ids":[id],"kind":"analyze","template":"squat"})[0]; p.runjob(j)
a=p.asset(id); shared={**a["edit"],**a["analysis"]["suggestion"],"resolution":720,"imageWidth":720,"combinedPreview":True,"encoder":"auto", "exposure":.035,"contrast":1.04,"saturation":1.02}
variants={"clean": {"preset":"Clean Exercise","overlays":[],"facts":[]}, "guided":{"preset":"Guided Exercise","overlays":[{"type":"angle","joints":[23,25,27],"color":"#5BD7C9","enabled":True}],"facts":[]}, "educational":{"preset":"Educational Exercise","overlays":[],"facts":[{"text":"Kniebeuge · Bewegungsphase","start":.5,"end":2.8,"background":True,"animate":True},{"text":"Technische Vorschau","start":3.2,"end":5.4,"background":True,"animate":True}]}}
summary={}
for name,variant in variants.items():
    p.save({"id":id,"edit":{**shared,**variant},"name":"Weighted squat · technical validation","category":"Strength","instructor":"FitnessScape (test footage)"})
    j=p.enqueue({"ids":[id],"kind":"export","output":str(BASE/"sample/exports"/name)})[0]
    result=p.runjob(j)
    if "error" in result: raise RuntimeError(result)
    summary[name]={"folder":str(Path(result["folder"]).relative_to(BASE)),"duration":result["metadata"]["duration"],"qa":result["metadata"]["qa"],"files":{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(result["folder"]).iterdir()}}
    print(name,summary[name]["duration"],summary[name]["qa"]["encoder"],summary[name]["qa"]["warnings"],flush=True)
(BASE/"sample/validation.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
