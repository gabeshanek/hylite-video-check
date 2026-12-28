"""Hylite Video Check - local, read-only video preflight."""
import argparse, array, collections, html, json, math, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, webbrowser
from fractions import Fraction
VERSION="0.2.0"
PROFILES={"general":None,"vertical":(9,16),"landscape":(16,9)}
def tool_path(name):
    """Resolve a locally installed tool, preferring PATH."""
    found=shutil.which(name)
    if found:return str(pathlib.Path(found).resolve())
    if os.name=="nt":
        exe=name+".exe"
        local=pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home()/"AppData"/"Local")))
        candidates=[local/"Microsoft"/"WinGet"/"Links"/exe,pathlib.Path(os.environ.get("SystemDrive","C:")+"/ffmpeg/bin")/exe]
        pkgs=local/"Microsoft"/"WinGet"/"Packages"
        for pattern in ("Gyan.FFmpeg*","BtbN.FFmpeg*"):
            for folder in sorted(pkgs.glob(pattern)):
                candidates.extend(folder.glob("*/bin/"+exe))
                candidates.append(folder/"bin"/exe)
        for candidate in candidates:
            if candidate.is_file():return str(candidate.resolve())
    return None
def prerequisites():
    return {name:tool_path(name) for name in ("ffmpeg","ffprobe")}
def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
def safe_num(v, fallback=0):
    try:
        x=float(v)
        return x if math.isfinite(x) else fallback
    except (TypeError,ValueError):
        return fallback
def fps(s):
    try:return float(Fraction(s))
    except (ValueError,TypeError,ZeroDivisionError):return 0
def flag(report, severity, check, message, **fields):
    report["findings"].append(dict(severity=severity,check=check,message=message,**fields))
def preflight(path, profile="general", transcript=None, model_dir=None):
    path=pathlib.Path(path).resolve(strict=True)
    if not path.is_file():raise ValueError("Select a regular local video file.")
    deps=prerequisites()
    if not all(deps.values()):raise RuntimeError("FFmpeg and FFprobe are required. Install both separately, add their bin directory to PATH, then retry.")
    r={"version":VERSION,"file":path.name,"profile":profile,"findings":[],"streams":[],"audio":[],"manual_review":["Watch the complete export with sound, especially cuts and speaker assignments.","Check lip-sync, delivery, mouth movement, continuity and visible AI artifacts manually; this tool cannot establish them."]}
    probe=run([deps["ffprobe"],"-v","error","-protocol_whitelist","file,pipe","-show_format","-show_streams","-of","json",str(path)])
    if probe.returncode:
        flag(r,"fail","probe","Container could not be read.");return r
    m=json.loads(probe.stdout)
    f=m.get("format",{});r["duration_sec"]=safe_num(f.get("duration"));r["format"]=f.get("format_name","unknown")
    streams=m.get("streams",[])
    vs=[s for s in streams if s.get("codec_type")=="video" and not s.get("disposition",{}).get("attached_pic")]
    aus=[s for s in streams if s.get("codec_type")=="audio"]
    if not vs:flag(r,"fail","video","No playable video stream.")
    if not aus:flag(r,"fail","audio","No audio stream; expected an audible finished video.")
    if r["duration_sec"]<=0:flag(r,"warn","duration","Container has no positive duration.")
    if "mp4" not in r["format"].split(","):flag(r,"warn","container","MP4 is preferred for broad social compatibility; verify platform support.")
    for s in vs:
        w,h=s.get("width",0),s.get("height",0)
        rot=safe_num(next((x.get("rotation") for x in s.get("side_data_list",[]) if "rotation" in x),s.get("tags",{}).get("rotate",0)))
        if round(rot)%180: w,h=h,w
        fr=fps(s.get("avg_frame_rate"))
        r["streams"].append({"type":"video","index":s["index"],"codec":s.get("codec_name"),"width":w,"height":h,"fps":round(fr,3),"rotation":rot,"pixel_format":s.get("pix_fmt")})
        if s.get("codec_name")!="h264":flag(r,"warn","codec","H.264 is preferred for broad playback compatibility.")
        if s.get("pix_fmt") not in ("yuv420p","yuvj420p"):flag(r,"warn","pixel_format","Check playback of non-8-bit 4:2:0 video.")
        if min(w,h)<720:flag(r,"warn","resolution","Short side is under 720 pixels.")
        if min(w,h)>0 and profile!="general":
            a,b=PROFILES[profile]
            if abs(w/h-a/b)>0.025:flag(r,"warn","aspect_ratio",f"Display aspect does not match {a}:{b}.")
        if fr<20 or fr>60.1:flag(r,"warn","frame_rate","Frame rate outside common 20-60 fps range; check intended effect.")
        vdur=safe_num(s.get("duration"))
        if vdur and r["duration_sec"] and abs(vdur-r["duration_sec"])>0.5:flag(r,"warn","duration","Video stream differs from container length by over 0.5 seconds.")
    # Strict full decode, no output file.
    dec=run([deps["ffmpeg"],"-nostdin","-v","error","-xerror","-protocol_whitelist","file,pipe","-i",str(path),"-map","0:v?","-map","0:a?","-f","null","-"],timeout=900)
    if dec.returncode:flag(r,"fail","decode","Full decode reported an error. Review or re-export.")
    for s in aus:
        n=s["index"];sr=safe_num(s.get("sample_rate"));channels=safe_num(s.get("channels"))
        entry={"type":"audio","index":n,"codec":s.get("codec_name"),"sample_rate":sr,"channels":channels}
        r["streams"].append(entry)
        if s.get("codec_name")!="aac":flag(r,"warn","audio_codec",f"Stream {n}: AAC is preferred for broad compatibility.")
        if sr not in (44100,48000):flag(r,"warn","sample_rate",f"Stream {n}: typical delivery is 44.1 or 48 kHz.")
        adur=safe_num(s.get("duration"))
        if adur and vs and safe_num(vs[0].get("duration")) and abs(adur-safe_num(vs[0].get("duration")))>0.5:flag(r,"warn","av_length",f"Stream {n}: audio/video length differs by over 0.5 seconds; sync not established.")
        # Decode all channels to floating point with native channel count. Read in chunks;
        # float retains peaks above unity that int16 conversion would conceal.
        cmd=[deps["ffmpeg"],"-nostdin","-v","error","-protocol_whitelist","file,pipe","-i",str(path),"-map",f"0:{n}","-vn","-acodec","pcm_f32le","-f","f32le","-"]
        count=near=over=0; peak=ss=0.0; carry=b""
        with tempfile.TemporaryFile() as err:
            proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err)
            try:
                while True:
                    raw=proc.stdout.read(262144)
                    if not raw:break
                    raw=carry+raw; usable=len(raw)//4*4; carry=raw[usable:]
                    x=array.array("f");x.frombytes(raw[:usable])
                    if sys.byteorder!="little":x.byteswap()
                    for v in x:
                        if math.isfinite(v):
                            q=abs(v);count+=1;peak=max(peak,q);ss+=q*q;near+=q>=0.988553;over+=q>=1
                status=proc.wait(timeout=60)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        if status or not count:flag(r,"fail","audio_decode",f"Stream {n}: no usable decoded audio.");continue
        def db(x):return round(20*math.log10(x),2) if x>0 else None
        rms=math.sqrt(ss/count)
        metric={"index":n,"samples":count,"peak_dbfs":db(peak),"rms_dbfs":db(rms),"near_full_scale_samples":near,"at_or_above_full_scale_samples":over}
        r["audio"].append(metric)
        if peak<0.001:flag(r,"fail","silent_audio",f"Stream {n}: peak below -60 dBFS (effectively silent).")
        elif rms<0.005623:flag(r,"warn","quiet_audio",f"Stream {n}: RMS below -45 dBFS; listen before release.")
        if over:flag(r,"warn","clipping",f"Stream {n}: {over:,} decoded samples at or above full scale; possible clipping or codec overshoot, not proof.")
        elif near:flag(r,"warn","headroom",f"Stream {n}: {near:,} samples within 0.1 dB of full scale.")
        # Quiet spans, separate from overall audio. A silent beat can be intentional.
        sil=run([deps["ffmpeg"],"-nostdin","-hide_banner","-v","info","-protocol_whitelist","file,pipe","-i",str(path),"-map",f"0:{n}","-af","silencedetect=noise=-50dB:d=1","-f","null","-"],timeout=900)
        for match in re.finditer(r"silence_end:\s*([\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)",sil.stderr):
            end,span=map(float,match.groups())
            if span>=1:flag(r,"info","quiet_span",f"Stream {n}: quiet span {max(0,end-span):.2f}-{end:.2f}s; may be intentional.",start_sec=round(max(0,end-span),2),end_sec=round(end,2))
    if transcript or model_dir:
        try:
            if model_dir:
                if transcript:raise ValueError("Choose JSON transcript OR local model.")
                segments=transcribe(path,model_dir)
            else:
                data=json.loads(pathlib.Path(transcript).read_text(encoding="utf-8-sig"))
                segments=data.get("segments",[]) if isinstance(data,dict) else data
            duplicates(r,segments)
        except Exception as e:flag(r,"warn","dialogue",f"Dialogue check unavailable ({type(e).__name__}); no claim of dialogue validation.")
    else:flag(r,"info","dialogue","Duplicate-dialogue scan skipped. Supply timestamped transcript JSON or an installed local Whisper model.")
    return r
def transcribe(path,model_dir):
    md=pathlib.Path(model_dir).resolve(strict=True)
    if not md.is_dir() or not (md/"model.bin").is_file():raise ValueError("Local CTranslate2 model folder required.")
    os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
    from faster_whisper import WhisperModel
    model=WhisperModel(str(md),device="cpu",compute_type="int8",local_files_only=True)
    segs,_=model.transcribe(str(path),word_timestamps=True,vad_filter=True)
    return [{"start":s.start,"end":s.end,"text":s.text,"words":[{"start":w.start,"end":w.end,"word":w.word} for w in (s.words or [])]} for s in segs]
def duplicates(r,segs):
    if not isinstance(segs,list):raise ValueError("Transcript must be a list of segments.")
    tokens=[]
    for s in segs:
        words=s.get("words") or [{"word":s.get("text",""),"start":s.get("start"),"end":s.get("end")}]
        for w in words:
            a,b=safe_num(w.get("start"),-1),safe_num(w.get("end"),-1)
            if a<0 or b<a:continue
            for term in re.findall(r"\b[\w']+\b",str(w.get("word","")).lower()):tokens.append((term,a,b))
    if len(tokens)<12:flag(r,"info","dialogue","Too few words for repeat check.");return
    n=6; seen={};hits=[]
    for i in range(len(tokens)-n+1):
        chunk=tuple(x[0] for x in tokens[i:i+n]);start=tokens[i][1];end=tokens[i+n-1][2]
        j=seen.get(chunk)
        if j is not None and i-j>=n and start>=tokens[j+n-1][2] and not any(abs(j-x[0])<n and abs(i-x[1])<n for x in hits):
            hits.append((j,i))
            flag(r,"warn","duplicate_dialogue",f"Repeated phrase candidate at {tokens[j][1]:.2f}s and {start:.2f}s; confirm intentional repetition/ASR errors.",first_start_sec=round(tokens[j][1],2),second_start_sec=round(start,2),second_end_sec=round(end,2))
            if len(hits)>=20:break
        seen.setdefault(chunk,i)
    if not hits:flag(r,"info","dialogue","No exact non-overlapping six-word repeats found. Not proof of correct dialogue or speakers.")
def overall(r):return "FAIL" if any(x["severity"]=="fail" for x in r["findings"]) else "REVIEW" if any(x["severity"]=="warn" for x in r["findings"]) else "PASS (technical only)"
def save_report(r,folder):
    folder=pathlib.Path(folder);folder.mkdir(parents=True,exist_ok=True)
    safe=re.sub(r"[^\w.-]","_",r["file"])[:100]
    out=pathlib.Path(tempfile.mkdtemp(prefix=f"{safe}-",dir=folder))
    r["result"]=overall(r)
    badge_class="fail-badge" if r["result"]=="FAIL" else "review-badge" if r["result"]=="REVIEW" else "pass-badge"
    (out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8")
    e=lambda s:html.escape(str(s))
    rows="".join(f'<li class="{e(f["severity"])}"><b>{e(f["severity"].upper())} � {e(f["check"])}</b><br>{e(f["message"])}</li>' for f in r["findings"]) or "<li>No automated flags.</li>"
    stream="".join("<li>"+e(" � ".join(f"{k}: {v}" for k,v in s.items()))+"</li>" for s in r["streams"])
    aud="".join("<li>"+e(" � ".join(f"{k}: {v if v is not None else 'silent'}" for k,v in s.items()))+"</li>" for s in r["audio"])
    manual="".join("<li>"+e(x)+"</li>" for x in r["manual_review"])
    (out/"report.html").write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Hylite Video Check</title><style>body{{background:#101a1d;color:#e7f3ef;font:16px system-ui;max-width:900px;margin:40px auto;padding:0 18px}}h1,h2{{color:#b8ff56}}li{{background:#1b2c30;margin:8px 0;padding:12px;border-radius:8px;overflow-wrap:anywhere}}li.fail{{border-left:5px solid #ff677b}}li.warn{{border-left:5px solid #ffc16c}}li.info{{border-left:5px solid #58e2cb}}.badge{{display:inline-block;background:#b8ff56;color:#102321;padding:10px 18px;border-radius:999px;font-weight:700}}.fail-badge{{background:#ff677b;color:#142326}}.review-badge{{background:#ffc16c;color:#142326}}small{{color:#aac4bd}}</style><header><small>HYLITE CREATIVE STUDIO � LOCAL PREFLIGHT � {VERSION}</small><h1>Video Check</h1><div class="badge {badge_class}">{e(r["result"])}</div><p>{e(r["file"])} � {e(r["profile"])} � {e(r.get("duration_sec","unknown"))} seconds</p></header><h2>Findings</h2><ul>{rows}</ul><h2>Media streams</h2><ul>{stream}</ul><h2>Audio measurements</h2><ul>{aud}</ul><h2>Human review still required</h2><ul>{manual}</ul><p><small>Original file untouched. No media uploaded. Peak is decoded sample peak, not true peak. No claim of platform acceptance.</small></p></html>''',encoding="utf-8")
    return out/"report.html"
def default_report_folder():
    """Private, local per-user output directory; never asks for a second folder."""
    return pathlib.Path.home()/"Documents"/"Hylite Creative Studio"/"Video Check Reports"
def open_report_folder():
    folder=default_report_folder()
    folder.mkdir(parents=True,exist_ok=True)
    if os.name=="nt":os.startfile(str(folder))
    else:webbrowser.open(folder.resolve().as_uri())
def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk()
    root.title("Hylite Video Check")
    root.geometry("820x570")
    root.minsize(700,530)
    bg="#0c171b"; panel="#15282d"; line="#305055"; lime="#b8ff56"; aqua="#58e2cb"; fg="#e7f3ef"; muted="#a4c2be"
    root.configure(bg=bg)
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure("TFrame",background=bg)
    style.configure("Card.TFrame",background=panel)
    style.configure("TLabel",background=bg,foreground=fg,font=("Segoe UI",11))
    style.configure("Card.TLabel",background=panel,foreground=fg,font=("Segoe UI",11))
    style.configure("Muted.TLabel",background=bg,foreground=muted,font=("Segoe UI",10))
    style.configure("Title.TLabel",background=bg,foreground=fg,font=("Segoe UI Semibold",28))
    style.configure("Kicker.TLabel",background=bg,foreground=aqua,font=("Segoe UI Semibold",10))
    style.configure("Status.TLabel",background=panel,foreground=aqua,font=("Segoe UI Semibold",11))
    style.configure("Accent.TButton",background=lime,foreground=bg,borderwidth=0,padding=(20,13),font=("Segoe UI Semibold",12))
    style.map("Accent.TButton",background=[("disabled",line),("active","#d2ff99")],foreground=[("disabled",muted)])
    style.configure("Secondary.TButton",background=panel,foreground=fg,bordercolor=line,borderwidth=1,padding=(12,8),font=("Segoe UI",10))
    style.map("Secondary.TButton",background=[("active",line)])
    style.configure("TCombobox",fieldbackground=bg,background=line,foreground=fg,arrowcolor=aqua,padding=6)
    style.map("TCombobox",fieldbackground=[("readonly",bg)],foreground=[("readonly",fg)])
    style.configure("TEntry",fieldbackground=bg,foreground=fg,bordercolor=line,padding=7)
    style.map("TEntry",fieldbackground=[("readonly",bg)],foreground=[("readonly",fg)])
    root.option_add("*TCombobox*Listbox.background",panel)
    root.option_add("*TCombobox*Listbox.foreground",fg)
    root.option_add("*TCombobox*Listbox.selectBackground",line)
    frm=ttk.Frame(root,padding=(26,22));frm.pack(fill="both",expand=True)
    ttk.Label(frm,text="HYLITE CREATIVE STUDIO  /  LOCAL PREFLIGHT",style="Kicker.TLabel").pack(anchor="w")
    ttk.Label(frm,text="Video Check",style="Title.TLabel").pack(anchor="w",pady=(2,0))
    ttk.Label(frm,text="Catch technical problems before release. Your media stays on your computer.",style="Muted.TLabel",wraplength=680).pack(anchor="w",pady=(2,16))
    card=ttk.Frame(frm,style="Card.TFrame",padding=16);card.pack(fill="x")
    profile=tk.StringVar(value="general")
    ttk.Label(card,text="01  DELIVERY PROFILE",style="Card.TLabel").pack(anchor="w")
    ttk.Combobox(card,textvariable=profile,values=list(PROFILES),state="readonly",width=20).pack(anchor="w",pady=(6,10))
    status=tk.StringVar(value="Checking local tools...")
    state=tk.StringVar(value="Select a finished video to begin.")
    report_path=tk.StringVar(value=str(default_report_folder()))
    selected_file=tk.StringVar(value="")
    busy=False
    def open_folder():
        try:open_report_folder()
        except Exception as e:messagebox.showerror("Video Check",str(e))
    def refresh():
        nonlocal busy
        deps=prerequisites()
        missing=[name for name,path in deps.items() if not path]
        status.set("Ready | FFmpeg + FFprobe found" if not missing else "Missing: "+", ".join(missing)+". Install separately, then recheck.")
        if not busy:button.config(state="disabled" if missing else "normal")
    def choose():
        nonlocal busy
        p=filedialog.askopenfilename(title="Choose finished video",filetypes=[("Video","*.mp4 *.mov *.mkv *.webm *.avi *.m4v"),("All files","*.*")])
        if not p:return
        folder=default_report_folder()
        selected=profile.get();busy=True;button.config(state="disabled")
        selected_file.set(pathlib.Path(p).name);state.set("Scanning full video and audio. This may take a moment.")
        def job():
            try:
                r=preflight(p,selected);loc=save_report(r,folder)
                def finish():
                    nonlocal busy
                    state.set(f"{overall(r)} | Report saved")
                    report_path.set(str(loc.resolve()));busy=False;refresh()
                    webbrowser.open(loc.resolve().as_uri())
                root.after(0,finish)
            except Exception as exc:
                msg=str(exc)
                def fail():
                    nonlocal busy
                    state.set("Scan failed");busy=False;refresh();messagebox.showerror("Video Check",msg)
                root.after(0,fail)
        threading.Thread(target=job,daemon=True).start()
    button=ttk.Button(card,text="Choose video and scan",command=choose,style="Accent.TButton");button.pack(fill="x")
    ttk.Label(card,textvariable=selected_file,style="Card.TLabel",wraplength=620).pack(anchor="w",pady=(8,0))
    results=ttk.Frame(frm,style="Card.TFrame",padding=16);results.pack(fill="x",pady=(12,0))
    ttk.Label(results,text="02  SCAN & REPORT",style="Card.TLabel").pack(anchor="w")
    ttk.Label(results,textvariable=state,style="Status.TLabel",wraplength=650).pack(anchor="w",pady=(5,8))
    ttk.Entry(results,textvariable=report_path,state="readonly").pack(fill="x",pady=(0,8))
    ttk.Button(results,text="Open reports folder",command=open_folder,style="Secondary.TButton").pack(anchor="w")
    bar=ttk.Frame(frm);bar.pack(fill="x",pady=(14,0))
    ttk.Label(bar,textvariable=status,style="Muted.TLabel",wraplength=490).pack(side="left",fill="x",expand=True)
    ttk.Button(bar,text="Recheck tools",command=refresh,style="Secondary.TButton").pack(side="right")
    ttk.Label(frm,text="Local only  |  Originals unchanged  |  Human listening and viewing still required",style="Muted.TLabel",wraplength=680).pack(anchor="w",pady=(12,0))
    refresh()
    root.mainloop()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("video",nargs="?");ap.add_argument("--profile",choices=PROFILES,default="general");ap.add_argument("--out",default="video-check-reports");ap.add_argument("--transcript");ap.add_argument("--local-model");ap.add_argument("--gui",action="store_true")
    a=ap.parse_args()
    if a.gui or not a.video:gui();return 0
    try:
        r=preflight(a.video,a.profile,a.transcript,a.local_model);loc=save_report(r,a.out);print(overall(r));print(loc)
        return 2 if overall(r)=="FAIL" else 0
    except Exception as e:print(f"Scan could not complete: {e}",file=sys.stderr);return 3
if __name__=="__main__":sys.exit(main())
