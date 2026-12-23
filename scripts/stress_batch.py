"""Optional load test: duplicate licensed source to exercise the actual queue, not accuracy diversity."""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,shutil,sys,tempfile,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from worker import Project

def execute(pair):
    root,job=pair
    result=Project(root).runjob(job)
    return (job, bool(result and "error" not in result), result.get("error","") if result else "No result")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--count",type=int,default=24)
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ayman-batch-") as directory:
        folder=Path(directory); source=ROOT/"sample/source/weighted-squat.webm"
        inputs=folder/"inputs";inputs.mkdir()
        for i in range(args.count): shutil.copy2(source,inputs/f"exercise-{i:03}.webm")
        p=Project(folder/"project")
        imported=p.import_paths([str(inputs)])
        if imported["errors"]: raise RuntimeError(imported["errors"])
        ids=[a["id"] for a in imported["imported"]]
        for id in ids: p.save({"id":id,"edit":{"out":3.4,"phases":[0,1.7,3.3],"resolution":360,"imageWidth":360,"bitrate":1200,"encoder":"libx264"}})
        p.settings({"parallel":args.workers}); jobs=p.enqueue({"ids":ids,"kind":"export"})
        succeeded=[]
        with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as executor:
            for job,ok,error in executor.map(execute,[(str(p.root),j) for j in jobs]):
                if not ok: raise RuntimeError(f"{job}: {error}")
                succeeded.append(job); print(f"{len(succeeded)}/{len(jobs)}",flush=True)
        for id in ids:
            a=p.asset(id); assert a["review"]=="pending" and a["output"]["metadata"]["qa"]["decoded"]
        report={"input_count":len(ids),"workers":args.workers,"exports_successful":len(succeeded),"elapsed_seconds":round(time.monotonic()-start,2),"note":"Identical copies of a legally reusable source validate scheduling and export throughput, not diverse exercises or pose accuracy."}
        print(json.dumps(report),flush=True)
        (ROOT/"sample/batch-validation.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__": main()
