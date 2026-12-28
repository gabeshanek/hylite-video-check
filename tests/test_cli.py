"""Generate non-musical synthetic fixtures and assert real CLI behavior."""
import hashlib, json, pathlib, subprocess, sys, tempfile
root=pathlib.Path(__file__).resolve().parents[1]
def go(cmd):
    return subprocess.run(cmd,check=True,capture_output=True,text=True)
with tempfile.TemporaryDirectory() as td:
    t=pathlib.Path(td); reports=t/"reports"
    def make(name,audio=None,video="testsrc2=s=720x1280:r=24"):
        f=t/f"{name}.mp4"
        cmd=["ffmpeg","-hide_banner","-v","error","-f","lavfi","-i",video]
        if audio:cmd+=["-f","lavfi","-i",audio]
        cmd+=["-t","2","-c:v","libx264","-pix_fmt","yuv420p"]
        if audio:cmd+=["-c:a","aac","-ar","48000"]
        go(cmd+[str(f)]);return f
    def scan(f,expected,flags,extra=[]):
        digest=hashlib.sha256(f.read_bytes()).hexdigest()
        p=subprocess.run([sys.executable,str(root/"hylite_video_check.py"),str(f),"--profile","vertical","--out",str(reports)]+extra,capture_output=True,text=True)
        assert p.returncode==expected,(p.stdout,p.stderr)
        r=json.loads((pathlib.Path(p.stdout.splitlines()[-1]).parent/"report.json").read_text(encoding="utf-8"))
        checks={x["check"] for x in r["findings"]}
        assert set(flags)<=checks,(flags,checks,r)
        assert hashlib.sha256(f.read_bytes()).hexdigest()==digest
        print(f.name,p.stdout.splitlines()[0],sorted(checks))
        return r
    good=make("good","anoisesrc=color=pink:amplitude=0.1:r=48000")
    r=scan(good,0,[]);assert r["result"].startswith("PASS"),r
    scan(make("missing"),2,["audio"])
    scan(make("silent","anullsrc=r=48000:cl=stereo"),2,["silent_audio"])
    scan(make("wrong_aspect","anoisesrc=color=pink:amplitude=0.1:r=48000","testsrc2=s=1280x720:r=24"),0,["aspect_ratio"])
    scan(make("overload","anoisesrc=color=white:amplitude=1:r=48000,volume=4"),0,["clipping"])
    trans=t/"transcript.json";trans.write_text(json.dumps([{"start":0,"end":0.8,"text":"This is a test phrase only"},{"start":1,"end":1.8,"text":"This is a test phrase only"}]))
    scan(good,0,["duplicate_dialogue"],["--transcript",str(trans)])
    bad=t/"bad.mp4";bad.write_bytes(b"not a real video")
    scan(bad,2,["probe"])
    # Deliver one clean synthetic report without real user media.
    sample=root/"sample-report"
    sample.mkdir(exist_ok=True)
    got=go([sys.executable,str(root/"hylite_video_check.py"),str(good),"--profile","vertical","--out",str(sample),"--transcript",str(trans)])
    print("Sample report:",got.stdout.strip())
print("All seven CLI fixture checks passed; sources unchanged.")

