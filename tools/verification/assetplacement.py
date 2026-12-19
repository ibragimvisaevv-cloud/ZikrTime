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

shell("wm","density","360")
time.sleep(2)
seed("light",True,True)
tree=prefs_tree()
item=tree.find("string[@name='places_json']")
item.text=json.dumps({"places":[{"id":"sim-room","kind":"room","name":"Тестовая молельная комната","lat":55.7558,"lon":37.6173,"address":"Синтетический пример"}]},ensure_ascii=False)
tree.find("string[@name='places_at']").text=str(int(time.time()*1000))
write_tree(tree)
route("places","room")
for i in [1,2]:
    shell("input","swipe",520,1890,520,1220,680)
    time.sleep(1)
    shot("room-"+str(i))
shell("am","force-stop",PKG)
shell("am","start","-W","-a","android.settings.APPLICATION_DETAILS_SETTINGS","-d","package:"+PKG)
time.sleep(2)
if "com.android.settings" in shell("dumpsys","window","windows"):
    (OUT/"screens"/"icon.png").write_bytes(subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=20))
info=shell("dumpsys","package",PKG)
print("Application icon:",[l.strip() for l in info.splitlines() if "icon=" in l][-4:])
shell("wm","size","1920x1080")
shell("wm","density","240")
time.sleep(2)
for theme,period in [("light","DAY"),("dark","NIGHT")]:
    seed(theme,True,True)
    route("home","wide-home-"+theme,period)
    shell("am","force-stop",PKG)
shell("wm","size","1080x2400")
shell("wm","density","420")
time.sleep(2)
seed("dark",True,True)
route("tasbih","counter","NIGHT")
time.sleep(6)
shot("counter-wait")
shell("am","force-stop",PKG)
(OUT/"synthetic-prefs.xml").unlink(missing_ok=True)
