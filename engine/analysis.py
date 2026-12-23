"""Local landmark and image-quality analysis. Heuristics are suggestions, not fitness advice."""
from __future__ import annotations
import os, math, sys
from pathlib import Path
import numpy as np
from media import clamp,joint_angle

TEMPLATES={"generic":{"joints":[[11,13,15],[12,14,16],[23,25,27],[24,26,28],[11,23,25],[12,24,26]],"phase":"peak"},"squat":{"joints":[[23,25,27],[24,26,28],[11,23,25],[12,24,26]],"phase":"min-angle"},"arm":{"joints":[[11,13,15],[12,14,16]],"phase":"min-angle"}}
def locate_model():
    candidates=[os.environ.get("AYMAN_POSE_MODEL"),Path(__file__).resolve().parents[1]/"models"/"pose_landmarker_lite.task",Path(sys.executable).parent/"pose_landmarker_lite.task"]
    return next((str(p) for p in candidates if p and Path(p).is_file()),None)

def analyze(asset,template="generic",progress=lambda n,msg:None,cancel=lambda:False):
    import cv2
    from mediapipe import Image,ImageFormat
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker,PoseLandmarkerOptions,RunningMode
    model=locate_model()
    if not model: raise RuntimeError("Pose model missing. Configure AYMAN_POSE_MODEL; manual editing remains available.")
    spec=TEMPLATES.get(template, TEMPLATES["generic"]) if isinstance(template,str) else {**TEMPLATES["generic"],**template}
    if not spec["joints"] or any(len(triple)!=3 or any(not isinstance(i,int) or not 0<=i<=32 for i in triple) for triple in spec["joints"]): raise ValueError("Movement template requires landmark triplets with indices 0–32")
    if spec.get("phase") not in ("peak","min-angle"): raise ValueError("Invalid phase template")
    cap=cv2.VideoCapture(asset["path"])
    if not cap.isOpened(): raise RuntimeError("Could not decode source with OpenCV")
    cv2.setNumThreads(2)
    meta=asset["meta"]; fps=meta["fps"]; step=max(1,round(fps/9)); ts=meta.get("timestamps",[])
    samples=[]; frame=0; last_t=-1; prev_gray=None; prev_landmarks=None
    options=PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=model),running_mode=RunningMode.VIDEO,num_poses=1,min_pose_detection_confidence=.45,min_pose_presence_confidence=.45,min_tracking_confidence=.45)
    try:
        with PoseLandmarker.create_from_options(options) as detector:
            while True:
                if cancel(): raise InterruptedError("Cancelled")
                ok=cap.grab()
                if not ok: break
                if frame%step==0:
                    ok,bgr=cap.retrieve()
                    if not ok: break
                    t=ts[frame] if frame<len(ts) else frame/fps; ms=max(last_t+1,round(t*1000)); last_t=ms
                    h,w=bgr.shape[:2]; ratio=min(1.,640/max(w,h))
                    if ratio<1: bgr=cv2.resize(bgr,(int(w*ratio),int(h*ratio)),interpolation=cv2.INTER_AREA)
                    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB); gray=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
                    sharp=float(cv2.Laplacian(gray,cv2.CV_32F).var()); bright=float(np.mean(gray))
                    pose=detector.detect_for_video(Image(image_format=ImageFormat.SRGB,data=np.ascontiguousarray(rgb)),ms)
                    points=[]
                    if pose.pose_landmarks:
                        points=[[float(p.x),float(p.y),float(p.z),float(min(p.visibility or 0,p.presence or 0))] for p in pose.pose_landmarks[0]]
                        # Exponential smoothing only on visible landmarks. Never fabricate missing ones.
                        if prev_landmarks:
                            points=[[.65*v+.35*u if j<3 and a[3]>.55 and b[3]>.55 else v for j,(u,v) in enumerate(zip(a,b))] for a,b in zip(prev_landmarks,points)]
                    prev_landmarks=points
                    small=cv2.resize(gray,(160,90)).astype(np.float32)
                    if points:
                        # Suppress the moving person in background motion estimation.
                        vis=[p for p in points if p[3]>.5]
                        if vis:
                            x1=int(clamp(min(p[0] for p in vis)*160-8,0,159)); x2=int(clamp(max(p[0] for p in vis)*160+8,1,160))
                            y1=int(clamp(min(p[1] for p in vis)*90-5,0,89)); y2=int(clamp(max(p[1] for p in vis)*90+5,1,90))
                            small[y1:y2,x1:x2]=small.mean()
                    camera=0.
                    if prev_gray is not None:
                        shift,response=cv2.phaseCorrelate(prev_gray,small)
                        camera=float(math.hypot(*shift)) if response>.3 and all(math.isfinite(x) for x in shift) else 0.
                    prev_gray=small
                    angles=[joint_angle(*[(points[i][0]*meta["width"],points[i][1]*meta["height"]) for i in triple]) if points and all(points[i][3]>.5 for i in triple) else None for triple in spec["joints"]]
                    relevant=[points[i][3] for i in (0,11,12,13,14,15,16,23,24,25,26,27,28)] if points else []
                    visibility=float(np.mean(relevant)) if relevant else 0.
                    samples.append({"t":round(t,5),"frame":frame,"landmarks":[[round(v,5) for v in p] for p in points],"angles":[round(v,2) if v is not None else None for v in angles],"sharpness":round(sharp,2),"brightness":round(bright,2),"visibility":round(visibility,3),"camera":round(camera,2)})
                    if len(samples)%12==0: progress(min(88,round(10+75*t/meta["duration"])),f"Analyzing frame {frame}")
                frame+=1
    finally: cap.release()
    usable=[s for s in samples if s["visibility"]>.5 and any(a is not None for a in s["angles"])]
    if not samples: raise RuntimeError("No readable frames")
    if len(usable)<4:
        start=0.; end=min(meta["duration"],6.); phase=[start,(start+end)/2,max(start,end-1/fps)]
        return {"confidence":0,"samples":samples,"suggestion":{"in":start,"out":end,"phases":phase},"warnings":["Pose tracking unreliable; use manual trim and phase selection"],"template":spec,"repetitions":[]}
    def dist(a,b):
        aa=np.array([x if x is not None else np.nan for x in a["angles"]]); bb=np.array([x if x is not None else np.nan for x in b["angles"]])
        valid=np.isfinite(aa)&np.isfinite(bb)
        return float(np.mean(abs(aa[valid]-bb[valid]))) if valid.any() else 70.
    quality=np.array([s["visibility"]*min(1,s["sharpness"]/130) for s in usable])
    # Endpoints near the same pose, substantial intervening movement, 3-8 seconds.
    candidates=[]; times=np.array([s["t"] for s in usable]); duration=meta["duration"]
    angle_matrix=np.array([[x if x is not None else np.nan for x in s["angles"]] for s in usable],dtype=np.float32)
    for i,a in enumerate(usable):
        j0=int(np.searchsorted(times,a["t"]+3-1/fps)); j1=int(np.searchsorted(times,a["t"]+8))
        if j0>=j1: continue
        deltas=np.abs(angle_matrix[i:j1]-angle_matrix[i]); counts=np.isfinite(deltas).sum(axis=1)
        depths=np.divide(np.nansum(deltas,axis=1),counts,out=np.full(len(counts),70.,dtype=np.float32),where=counts>0)
        prefix=np.maximum.accumulate(depths)
        for j in range(j0,j1):
            b=usable[j]; depth=depths[:j-i+1]; k=int(np.argmax(depth))+i
            if k<=i or k>=j: continue
            amp=float(prefix[j-i]); closure=float(depths[j-i]); visibility=float(np.mean(quality[i:j+1]))
            score=amp*1.2-closure*.85+visibility*30-abs((b["t"]-a["t"])-5)*1.5
            candidates.append((score,i,j,k,amp,closure,visibility))
    warnings=[]
    if candidates:
        score,i,j,k,amp,closure,vis=max(candidates)
        a,b,mid=usable[i],usable[j],usable[k]
        confidence=clamp(.27+amp/100-closure/140+vis*.25,0,.98)
        repeat=[{"start":usable[u]["t"],"end":usable[v]["t"],"amplitude":round(am,1),"closure":round(cl,1)} for _,u,v,_,am,cl,_ in sorted(candidates,reverse=True)[:5] if am>12 and cl<35]
        if spec.get("phase")=="min-angle":
            eligible=[(sum(x for x in s["angles"] if x is not None)/max(1,sum(x is not None for x in s["angles"])),s) for s in usable[i+1:j] if a["t"]+.20*(b["t"]-a["t"])<=s["t"]<=b["t"]-.20*(b["t"]-a["t"])]
            if eligible: mid=min(eligible,key=lambda x:x[0])[1]
        # Sharpness/visibility tie-break among nearby samples.
        def pick(s):
            neigh=[x for x in usable[i:j+1] if abs(x["t"]-s["t"])<=.17]
            return max(neigh,key=lambda x:x["visibility"]*min(x["sharpness"],250),default=s)["t"]
        start=float(a["t"]); end=min(duration,float(b["t"])+1/fps)
        phases=sorted([pick(a),pick(mid),pick(b)])
        if phases[1]<=phases[0] or phases[1]>=phases[2]: phases[1]=float(mid["t"])
        if not phases[0]<phases[1]<phases[2]: phases=[start,(start+end)/2,max(start,end-1/fps)]
        if amp<12: warnings.append("Weak movement cycle; manually review")
        if closure>25: warnings.append("Endpoints may represent incomplete repetition")
    else:
        start=max(0.,usable[0]["t"]); end=min(duration,start+6.)
        phases=[start,(start+end)*.5,max(start,end-1/fps)]; confidence=.35; repeat=[]
        warnings.append("No reliable complete cycle in duration range")
    if end-start<3: warnings.append("Suggested clip shorter than three seconds")
    if len(usable)/len(samples)<.8: warnings.append("Some landmarks occluded or subject visibility reduced")
    if float(np.mean([s["camera"] for s in samples]))>3: warnings.append("Potential camera motion")
    jumps=[]
    for a,b,c in zip(samples,samples[1:],samples[2:]):
        if not (a["landmarks"] and b["landmarks"] and c["landmarks"]): continue
        for p,q,r in zip(a["landmarks"],b["landmarks"],c["landmarks"]):
            if min(p[3],q[3],r[3])>.65: jumps.append(math.hypot(p[0]-2*q[0]+r[0],p[1]-2*q[1]+r[1]))
    if jumps and np.percentile(jumps,95)>.055: warnings.append("Tracking instability or rapid movement; review overlays"); confidence*=.85
    if float(np.median([s["sharpness"] for s in samples]))<65: warnings.append("Potential source blur")
    inactive=sum(dist(a,b)<2 for a,b in zip(usable,usable[1:]))
    if inactive/max(1,len(usable)-1)>.55: warnings.append("Substantial inactivity")
    brightness=float(np.median([s["brightness"] for s in samples]))
    progress(95,"Scoring repetition and phase frames")
    return {"confidence":round(float(confidence),3),"suggestion":{"in":start,"out":end,"phases":phases},"samples":samples,"template":spec,"warnings":warnings,"repetitions":repeat,"colorSuggestion":{"exposure":round(clamp((110-brightness)/400,-.12,.12),3)},"inactiveRatio":round(inactive/max(1,len(usable)-1),3)}
