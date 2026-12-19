"""Read-only diagnostic on a disposable Android 15 emulator."""
from pathlib import Path
src = Path("tools/ci/guide_journeys.py")
exec(compile(src.read_text().split("\ndef fresh_skip_and_upgrade():")[0], str(src), "exec"))
(OUT/"screens").mkdir(exist_ok=True)
shell("wm","density","420")
shell("wm","size","1080x2400")
shell("settings","put","system","font_scale","1.0")
shell("settings","put","secure","immersive_mode_confirmations","confirmed")
shell("cmd","locale","set-app-locales",PKG,"--user","0","--locales","ru")
shell("input","keyevent","KEYCODE_WAKEUP")
shell("wm","dismiss-keyguard")
time.sleep(2)

def shot(name):
    focus=shell("dumpsys","window","windows")
    if PKG not in focus:
        print("No app window",name)
        return
    picture = subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=30)
    assert picture.startswith(b"\x89PNG")
    (OUT/"screens"/(name+".png")).write_bytes(picture)
    print("screen",name,len(picture))

def route(screen,name,period="DAY"):
    shell("am","start","-S","-W","-n",PKG+"/.MainActivity","--es","qa_screen",screen,
          "--es","qa_period",period,"--es","qa_lang","ru","--ez","qa_tilt","false","--ez","qa_parallax","false")
    time.sleep(3)
    shot(name)

for mode, system in (("light","no"),("dark","yes")):
    shell("cmd","uimode","night",system)
    time.sleep(2)
    seed(mode,True,True)
    print(shell("am","start","-S","-W","-n",PKG+"/.widget.InventoryProbeActivity"))
    time.sleep(4)
    (OUT/"proofs104").mkdir(exist_ok=True)
    for _ in range(10):
        if "done-"+mode in shell("ls","/data/user/0/"+PKG+"/files/proofs104/"): break
        time.sleep(1)
    print(adb("pull","/data/user/0/"+PKG+"/files/proofs104/.",str(OUT/"proofs104")))
    if not (OUT/"proofs104"/("done-"+mode+".txt")).exists():
        print(shell("logcat","-b","crash","-d")[-1900:])
    route("home","home-"+mode,"DAY" if mode=="light" else "NIGHT")
    if mode=="light":
        for i in range(1,6):
            shell("input","swipe",510,1850,510,700,600)
            time.sleep(.8)
            shot("home-scroll-"+str(i))
        route("alarm","alarm")
        route("city","city")
        route("focus","limit")
        route("more","more")
    else:
        route("ramadan","ramadan","NIGHT")
        route("tasbih","counter","NIGHT")
        route("more","more-dark","NIGHT")
    shell("am","force-stop",PKG)

for mode in ("light","dark"):
    print((OUT/"proofs104"/(mode+".tsv")).read_text())
    assert (OUT/"proofs104"/("done-"+mode+".txt")).exists()
assert len(list((OUT/"proofs104").glob("native-*.png")))==19
