"""Non-destructive local video pipeline. All subprocesses are argv-only."""
from __future__ import annotations
import os, json, math, shutil, subprocess, tempfile, time
from pathlib import Path
from fractions import Fraction

FFMPEG=os.environ.get("AYMAN_FFMPEG","ffmpeg")
FFPROBE=os.environ.get("AYMAN_FFPROBE","ffprobe")
CREATE_FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)
RUN_CANCEL=None
VIDEO_EXTS={".mp4",".mov",".avi",".mkv",".webm",".m4v",".mts",".m2ts",".wmv"}
DEFAULT_EDIT={"in":0,"out":None,"phases":[],"speed":1,"crop":[0,0,1,1],"rotation":0,"zoom":1,"aspect":"original","resolution":1080,"fps":30,"bitrate":8000,"imageFormat":"webp","imageQuality":90,"imageWidth":1080,"exposure":0,"contrast":1,"saturation":1,"temperature":0,"highlights":0,"shadows":0,"denoise":0,"sharpen":0,"stabilize":False,"audio":"mute","encoder":"auto","facts":[],"overlays":[],"preset":"Clean Exercise","brand":{},"phaseLabels":False,"combinedPreview":False,"phaseNames":["Beginning","Middle","End"],"loop":False}

def run(argv, *, cwd=None, timeout=3600, capture=True):
    p=subprocess.Popen([str(x) for x in argv],cwd=cwd,stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE,creationflags=CREATE_FLAGS)
    began=time.monotonic()
    try:
        while True:
            try: out,err=p.communicate(timeout=.35); break
            except subprocess.TimeoutExpired:
                if RUN_CANCEL and RUN_CANCEL(): raise InterruptedError("Cancelled")
                if time.monotonic()-began>timeout: raise TimeoutError("Media operation timed out")
    except BaseException:
        p.kill(); p.communicate(); raise
    if p.returncode:
        raise RuntimeError(f"{Path(str(argv[0])).name}: {err.decode(errors='replace')[-3500:]}")
    return out

def probe(path, frames=False):
    data=json.loads(run([FFPROBE,"-v","error","-show_streams","-show_format","-of","json",path]))
    v=next((x for x in data["streams"] if x["codec_type"]=="video" and not x.get("disposition",{}).get("attached_pic")),None)
    if not v: raise ValueError("No video stream")
    d=float(v.get("duration") or data["format"].get("duration") or 0)
    if d<=0: raise ValueError("Unknown or empty video duration")
    fps=float(Fraction(v.get("avg_frame_rate","0/1"))) or float(Fraction(v.get("r_frame_rate","30/1"))) or 30
    rotation=next((int(x["rotation"]) for x in v.get("side_data_list",[]) if "rotation" in x),int(v.get("tags",{}).get("rotate",0)))
    w,h=int(v["width"]),int(v["height"])
    if rotation%180: w,h=h,w
    meta={"width":w,"height":h,"duration":d,"fps":fps,"codec":v["codec_name"],"audio":any(x["codec_type"]=="audio" for x in data["streams"]),"bytes":int(data["format"].get("size",0)),"rotation":rotation,"frame_count":int(v["nb_frames"]) if str(v.get("nb_frames","")).isdigit() else None}
    if frames:
        entries=json.loads(run([FFPROBE,"-v","error","-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp_time","-of","json",path]))["frames"]
        timestamps=[float(x["best_effort_timestamp_time"]) for x in entries if "best_effort_timestamp_time" in x]
        if timestamps: meta["timestamps"]=[round(x-timestamps[0],6) for x in timestamps]
    return meta

def ff(args,*, cwd=None): return run([FFMPEG,"-hide_banner","-loglevel","error","-nostdin","-y","-threads","2","-filter_threads","2",*args],cwd=cwd)
def clamp(v,lo,hi): return max(lo,min(hi,float(v)))
def even(n): return max(2,int(n)//2*2)

def normalize_edit(edit,meta):
    e={**DEFAULT_EDIT,**edit}
    duration=meta["duration"]; fps=meta["fps"]
    e["in"]=clamp(e["in"],0,max(0,duration-1/fps)); e["out"]=clamp(duration if e["out"] is None else e["out"],e["in"]+1/fps,duration)
    e["speed"]=clamp(e["speed"],.25,4)
    for k,lo,hi in [("resolution",144,2160),("fps",12,60),("bitrate",200,50000),("imageWidth",144,2160),("imageQuality",1,100)]: e[k]=int(clamp(e[k],lo,hi))
    if e["aspect"] not in ("original","16:9","9:16","4:3","1:1"): raise ValueError("Invalid aspect ratio")
    if e["imageFormat"] not in ("webp","jpeg","png"): raise ValueError("Invalid image format")
    if e["rotation"] not in (0,90,180,270): raise ValueError("Rotation must be 0/90/180/270")
    if len(e["crop"])!=4: raise ValueError("Crop requires four coordinates")
    x,y,w,h=e["crop"]; x=clamp(x,0,.95); y=clamp(y,0,.95); w=clamp(w,.05,1-x); h=clamp(h,.05,1-y)
    e["crop"]=[x,y,w,h]; e["zoom"]=clamp(e["zoom"],1,4)
    for k,lo,hi in [("exposure",-.8,.8),("contrast",.25,3),("saturation",0,3),("temperature",-1,1),("highlights",-1,1),("shadows",-1,1),("denoise",0,10),("sharpen",0,2)]: e[k]=clamp(e[k],lo,hi)
    if len(e["facts"])>5: raise ValueError("Maximum five educational facts")
    phases=e["phases"] or [e["in"],(e["in"]+e["out"])/2,max(e["in"],e["out"]-1/fps)]
    if len(phases)!=3: raise ValueError("Three phase timestamps required")
    e["phases"]=[clamp(x,e["in"],max(e["in"],e["out"]-1/fps)) for x in phases]
    if e["phases"]!=sorted(e["phases"]): raise ValueError("Phase order must be chronological")
    if len(e["phaseNames"])!=3: raise ValueError("Three phase names required")
    return e

def geometry(meta,e, image=False):
    w,h=meta["width"],meta["height"]; rot=e["rotation"]
    if rot in (90,270): w,h=h,w
    x,y,cw,ch=e["crop"]; zoom=e["zoom"]; ox=x+(cw-cw/zoom)/2; oy=y+(ch-ch/zoom)/2
    ix=min(even(ox*w) if ox*w>=2 else 0,w-2); iy=min(even(oy*h) if oy*h>=2 else 0,h-2)
    iw=min(even(cw/zoom*w),even(w-ix)); ih=min(even(ch/zoom*h),even(h-iy))
    ratio=iw/ih if e["aspect"]=="original" else float(Fraction(e["aspect"].replace(":","/")))
    short=e["imageWidth"] if image else e["resolution"]
    if ratio>=1: ow,oh=even(short*ratio),even(short)
    else: ow,oh=even(short),even(short/ratio)
    # Exact aspect, even dimensions; fit within a maximum 3840/2160 target.
    cap=3840 if not image else 2160
    if max(ow,oh)>cap: fac=cap/max(ow,oh); ow,oh=even(ow*fac),even(oh*fac)
    scale=min(ow/iw,oh/ih); sw,sh=even(iw*scale),even(ih*scale)
    return dict(w=w,h=h,x=ix,y=iy,cw=iw,ch=ih,ow=ow,oh=oh,sw=sw,sh=sh,px=(ow-sw)//2,py=(oh-sh)//2,rotation=rot)

def xy(point,g):
    x,y=point[:2]; r=g["rotation"]
    if r==90: x,y=1-y,x
    elif r==180: x,y=1-x,1-y
    elif r==270: x,y=y,1-x
    return ((x*g["w"]-g["x"])*g["sw"]/g["cw"]+g["px"],(y*g["h"]-g["y"])*g["sh"]/g["ch"]+g["py"])

def base_filters(meta,e, image=False):
    g=geometry(meta,e,image); f=[]
    if e["stabilize"]: f.append("deshake=rx=16:ry=16:edge=mirror")
    if e["rotation"]==90: f.append("transpose=clock")
    elif e["rotation"]==180: f+=["hflip","vflip"]
    elif e["rotation"]==270: f.append("transpose=cclock")
    f += [f"crop={g['cw']}:{g['ch']}:{g['x']}:{g['y']}",f"scale={g['sw']}:{g['sh']}:flags=lanczos",f"pad={g['ow']}:{g['oh']}:{g['px']}:{g['py']}:color=black","setsar=1"]
    f.append(f"eq=brightness={e['exposure']}:contrast={e['contrast']}:saturation={e['saturation']}")
    t=e["temperature"]*.18
    if t: f.append(f"colorbalance=rs={t}:bs={-t}:rm={t}:bm={-t}")
    s,h=e["shadows"]*.15,e["highlights"]*.15
    if s or h: f.append(f"colorbalance=rs={s}:gs={s}:bs={s}:rh={h}:gh={h}:bh={h}")
    if e["denoise"]: f.append(f"hqdn3d={e['denoise']}:{e['denoise']*.7}:{e['denoise']*2}:{e['denoise']}")
    if e["sharpen"]: f.append(f"unsharp=5:5:{e['sharpen']}:5:5:0")
    return f,g

def ass_time(t):
    cs=max(0,round(t*100)); return f"{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}"
def ass_text(t): return str(t).replace("\\","＼").replace("{","｛").replace("}","｝").replace("\n","\\N").replace("\r","")
def color(c):
    c=str(c).lstrip("#")
    if len(c)!=6 or any(x not in "0123456789abcdefABCDEF" for x in c): c="E7F5F5"
    return "&H"+c[4:6]+c[2:4]+c[0:2]+"&"
def joint_angle(a,b,c):
    ax,ay=a[0]-b[0],a[1]-b[1]; cx,cy=c[0]-b[0],c[1]-b[1]
    d=math.hypot(ax,ay)*math.hypot(cx,cy)
    return math.degrees(math.acos(clamp((ax*cx+ay*cy)/max(d,1e-8),-1,1)))
def track_at(analysis,t):
    samples=analysis.get("samples",[])
    if not samples: return []
    import bisect
    times=[x["t"] for x in samples]; i=bisect.bisect_left(times,t)
    a=samples[max(0,i-1)]; b=samples[min(i,len(samples)-1)]
    if abs(a["t"]-t)>.45 and abs(b["t"]-t)>.45: return []
    if not a.get("landmarks") or not b.get("landmarks"): return a.get("landmarks",[]) if abs(a["t"]-t)<.15 else b.get("landmarks",[]) if abs(b["t"]-t)<.15 else []
    mix=clamp((t-a["t"])/max(b["t"]-a["t"],1e-6),0,1)
    return [[u*(1-mix)+v*mix for u,v in zip(p,q)] for p,q in zip(a["landmarks"],b["landmarks"])]

def make_ass(path,g,e,analysis, *, image_t=None, phase=None, preview_frame=False):
    """Render approved user text and configurable geometric/tracked overlays, never auto-label correctness."""
    w,h=g["ow"],g["oh"]; brand=e.get("brand",{}); font=ass_text(brand.get("font","Arial")).replace(","," ")
    primary=color(brand.get("color","#E4F6F5")); accent=color(brand.get("accent","#42D4C0"))
    size=round(min(w,h)*clamp(brand.get("fontScale",.045),.018,.085))
    rgb=brand.get("color","#E4F6F5").lstrip("#")
    try: luminance=sum(int(rgb[i:i+2],16)*weight for i,weight in zip((0,2,4),(.2126,.7152,.0722)))
    except ValueError: luminance=200
    outline="&H00202020" if luminance>120 else "&H00F0F0F0"
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{size},{primary}&H000000FF,{outline},&H90202020,0,0,0,0,100,100,0,0,1,2.4,1,2,{int(w*.07)},{int(w*.07)},{int(h*.07)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # ASS style color needs AABBGGRR, unlike override color.
    header=header.replace(primary+"&H000000FF", "&H00"+primary[2:-1]+",&H000000FF")
    lines=[]; length=(e["out"]-e["in"])/e["speed"]
    def event(a,b,text,layer=0):
        if b>a: lines.append(f"Dialogue: {layer},{ass_time(a)},{ass_time(b)},Default,,0,0,0,,{text}")
    def pos(x,y): return f"{{\\an7\\pos({int(x)},{int(y)})}}"
    def shape(a,b,points,stroke,fill=False):
        if len(points)<2: return
        coords="m "+" ".join(map(str,map(int,points[0])))+" l "+" ".join(" ".join(map(str,map(int,p))) for p in points[1:])
        if fill: coords+=" l "+" ".join(map(str,map(int,points[0])))
        # libass vector outlines use the filled polygon, so draw narrow segment quadrilaterals.
        event(a,b,f"{{\\an7\\pos(0,0)\\p1\\bord{1 if fill else 2}\\shad0\\1c{stroke}\\3c{stroke}\\1a&H35&}}{coords}{{\\p0}}",1)
    def segment(a,b,p,q,stroke,th=2):
        dx,dy=q[0]-p[0],q[1]-p[1]; d=max(1,math.hypot(dx,dy)); ux,uy=-dy/d*th,dx/d*th
        shape(a,b,[(p[0]+ux,p[1]+uy),(q[0]+ux,q[1]+uy),(q[0]-ux,q[1]-uy),(p[0]-ux,p[1]-uy)],stroke,True)
    def marker(a,b,p,stroke,r=6):
        pts=[(p[0]+r*math.cos(i*math.pi/6),p[1]+r*math.sin(i*math.pi/6)) for i in range(12)]
        shape(a,b,pts,stroke,True)
    if image_t is None or preview_frame:
        for fact in e["facts"]:
            if not isinstance(fact,dict) or not fact.get("text") or fact.get("metadataOnly"): continue
            if len(fact["text"])>130: continue # QA reports skipped text.
            a=clamp(fact.get("start",0),0,length); b=clamp(fact.get("end",length),0,length)
            if preview_frame:
                if not a<=(image_t-e["in"])/e["speed"]<=b: continue
                a,b=0,1
            fx=clamp(fact.get("x",.5),.08,.92); fy=clamp(fact.get("y",.87),.08,.92)
            import textwrap
            max_chars=max(10,int(w*.78/(size*.58)))
            lines_wrapped=textwrap.wrap(str(fact["text"]),width=max_chars,break_long_words=True)
            txt=ass_text("\n".join(lines_wrapped))
            fy=clamp(fy,.10+len(lines_wrapped)*size/h*.55,.90-len(lines_wrapped)*size/h*.55)
            bg="\\bord8\\3a&H40&" if fact.get("background",False) else "\\bord2"
            fade="" if preview_frame or not fact.get("animate",True) else "\\fad(100,100)"
            event(a,b,f"{{\\an5\\pos({int(w*fx)},{int(h*fy)}){bg}{fade}}}{txt}",2)
    if phase and e["phaseLabels"]: event(0,1,pos(w*.07,h*.06)+ass_text(phase),2)
    watermark=brand.get("watermark","")
    if watermark: event(0,1 if image_t is not None else length,pos(w*.06,h*.04)+f"{{\\fs{max(12,size//2)}\\1a&H50&}}"+ass_text(watermark),3)
    overlays=e["overlays"]
    if overlays:
        step=1/max(12,e["fps"]); n=1 if image_t is not None else math.ceil(length/step)
        for i in range(n):
            a=0 if image_t is not None else i*step; b=1 if image_t is not None else min(length,(i+1)*step)
            t=image_t if image_t is not None else e["in"]+a*e["speed"]
            lm=track_at(analysis,t)
            for o in overlays:
                if not o.get("enabled",True): continue
                if o.get("correctness") and not o.get("approved"): continue
                if not (float(o.get("start",0))<=a<=float(o.get("end",length))): continue
                stroke=color(o.get("color",brand.get("accent","#42D4C0")))
                def point(j):
                    manual=o.get("points",[])
                    keys=sorted([k for k in o.get("keyframes",[]) if j<len(k.get("points",[])) and k["points"][j] is not None],key=lambda k:k["t"])
                    if keys and keys[0]["t"]-.1<=t<=keys[-1]["t"]+.1:
                        before=max((k for k in keys if k["t"]<=t),key=lambda k:k["t"],default=keys[0]); after=min((k for k in keys if k["t"]>=t),key=lambda k:k["t"],default=keys[-1])
                        amount=clamp((t-before["t"])/max(after["t"]-before["t"],1e-6),0,1)
                        u,v=before["points"][j],after["points"][j]
                        return ((u[0]*(1-amount)+v[0]*amount)*w,(u[1]*(1-amount)+v[1]*amount)*h)
                    if j<len(manual) and manual[j] is not None: return (manual[j][0]*w,manual[j][1]*h)
                    ids=o.get("joints",[11,13,15])
                    k=ids[j] if j<len(ids) else -1
                    return xy(lm[k],g) if 0<=k<len(lm) and lm[k][3]>=.55 else None
                p,q,r=point(0),point(1),point(2); typ=o.get("type","joint")
                if not p: continue
                if not (0<=p[0]<w and 0<=p[1]<h): continue
                if typ in ("joint","hand","foot"): marker(a,b,p,stroke, max(3,size//6))
                elif typ=="line" and q: segment(a,b,p,q,stroke,max(1,size//18))
                elif typ=="path":
                    joint=(o.get("joints") or [15])[0]; trail=[]
                    for dt in (1.0,.8,.6,.4,.2,0):
                        history=track_at(analysis,t-dt)
                        if history and 0<=joint<len(history) and history[joint][3]>.55: trail.append(xy(history[joint],g))
                    if len(trail)>=2:
                        for start,end in zip(trail,trail[1:]): segment(a,b,start,end,stroke,max(1,size//22))
                    elif q: segment(a,b,p,q,stroke,max(1,size//18))
                elif typ=="angle" and q and r:
                    segment(a,b,p,q,stroke); segment(a,b,q,r,stroke); marker(a,b,q,stroke)
                    event(a,b,pos(q[0]+10,q[1]+5)+f"{{\\fs{size//2}\\1c{stroke}}}{joint_angle(p,q,r):.0f}°",2)
                elif typ=="region" and q: shape(a,b,[p,(q[0],p[1]),q,(p[0],q[1])],stroke,True)
                elif typ=="text": event(a,b,pos(p[0],p[1])+f"{{\\fs{size*0.66:.0f}\\1c{stroke}}}"+ass_text(o.get("text","")),2)
    path.write_text(header+"\n".join(lines)+"\n",encoding="utf-8")
    return bool(lines)

def ass_filter(stage,name,e):
    font=e.get("brand",{}).get("fontFile")
    if font and Path(font).is_file():
        dest=stage/"fonts"; dest.mkdir(exist_ok=True)
        target=dest/Path(font).name
        if not target.exists(): shutil.copy2(font,target)
        return "ass="+name+":fontsdir=fonts"
    return "ass="+name

def make_proxy(source,folder,meta):
    folder.mkdir(parents=True,exist_ok=True)
    proxy=folder/"proxy.mp4"; thumb=folder/"thumbnail.webp"
    if not proxy.exists():
        temp=folder/"proxy.tmp.mp4"
        ff(["-i",source,"-map","0:v:0","-vf","scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1","-c:v","libx264","-preset","ultrafast","-crf","23","-pix_fmt","yuv420p","-an","-movflags","+faststart",temp])
        temp.replace(proxy)
    if not thumb.exists(): ff(["-ss",str(min(meta["duration"]*.25,1.0)),"-i",source,"-frames:v","1","-vf","scale=320:320:force_original_aspect_ratio=decrease","-c:v","libwebp","-quality","83",thumb])
    filmstrip=folder/"filmstrip.webp"
    if not filmstrip.exists():
        rate=8/max(meta["duration"],.1)
        try: ff(["-i",source,"-vf",f"fps={rate},scale=160:90:force_original_aspect_ratio=decrease,pad=160:90:(ow-iw)/2:(oh-ih)/2,tile=8x1","-frames:v","1","-c:v","libwebp","-quality","80",filmstrip])
        except RuntimeError: pass
    return {"proxy":str(proxy),"thumbnail":str(thumb),"filmstrip":str(filmstrip) if filmstrip.exists() else str(thumb)}

def encoder_args(e,encoder):
    bitrate=str(e["bitrate"])+"k"
    if encoder=="h264_nvenc": return ["-c:v","h264_nvenc","-preset","p4","-b:v",bitrate,"-maxrate",bitrate,"-bufsize",str(e["bitrate"]*2)+"k"]
    return ["-c:v","libx264","-preset","medium","-b:v",bitrate,"-maxrate",bitrate,"-bufsize",str(e["bitrate"]*2)+"k"]

def render_package(asset,e,analysis,output,progress=lambda n,msg:None,cancel=lambda:False):
    source=Path(asset["path"]); meta=asset["meta"]; e=normalize_edit(e,meta)
    length=(e["out"]-e["in"])/e["speed"]
    if not 3-1e-3<=length<=8+1e-3: raise ValueError("Premium output duration must be from 3 to 8 seconds; adjust trim or speed.")
    root=Path(output).resolve(); root.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(root).free<100*1024*1024: raise RuntimeError("Less than 100 MB free in export directory.")
    final=root/asset["id"]; stage=Path(tempfile.mkdtemp(prefix=".render-",dir=root))
    try:
        if cancel(): raise InterruptedError("Cancelled")
        f,g=base_filters(meta,e)
        f=[f"trim=duration={e['out']-e['in']}","setpts=PTS-STARTPTS",*f,f"setpts=PTS/{e['speed']}",f"fps={e['fps']}"]
        if make_ass(stage/"overlay.ass",g,e,analysis): f.append(ass_filter(stage,"overlay.ass",e))
        vf=",".join(f)
        logo=e.get("brand",{}).get("logo")
        def inputs_and_filters(filters):
            args=["-ss",str(e["in"]),"-i",source]
            if logo and Path(logo).is_file():
                args+=["-i",logo,"-filter_complex",f"[0:v]{filters}[base];[1:v]scale={max(24,int(g['ow']*.12))}:-2[logo];[base][logo]overlay=W-w-W*.035:H-h-H*.035[v]","-map","[v]"]
            else: args+=["-vf",filters,"-map","0:v:0"]
            return args
        args=inputs_and_filters(vf)
        if e["audio"]=="mute" or not meta["audio"]: args+=["-an"]
        else:
            speed=e["speed"]; af=[]
            while speed<.5: af.append("atempo=0.5"); speed*=2
            while speed>2: af.append("atempo=2"); speed/=2
            af.append(f"atempo={speed}")
            if e["audio"]=="normalize": af.append("loudnorm=I=-16:LRA=11:TP=-1.5")
            args+=["-map","0:a:0?","-af",",".join(af),"-c:a","aac","-b:a","128k"]
        path=stage/"exercise.mp4"
        enc="libx264"
        for candidate in (["h264_nvenc","libx264"] if e["encoder"]=="auto" else [e["encoder"],"libx264"]):
            if candidate not in ("h264_nvenc","libx264"): continue
            try:
                progress(15,"Encoding "+candidate)
                ff([*args,*encoder_args(e,candidate),"-pix_fmt","yuv420p","-movflags","+faststart","-t",str(length),path],cwd=stage); enc=candidate; break
            except RuntimeError:
                if candidate=="libx264": raise
                path.unlink(missing_ok=True)
                progress(18,"GPU not available. Falling back to CPU.")
        if cancel(): raise InterruptedError("Cancelled")
        names=["start","middle","end"]; imgs=[]
        for i,(name,t) in enumerate(zip(names,e["phases"])):
            f,ig=base_filters(meta,e,True)
            if make_ass(stage/"phase.ass",ig,e,analysis,image_t=t,phase=e["phaseNames"][i]): f.append(ass_filter(stage,"phase.ass",e))
            ext="jpg" if e["imageFormat"]=="jpeg" else e["imageFormat"]; img=stage/(name+"."+ext)
            opts=["-c:v","libwebp","-quality",str(e["imageQuality"])] if ext=="webp" else ["-q:v",str(max(2,round(31-(e["imageQuality"]/100)*29)))] if ext=="jpg" else []
            ia=["-ss",str(t),"-i",source]
            if logo and Path(logo).is_file():
                ia+=["-i",logo,"-filter_complex",f"[0:v]{','.join(f)}[base];[1:v]scale={max(24,int(ig['ow']*.12))}:-2[logo];[base][logo]overlay=W-w-W*.035:H-h-H*.035[v]","-map","[v]"]
            else: ia+=["-vf",",".join(f)]
            ff([*ia,"-frames:v","1",*opts,img],cwd=stage)
            imgs.append(img.name); progress(45+10*i,"Extracted "+name)
            if cancel(): raise InterruptedError("Cancelled")
        ff(["-i",stage/imgs[1],"-vf","scale=320:320:force_original_aspect_ratio=decrease","-frames:v","1","-c:v","libwebp","-quality","85",stage/"thumbnail.webp"])
        if e["combinedPreview"]:
            from PIL import Image
            ims=[Image.open(stage/x).convert("RGB") for x in imgs]; out=Image.new("RGB",(sum(i.width for i in ims),max(i.height for i in ims)))
            x=0
            for im in ims: out.paste(im,(x,0)); x+=im.width
            out.save(stage/"phases.webp","WEBP",quality=e["imageQuality"])
        outmeta=probe(path); warnings=[]
        if not 2.95<=outmeta["duration"]<=8.05: warnings.append("Video duration out of range")
        if (outmeta["width"],outmeta["height"])!=(g["ow"],g["oh"]): warnings.append("Unexpected output dimensions")
        if outmeta.get("frame_count") is not None and abs(outmeta["frame_count"]-round(length*e["fps"]))>2: warnings.append("Output frame count deviates from expected count")
        if meta["width"]<g["ow"] or meta["height"]<g["oh"]: warnings.append("Source upscaled or reframed")
        if not analysis or analysis.get("confidence",0)<.65: warnings.append("Low or unavailable pose confidence; manually review")
        if analysis.get("warnings"): warnings.extend(analysis["warnings"])
        if any(len(x.get("text",""))>130 for x in e["facts"] if not x.get("metadataOnly")): warnings.append("Long educational text suppressed; use metadata only or shorten")
        visual=[x for x in e["facts"] if x.get("text") and not x.get("metadataOnly")]
        for i,a in enumerate(visual):
            reading_time=float(a.get("end",length))-float(a.get("start",0))
            if reading_time<max(1.2,len(a.get("text",""))/18): warnings.append("Text may be too brief to read comfortably")
            if not (0<=float(a.get("start",0))<float(a.get("end",length))<=length+.06): warnings.append("Text timing extends beyond the clip")
            t=e["in"]+e["speed"]*(float(a.get("start",0))+float(a.get("end",length)))/2
            lm=track_at(analysis,t); visible=[xy(x,g) for x in lm if x[3]>.55]
            if visible:
                fx=clamp(a.get("x",.5),.08,.92)*g["ow"]; fy=clamp(a.get("y",.87),.08,.92)*g["oh"]
                textw=min(g["ow"]*.8,len(a.get("text",""))*min(g["ow"],g["oh"])*.021)
                if any(abs(x-fx)<textw/2 and abs(y-fy)<g["oh"]*.045 for x,y in visible): warnings.append("Text may overlap the instructor; review safe placement")
            for b in visual[i+1:]:
                if max(float(a.get("start",0)),float(b.get("start",0)))<min(float(a.get("end",length)),float(b.get("end",length))): warnings.append("Educational facts overlap in time")
        if len(set(round(x,4) for x in e["phases"]))<3: warnings.append("Two or more phase positions coincide")
        if e.get("loop"):
            first,last=track_at(analysis,e["in"]),track_at(analysis,e["out"]-1/meta["fps"])
            comparable=[math.hypot(p[0]-q[0],p[1]-q[1]) for p,q in zip(first,last) if p[3]>.55 and q[3]>.55]
            if not comparable or sum(comparable)/len(comparable)>.045: warnings.append("Loop endpoint alignment not reliable; check playback manually")
        if e["stabilize"] and e["overlays"]: warnings.append("Stabilization changes tracking alignment; verify overlays")
        for t in e["phases"]:
            lm=track_at(analysis,t)
            if lm and any((lambda p:not(0<=p[0]<g["ow"] and 0<=p[1]<g["oh"]))(xy(lm[i],g)) for i in (0,11,12,23,24,27,28) if lm[i][3]>.55):
                warnings.append("Crop may obscure body landmarks")
        progress(81,"Verifying decoded outputs")
        ff(["-i",path,"-map","0:v:0","-f","null","-"])
        from PIL import Image,ImageFilter,ImageStat
        for img in imgs:
            with Image.open(stage/img) as im: im.verify()
            with Image.open(stage/img) as im:
                if ImageStat.Stat(im.convert("L").filter(ImageFilter.FIND_EDGES)).stddev[0]<8: warnings.append("Image may be excessively blurred: "+img)
        for x in ("overlay.ass","phase.ass"): (stage/x).unlink(missing_ok=True)
        shutil.rmtree(stage/"fonts",ignore_errors=True)
        record={"exercise_id":asset["id"],"exercise_name":asset["name"],"instructor":asset.get("instructor",""),"collection":asset.get("collection",""),"category":asset.get("category",""),"duration":outmeta["duration"],"image_paths":dict(zip(names,imgs)),"thumbnail_path":"thumbnail.webp","video_path":"exercise.mp4","educational_facts":e["facts"],"processing_settings":e,"review_status":"pending","loop_requested":e.get("loop",False),"qa":{"warnings":list(dict.fromkeys(warnings)),"video":outmeta,"encoder":enc,"decoded":True}}
        (stage/"metadata.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
        if cancel(): raise InterruptedError("Cancelled")
        # Replace outputs atomically, retaining prior successful export if publish fails.
        backup=None
        if final.exists():
            backup=root/("."+asset["id"]+".previous-"+str(time.time_ns())); final.rename(backup)
        try: stage.rename(final)
        except Exception:
            if backup: backup.rename(final)
            raise
        if backup: shutil.rmtree(backup,ignore_errors=True)
        progress(100,"Exported; review required")
        return {"folder":str(final),"metadata":record}
    finally:
        if stage.exists(): shutil.rmtree(stage,ignore_errors=True)
