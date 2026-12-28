"""Exercise actual GUI button and background scan without showing a window."""
import pathlib, sys, subprocess, tempfile, tkinter as tk
from tkinter import filedialog
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import hylite_video_check as checker
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td); video=p/"synthetic.mp4"; out=p/"reports"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=720x1280:r=24","-f","lavfi","-i","anoisesrc=color=pink:amplitude=0.1:r=48000","-t","2","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(video)],check=True)
    original_tk=tk.Tk; result=[]; opened=[]; displayed=[]
    def descendants(w):
        for child in w.winfo_children():
            yield child
            yield from descendants(child)
    real_prereq=checker.prerequisites
    available=[False]
    checker.prerequisites=lambda:real_prereq() if available[0] else {"ffmpeg":None,"ffprobe":None}
    def make_root(*a,**kw):
        app=original_tk(*a,**kw); app.withdraw()
        original_loop=app.mainloop
        def loop():
            def click():
                widgets=list(descendants(app))
                btn=next(x for x in widgets if x.winfo_class()=="TButton" and x.cget("text")=="Choose video and scan")
                assert str(btn.cget("state"))=="disabled"
                available[0]=True
                next(x for x in widgets if x.winfo_class()=="TButton" and x.cget("text")=="Recheck tools").invoke()
                assert str(btn.cget("state"))=="normal"
                btn.invoke()
            app.after(100,click);app.after(30000,app.quit);original_loop()
        app.mainloop=loop
        def report_open(url):
            result.append(url)
            widgets=list(descendants(app))
            displayed.append(next(x for x in widgets if x.winfo_class()=="TEntry").get())
            next(x for x in widgets if x.winfo_class()=="TButton" and x.cget("text")=="Open reports folder").invoke()
            app.quit()
        checker.webbrowser.open=report_open
        return app
    tk.Tk=make_root
    filedialog.askopenfilename=lambda **kw:str(video)
    def no_second_picker(**kw):raise AssertionError("Unexpected second folder picker")
    filedialog.askdirectory=no_second_picker
    checker.default_report_folder=lambda:out
    checker.os.startfile=lambda path:opened.append(path)
    checker.gui()
    assert len(result)==1,result
    assert list(out.glob("*/report.html")),result
    assert result[0].startswith(out.resolve().as_uri()),result
    assert len(displayed)==1 and pathlib.Path(displayed[0]).is_file(),displayed
    assert opened==[str(out)],opened
    print("Actual hidden Tk GUI prerequisites/recheck, one picker, path display, folder action, scan and HTML passed.")

