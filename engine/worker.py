"""One-shot JSON IPC worker. Each operation is local and project-scoped."""
from __future__ import annotations
import argparse, csv, json, os, re, sqlite3, sys, time, traceback, uuid, shutil, tempfile
from pathlib import Path
import media
from media import ass_filter,probe,make_proxy,normalize_edit,DEFAULT_EDIT,render_package,VIDEO_EXTS,base_filters,make_ass,ff

def dumps(x): return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def loads(x): return json.loads(x) if x else None
def now(): return time.time()
class Project:
    def __init__(self,root):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.root/"project.sqlite",timeout=30)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL"); self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, name TEXT NOT NULL, category TEXT NOT NULL DEFAULT '', instructor TEXT NOT NULL DEFAULT '', collection TEXT NOT NULL DEFAULT '', meta TEXT NOT NULL, edit TEXT NOT NULL, analysis TEXT, review TEXT NOT NULL DEFAULT 'pending', output TEXT, revision INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, cache TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id), kind TEXT NOT NULL, status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0, message TEXT NOT NULL DEFAULT '', log TEXT NOT NULL DEFAULT '', created REAL NOT NULL, started REAL, ended REAL, payload TEXT NOT NULL DEFAULT '{}', cancel INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS brands(id TEXT PRIMARY KEY,name TEXT NOT NULL, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS presets(name TEXT PRIMARY KEY, data TEXT NOT NULL);
        """)
        defaults={"name":self.root.name,"paused":False,"parallel":1,"exportDir":str(self.root/"exports"),"cacheDir":str(self.root/"cache"),"movementTemplate":{"joints":[[23,25,27],[24,26,28]],"phase":"min-angle"}}
        for k,v in defaults.items(): self.db.execute("INSERT OR IGNORE INTO config VALUES(?,?)",(k,dumps(v)))
        for k,v in {"Clean Exercise":{},"Guided Exercise":{"overlays":[{"type":"angle","joints":[23,25,27],"enabled":True}]},"Educational Exercise":{"facts":[]},"Combined Exercise":{"overlays":[{"type":"joint","joints":[25],"enabled":True}],"facts":[]}}.items():
            self.db.execute("INSERT OR IGNORE INTO presets VALUES(?,?)",(k,dumps(v)))
        self.db.commit()
    def cfg(self): return {r["key"]:loads(r["value"]) for r in self.db.execute("SELECT * FROM config")}
    def settings(self,data):
        for k,v in data.items():
            if k not in ("name","paused","parallel","exportDir","cacheDir","movementTemplate"): continue
            if k=="parallel": v=max(1,min(4,int(v)))
            if k in ("exportDir","cacheDir"): v=str(Path(v).expanduser().resolve())
            self.db.execute("INSERT OR REPLACE INTO config VALUES(?,?)",(k,dumps(v)))
        self.db.commit(); return self.cfg()
    def asset(self,id,full=True):
        row=self.db.execute("SELECT * FROM assets WHERE id=?",(id,)).fetchone()
        if not row: raise ValueError("Exercise not found")
        d=dict(row)
        for k in ("meta","edit","analysis","output","cache"): d[k]=loads(d[k])
        if not full:
            if d["analysis"]: d["analysis"]={k:v for k,v in d["analysis"].items() if k!="samples"}
            d["meta"]={k:v for k,v in d["meta"].items() if k!="timestamps"}
        return d
    def state(self):
        cfg=self.cfg()
        disk={}
        for k in ("cacheDir","exportDir"):
            target=Path(cfg[k])
            while not target.exists() and target!=target.parent: target=target.parent
            try: usage=shutil.disk_usage(target); disk[k]={"free":usage.free,"total":usage.total}
            except OSError: pass
        return {"config":cfg,"disk":disk,"assets":[self.asset(r["id"],False) for r in self.db.execute("SELECT id FROM assets ORDER BY created")],"jobs":[dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT 1000")],"brands":[{**dict(r),"data":loads(r["data"])} for r in self.db.execute("SELECT * FROM brands")],"presets":[{**dict(r),"data":loads(r["data"])} for r in self.db.execute("SELECT * FROM presets")]}
    def import_paths(self,paths):
        result=[]; errors=[]; inputs=[]
        for value in paths:
            p=Path(value).expanduser().resolve()
            if p.is_dir(): inputs.extend(x for x in p.rglob("*") if x.is_file() and x.suffix.lower() in VIDEO_EXTS and not any(x.is_relative_to(Path(self.cfg()[key]).resolve()) for key in ("cacheDir","exportDir")))
            elif p.is_file(): inputs.append(p)
            else: errors.append({"file":str(p),"error":"Path is unavailable"})
        for p in list(dict.fromkeys(inputs)):
            if p.suffix.lower() not in VIDEO_EXTS: errors.append({"file":str(p),"error":"Unsupported video extension"}); continue
            existing=self.db.execute("SELECT id FROM assets WHERE path=?",(str(p),)).fetchone()
            if existing: result.append(self.asset(existing["id"],False)); continue
            try:
                meta=probe(p,True)
                id="exercise_"+uuid.uuid4().hex[:12]
                e={**DEFAULT_EDIT,"out":min(meta["duration"],6),"phases":[0,min(meta["duration"],6)/2,max(0,min(meta["duration"],6)-1/meta["fps"])]}
                folder=Path(self.cfg()["cacheDir"])/id
                cache=make_proxy(p,folder,meta)
                self.db.execute("INSERT INTO assets(id,path,name,meta,edit,created,cache) VALUES(?,?,?,?,?,?,?)",(id,str(p),p.stem,dumps(meta),dumps(e),now(),dumps(cache)))
                self.db.commit(); result.append(self.asset(id,False))
            except Exception as e: errors.append({"file":str(p),"error":str(e)})
        return {"imported":result,"errors":errors}
    def save(self,data):
        a=self.asset(data["id"])
        edit=normalize_edit({**a["edit"],**data.get("edit",{})},a["meta"])
        for k in ("name","category","instructor","collection"): a[k]=str(data.get(k,a[k]))[:200]
        changed=edit!=a["edit"] or any(a[k]!=self.asset(a["id"])[k] for k in ("name","category","instructor","collection"))
        if changed:
            if a["review"]=="approved": a["review"]="pending"
            self.db.execute("UPDATE assets SET name=?,category=?,instructor=?,collection=?,edit=?,review=?,revision=revision+1 WHERE id=?",(a["name"],a["category"],a["instructor"],a["collection"],dumps(edit),a["review"],a["id"]))
            self.db.commit()
        return self.asset(a["id"])
    def enqueue(self,data):
        kind=data["kind"]
        if kind not in ("analyze","export"): raise ValueError("Unknown job")
        ids=data["ids"]; created=[]
        for id in ids:
            self.asset(id)
            existing=self.db.execute("SELECT id FROM jobs WHERE asset_id=? AND kind=? AND status IN ('queued','running')",(id,kind)).fetchone()
            if existing: created.append(existing["id"]); continue
            jid=uuid.uuid4().hex; payload={k:v for k,v in data.items() if k not in ("ids","kind")}
            self.db.execute("INSERT INTO jobs(id,asset_id,kind,status,created,payload) VALUES(?,?,?,?,?,?)",(jid,id,kind,"queued",now(),dumps(payload))); created.append(jid)
        self.db.commit(); return created
    def dispatch(self):
        config=self.cfg()
        if config["paused"]: return []
        rows=list(self.db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created"))
        running=self.db.execute("SELECT count(*) FROM jobs WHERE status='running'").fetchone()[0]
        return [r["id"] for r in rows[:max(0,config["parallel"]-running)]]
    def runjob(self,id):
        self.db.execute("BEGIN IMMEDIATE")
        row=self.db.execute("SELECT * FROM jobs WHERE id=? AND status='queued'",(id,)).fetchone()
        if not row: self.db.rollback(); return None
        self.db.execute("UPDATE jobs SET status='running',started=?,cancel=0 WHERE id=?",(now(),id)); self.db.commit()
        job=dict(row); a=self.asset(job["asset_id"]); payload=loads(job["payload"]); start=now()
        def cancel():
            return bool(self.db.execute("SELECT cancel FROM jobs WHERE id=?",(id,)).fetchone()[0])
        def progress(n,msg):
            self.db.execute("UPDATE jobs SET progress=?,message=?,log=log||? WHERE id=?",(n,msg,f"{time.strftime('%H:%M:%S')} {msg}\n",id)); self.db.commit()
        media.RUN_CANCEL=cancel
        try:
            if job["kind"]=="analyze":
                from analysis import analyze
                result=analyze(a,payload.get("template","generic"),progress,cancel)
                self.db.execute("UPDATE assets SET analysis=? WHERE id=?",(dumps(result),a["id"]))
                # Suggest, never auto-approve, and don't overwrite existing manual edits.
                if payload.get("applySuggestion") and a["revision"]==0 and result["confidence"]>=.65:
                    edit={**a["edit"],**result["suggestion"],**(result.get("colorSuggestion",{}) if payload.get("autoColor") else {})}
                    self.db.execute("UPDATE assets SET edit=?,revision=revision+1,review='pending' WHERE id=?",(dumps(normalize_edit(edit,a["meta"])),a["id"]))
            else:
                result=render_package(a,a["edit"],a["analysis"] or {},payload.get("output") or self.cfg()["exportDir"],progress,cancel)
                result["revision"]=a["revision"]
                self.db.execute("UPDATE assets SET output=?,review='pending' WHERE id=?",(dumps(result),a["id"]))
            self.db.execute("UPDATE jobs SET status='complete',progress=100,ended=?,message=?,log=log||? WHERE id=?",(now(),"Complete; review required",f"Completed in {now()-start:.1f}s\n",id)); self.db.commit()
            return result
        except Exception as exc:
            status="cancelled" if isinstance(exc,InterruptedError) or cancel() else "failed"
            self.db.execute("UPDATE jobs SET status=?,ended=?,message=?,log=log||? WHERE id=?",(status,now(),str(exc)[:800],traceback.format_exc()[-8000:],id)); self.db.commit()
            return {"error":str(exc),"status":status}
        finally: media.RUN_CANCEL=None
    def recover(self):
        count=self.db.execute("UPDATE jobs SET status='queued',progress=0,started=NULL,ended=NULL,cancel=0,message='Recovered after interruption',log=log||'Recovered after interruption\n' WHERE status='running'").rowcount
        self.db.commit()
        self.cleanup()
        return count
    def cleanup(self):
        cfg=self.cfg(); removed=0; root=Path(cfg["exportDir"])
        for p in root.glob(".render-*"):
            if p.is_dir() and time.time()-p.stat().st_mtime>60*60: shutil.rmtree(p,ignore_errors=True); removed+=1
        for p in Path(cfg["cacheDir"]).glob("*/preview/*.webp"):
            if time.time()-p.stat().st_mtime>7*86400: p.unlink(missing_ok=True);removed+=1
        for p in Path(cfg["cacheDir"]).glob("*/preview-clips/*"):
            if p.is_dir() and time.time()-p.stat().st_mtime>86400: shutil.rmtree(p,ignore_errors=True);removed+=1
        return removed
    def cancel(self,id):
        self.db.execute("UPDATE jobs SET cancel=1,status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END,ended=CASE WHEN status='queued' THEN ? ELSE ended END,message='Cancellation requested' WHERE id=? AND status IN ('queued','running')",(now(),id)); self.db.commit(); return True
    def retry(self,id):
        self.db.execute("UPDATE jobs SET status='queued',progress=0,started=NULL,ended=NULL,cancel=0,message='Retry queued' WHERE id=? AND status IN ('failed','cancelled')",(id,)); self.db.commit(); return True
    def review(self,data):
        status=data["status"]
        if status not in ("approved","rejected","pending"): raise ValueError("Invalid review status")
        for id in data["ids"]:
            a=self.asset(id)
            if status=="approved" and (not a["output"] or a["output"].get("revision")!=a["revision"]): raise ValueError("Export current edit before approval")
            if a["output"]:
                folder=Path(a["output"]["folder"]); record=a["output"]["metadata"]
                if status=="approved":
                    required=[record["video_path"],record["thumbnail_path"],*record["image_paths"].values()]
                    if not all((folder/p).is_file() for p in required): raise ValueError("Missing export asset")
                    if record["qa"]["warnings"] and not data.get("acknowledgeWarnings"): raise ValueError("Explicitly acknowledge quality warnings before approval")
                record["review_status"]=status; target=folder/"metadata.json"; temporary=folder/"metadata.json.tmp"
                temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8"); temporary.replace(target)
                self.db.execute("UPDATE assets SET review=?,output=? WHERE id=?",(status,dumps(a["output"]),id))
            else: self.db.execute("UPDATE assets SET review=? WHERE id=?",(status,id))
        self.db.commit(); return True
    def manifest(self,data):
        root=Path(data.get("output") or self.cfg()["exportDir"]); root.mkdir(parents=True,exist_ok=True)
        records=[]
        for r in self.db.execute("SELECT id FROM assets WHERE review='approved'"):
            a=self.asset(r["id"]); o=a["output"]
            if not o or o.get("revision")!=a["revision"]: continue
            if Path(o["folder"]).parent.resolve()!=root.resolve(): continue
            record={**o["metadata"],"folder":a["id"]}; records.append(record)
        (root/"manifest.json").write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding="utf-8")
        with (root/"manifest.csv").open("w",encoding="utf-8-sig",newline="") as f:
            fields=["exercise_id","exercise_name","instructor","collection","category","duration","video_path","start","middle","end","thumbnail_path","educational_facts","review_status"]
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
            for r in records: w.writerow({**{k:r.get(k,"") for k in fields},"video_path":r["folder"]+"/"+r["video_path"],"thumbnail_path":r["folder"]+"/"+r["thumbnail_path"],**{k:r["folder"]+"/"+v for k,v in r["image_paths"].items()},"educational_facts":dumps(r["educational_facts"])})
        return {"count":len(records),"folder":str(root)}
    def brand(self,data):
        id=data.get("id") or uuid.uuid4().hex; brand=dict(data.get("data",{}))
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",id): raise ValueError("Invalid brand ID")
        dest=self.root/"brand"/id; dest.mkdir(parents=True,exist_ok=True)
        for k in ("logo","fontFile"):
            if brand.get(k):
                src=Path(brand[k]).resolve()
                if not src.is_file(): raise ValueError("Brand asset unavailable: "+str(src))
                target=dest/(k+src.suffix.lower())
                if src!=target.resolve(): shutil.copy2(src,target)
                brand[k]=str(target)
        self.db.execute("INSERT OR REPLACE INTO brands VALUES(?,?,?)",(id,str(data["name"])[:120],dumps(brand))); self.db.commit(); return id
    def preset(self,data):
        self.db.execute("INSERT OR REPLACE INTO presets VALUES(?,?)",(str(data["name"])[:120],dumps({k:v for k,v in data["data"].items() if k not in ("in","out","phases")}))); self.db.commit(); return True
    def previewclip(self,data):
        """Generate a low-resolution actual edited video, independent from final export/review."""
        a=self.asset(data["id"])
        e=normalize_edit({**a["edit"],**data.get("edit",{})},a["meta"])
        e["resolution"]=min(480,e["resolution"]); e["imageWidth"]=min(320,e["imageWidth"])
        e["bitrate"]=min(1800,e["bitrate"]); e["combinedPreview"]=False
        folder=Path(self.cfg()["cacheDir"])/a["id"]/"preview-clips"/uuid.uuid4().hex
        result=render_package(a,e,a["analysis"] or {},folder)
        old=sorted(folder.parent.iterdir(),key=lambda x:x.stat().st_mtime,reverse=True)[3:]
        for item in old:
            if item.is_dir(): shutil.rmtree(item,ignore_errors=True)
        return result
    def preview(self,data):
        a=self.asset(data["id"]); e=normalize_edit({**a["edit"],**data.get("edit",{})},a["meta"])
        t=max(0,min(a["meta"]["duration"]-1/a["meta"]["fps"],float(data["t"])))
        e["imageWidth"]=min(e["imageWidth"],720)
        folder=Path(self.cfg()["cacheDir"])/a["id"]/"preview"; folder.mkdir(parents=True,exist_ok=True)
        f,g=base_filters(a["meta"],e,True)
        path=folder/(uuid.uuid4().hex+".webp")
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            temp=Path(temp); ass=temp/"overlay.ass"
            if make_ass(ass,g,e,a["analysis"] or {},image_t=t,preview_frame=bool(data.get("includeFacts"))): f.append(ass_filter(temp,"overlay.ass",e))
            ia=["-ss",str(t),"-i",a["path"]]; logo=e.get("brand",{}).get("logo")
            if logo and Path(logo).is_file():
                ia+=["-i",logo,"-filter_complex",f"[0:v]{','.join(f)}[base];[1:v]scale={max(24,int(g['ow']*.12))}:-2[logo];[base][logo]overlay=W-w-W*.035:H-h-H*.035[v]","-map","[v]"]
            else: ia+=["-vf",",".join(f)]
            ff([*ia,"-frames:v","1","-quality","88",path],cwd=temp)
        for p in sorted(folder.glob("*.webp"),key=lambda x:x.stat().st_mtime,reverse=True)[20:]: p.unlink(missing_ok=True)
        return str(path)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--project",required=True); parser.add_argument("command"); parser.add_argument("payload",nargs="?",default="{}")
    args=parser.parse_args(); data=json.loads(args.payload)
    p=Project(args.project)
    commands={"state":lambda:p.state(),"get":lambda:p.asset(data["id"]),"import":lambda:p.import_paths(data["paths"]),"save":lambda:p.save(data),"settings":lambda:p.settings(data),"enqueue":lambda:p.enqueue(data),"dispatch":lambda:p.dispatch(),"runjob":lambda:p.runjob(data["id"]),"recover":lambda:p.recover(),"cleanup":lambda:p.cleanup(),"cancel":lambda:p.cancel(data["id"]),"retry":lambda:p.retry(data["id"]),"review":lambda:p.review(data),"manifest":lambda:p.manifest(data),"brand":lambda:p.brand(data),"preset":lambda:p.preset(data),"preview":lambda:p.preview(data),"previewclip":lambda:p.previewclip(data)}
    try:
        if args.command not in commands: raise ValueError("Unsupported command")
        print(dumps({"ok":True,"data":commands[args.command]()}),flush=True)
    except Exception as exc:
        print(dumps({"ok":False,"error":str(exc)}),flush=True); sys.exit(1)
if __name__=="__main__": main()
