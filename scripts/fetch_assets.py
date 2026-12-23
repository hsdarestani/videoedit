"""Fetch pinned, reusable validation assets once. Runtime processing is offline."""
from pathlib import Path
import urllib.request,hashlib
ROOT=Path(__file__).resolve().parents[1]
ASSETS={
 "models/pose_landmarker_lite.task":("https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task","59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"),
 "sample/source/weighted-squat.webm":("https://upload.wikimedia.org/wikipedia/commons/5/5c/Squat_-_exercise_demonstration_video.webm","2440985661c3533a4ce78472b0f4577dbdf023aff3f8f9a225bbb5ff8071b1e9"),
 "sample/source/basic-single-leg-squat.webm":("https://upload.wikimedia.org/wikipedia/commons/1/16/Basic_single_leg_squat.webm","ab4602823ad00de3409eb50d2c65c6b1ce5566c5dca6753555ff2b19107db88e"),
}
for rel,(url,sha) in ASSETS.items():
 p=ROOT/rel;p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==sha: print("Verified",rel);continue
 req=urllib.request.Request(url,headers={"User-Agent":"AymanVideoStudio/0.1 (local software development test; Wikimedia attribution stored with source)"})
 data=urllib.request.urlopen(req,timeout=60).read()
 if hashlib.sha256(data).hexdigest()!=sha: raise RuntimeError("Checksum mismatch: "+rel)
 p.write_bytes(data); print("Downloaded and verified",rel)
