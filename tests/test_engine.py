from pathlib import Path
import json, hashlib, subprocess, shutil, time
import pytest
from PIL import Image,ImageChops
from worker import Project
from media import normalize_edit, geometry, probe, DEFAULT_EDIT, ff, joint_angle, render_package
SOURCE=Path(__file__).resolve().parents[1]/"sample/source"
def fixture(name="weighted-squat.webm"):return SOURCE/name
@pytest.fixture(scope="module")
def studio(tmp_path_factory):
    root=tmp_path_factory.mktemp("test-project")
    p=Project(root)
    imported=p.import_paths([str(fixture()),str(fixture("basic-single-leg-squat.webm"))])
    assert not imported["errors"]
    return p, imported["imported"]
def test_metadata_proxies_integrity(studio):
    p,assets=studio
    assert len(assets)==2
    for a in assets:
        assert Path(a["cache"]["proxy"]).is_file()
        assert Path(a["cache"]["filmstrip"]).is_file()
        assert Path(a["cache"]["thumbnail"]).is_file()
        assert probe(a["cache"]["proxy"])["codec"]=="h264"
        assert a["meta"]["duration"]>3
    assert len(p.import_paths([str(fixture())])["imported"])==1
    assert len(p.state()["assets"])==2
def test_geom_no_stretch():
    m={"width":1920,"height":1080,"duration":7,"fps":30}
    e=normalize_edit({"aspect":"9:16","crop":[0,0,1,1]},m);g=geometry(m,e)
    assert (g["ow"],g["oh"])==(1080,1920)
    assert abs(g["sw"]/g["sh"]-1920/1080)<.01
    assert abs(joint_angle([0,1],[0,0],[1,0])-90)<1e-8
def test_real_pose_and_phase_analysis(studio):
    p,assets=studio
    jobs=p.enqueue({"ids":[a["id"] for a in assets],"kind":"analyze","template":"squat","applySuggestion":True,"autoColor":True})
    assert len(jobs)==2
    p.settings({"paused":True});assert p.dispatch()==[]
    p.settings({"paused":False,"parallel":2});assert len(p.dispatch())==2
    for job in jobs:
        r=p.runjob(job);assert "error" not in r,r
        assert r["samples"] and any(len(x["landmarks"])==33 for x in r["samples"])
        assert 0<=r["confidence"]<=1
        a,b,c=r["suggestion"]["phases"];assert a<b<c
    assert all(p.asset(a["id"])["analysis"] for a in assets)
def test_real_export_review_and_persistence(studio):
    p,assets=studio;a=p.asset(assets[0]["id"]);hash0=hashlib.sha256(Path(a["path"]).read_bytes()).hexdigest()
    e={**a["edit"],"resolution":480,"imageWidth":480,"aspect":"16:9","encoder":"auto","exposure":.06,"contrast":1.1,"audio":"mute","overlays":[{"type":"angle","joints":[23,25,27]}],"facts":[{"text":"Technische Vorschau","start":.5,"end":2.5,"background":True}],"combinedPreview":True}
    p.save({"id":a["id"],"edit":e,"name":"Squat validation","instructor":"FitnessScape"})
    jid=p.enqueue({"ids":[a["id"]],"kind":"export"})[0];r=p.runjob(jid);assert "error" not in r,r
    folder=Path(r["folder"]);m=r["metadata"]
    assert m["review_status"]=="pending" and m["qa"]["decoded"]
    assert 3<=m["duration"]<=8.05
    assert probe(folder/"exercise.mp4")["codec"]=="h264"
    assert not probe(folder/"exercise.mp4")["audio"]
    imgs=[Image.open(folder/x).convert("RGB") for x in m["image_paths"].values()]
    assert all(im.size==imgs[0].size for im in imgs)
    assert ImageChops.difference(imgs[0],imgs[1]).getbbox()
    assert ImageChops.difference(imgs[1],imgs[2]).getbbox()
    assert (folder/"phases.webp").is_file()
    assert hash0==hashlib.sha256(Path(a["path"]).read_bytes()).hexdigest()
    before=p.preview({"id":a["id"],"t":a["edit"]["in"],"edit":{"overlays":[],"exposure":0,"contrast":1}})
    after=p.preview({"id":a["id"],"t":a["edit"]["in"],"edit":{"exposure":.15,"contrast":1.1}})
    assert ImageChops.difference(Image.open(before).convert("RGB"),Image.open(after).convert("RGB")).getbbox()
    assert p.manifest({})["count"]==0
    preview=p.previewclip({"id":a["id"],"edit":{"exposure":.12}})
    assert preview["metadata"]["qa"]["decoded"] and probe(Path(preview["folder"])/"exercise.mp4")["height"]<=480
    assert p.asset(a["id"])["output"]["folder"]==str(folder)
    p.review({"ids":[a["id"]],"status":"approved","acknowledgeWarnings":True})
    assert p.manifest({})["count"]==1
    q=Project(p.root);assert q.asset(a["id"])["review"]=="approved"
    assert json.loads((folder/"metadata.json").read_text())["review_status"]=="approved"
    q.save({"id":a["id"],"edit":{"contrast":1.02}})
    assert q.asset(a["id"])["review"]=="pending" and q.manifest({})["count"]==0
    with pytest.raises(ValueError):q.review({"ids":[a["id"]],"status":"approved","acknowledgeWarnings":True})
def test_failure_retry_and_recovery(studio):
    p,assets=studio;id=assets[1]["id"]
    p.save({"id":id,"edit":{"in":0,"out":2,"phases":[0,1,1.9],"resolution":360,"imageWidth":360}})
    job=p.enqueue({"ids":[id],"kind":"export"})[0]; r=p.runjob(job);assert r["status"]=="failed"
    p.save({"id":id,"edit":{"out":5,"phases":[0,2.4,4.9],"aspect":"9:16","audio":"normalize","stabilize":True,"imageFormat":"jpeg","encoder":"libx264"}})
    p.retry(job);assert job in p.dispatch()
    p.db.execute("UPDATE jobs SET status='running' WHERE id=?",(job,));p.db.commit()
    assert Project(p.root).recover()==1
    r=p.runjob(job);assert "error" not in r,r
    m=probe(Path(r["folder"])/"exercise.mp4");assert m["audio"] and (m["width"],m["height"])==(360,640)
    assert all(x.endswith(".jpg") for x in r["metadata"]["image_paths"].values())
    j=p.enqueue({"ids":[id],"kind":"analyze"})[0];p.cancel(j);assert j not in p.dispatch()
    assert any(x["id"]==j and x["status"]=="cancelled" for x in p.state()["jobs"])
def test_brand_preset(studio):
    p,assets=studio
    logo=p.root/"logo.png";Image.new("RGBA",(100,50),(20,150,140,200)).save(logo)
    bid=p.brand({"name":"Test","data":{"logo":str(logo),"font":"Arial","color":"#EEEEEE"}})
    brand=next(b for b in p.state()["brands"] if b["id"]==bid)
    assert Path(brand["data"]["logo"]).is_relative_to(p.root/"brand")
    p.preset({"name":"Test style","data":{"in":2,"out":5,"exposure":.1}})
    assert next(x for x in p.state()["presets"] if x["name"]=="Test style")["data"]=={"exposure":.1}
