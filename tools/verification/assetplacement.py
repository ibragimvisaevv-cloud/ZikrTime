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

shell("wm","size","1920x1080")
shell("wm","density","240")
time.sleep(2)
for theme,period in [("light","DAY"),("dark","NIGHT")]:
    seed(theme,True,True)
    route("home","wide-home-"+theme,period)
    shell("am","force-stop",PKG)
(OUT/"synthetic-prefs.xml").unlink(missing_ok=True)
