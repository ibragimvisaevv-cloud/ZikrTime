"""Android CI. Measure exact release where supported and exercise unmodified debug resources."""
import hashlib
import shlex
import os
import traceback
import collections
from pathlib import Path
src = Path("tools/ci/guide_journeys.py")
exec(compile(src.read_text().split("\ndef fresh_skip_and_upgrade():")[0], str(src), "exec"))

API = int(shell("getprop", "ro.build.version.sdk").strip())
assert API == int(os.environ['ANDROID_TEST_API'])
EPOCH = time.monotonic()
FAIL=[]
events=0
def emit(kind, **fields):
    row = json.dumps(dict(at=round(time.monotonic()-EPOCH, 2),kind=kind,api=API,**fields),ensure_ascii=False)
    print(row,flush=True)
    with (OUT/"audit.jsonl").open("a") as out: out.write(row+"\n")

def attempt(label,run):
    try:
        run()
    except Exception as e:
        FAIL.append(label)
        (OUT/(label+"-error.txt")).write_text(traceback.format_exc())
        emit("failure",case=label,error=str(e)[:160])
        try: screenshot(label+"-error")
        except Exception: pass

def mem(label):
    m=shell("dumpsys", "meminfo", PKG)
    (OUT/(label+"-mem.txt")).write_text(m)
    g=shell("dumpsys","gfxinfo",PKG,"framestats")
    (OUT/(label+"-gfx.txt")).write_text(g)
    emit("metrics",label=label,pid=shell("pidof",PKG).strip(),mem=[s.strip() for s in m.splitlines() if re.search(r"\bTOTAL(?: PSS)?:?\s+\d+",s)][:2],
         frame=[s.strip() for s in g.splitlines() if re.search("Total frames|Janky frames|percentile",s)][:6])

def startup(label):
    cmd=shell("am","start","-S","-W","-n",PKG+"/.MainActivity")
    (OUT/(label+"-startup.txt")).write_text(cmd)
    assert "Status: ok" in cmd,cmd
    time.sleep(2)
    root=capture(label)
    labs=labels(root)
    assert labs, "No app labels in foreground"
    emit("startup",label=label,timing=cmd.splitlines(),labels=labs[:5])
    mem(label)

def labels(root):
    return [t[:72] for n in root.iter("node") if n.get("package")==PKG for t in (n.get("text") or n.get("content-desc"),) if t]

def release():
    pkg=PKG+"/.MainActivity"
    adb("install","previous.apk")
    startup("previous")
    before=shell("dumpsys","package",PKG)
    adb("install","-r","signed.apk")
    after=shell("dumpsys","package",PKG)
    fields=r"(?m)^\s*((?:firstInstallTime|userId|appId)=.*)$"
    info=sorted(re.findall(fields,before))
    assert info and info==sorted(re.findall(fields,after)),"Installer metadata changed"
    emit("upgrade",kept=info,package=[l.strip() for l in after.splitlines() if "versionCode=" in l])
    startup("signed-upgraded")
    assert "Success" in shell("pm","clear",PKG)
    for i in range(3): startup("signed-cold-"+str(i))

def tour(route):
    start(route)
    time.sleep(1.25)
    if route=="widgets":
        screenshot(route)
        emit("preview",route=route,pid=shell("pidof",PKG).strip())
        return
    root=capture(route)
    entries=labels(root)
    assert entries, "Empty app labels"
    emit("screen",route=route,labels=entries[:5],text_count=len(entries),
         enabled_clickable=sum(n.get("enabled")=="true" and n.get("clickable")=="true" for n in root.iter("node")))
    if route in ("focus","prayer_settings","more","knowledge","home","prayer_journal","quran","city","apps","reading_reminders","zakat","guide"):
        shell("input","swipe",60,1520,60,430,350)
        time.sleep(.65)
        after=capture(route+"-swipe")
        emit("swipe",route=route,changed=entries!=labels(after))
    if route in ("focus","home","tasbih","quran"): mem(route)

def social():
    subprocess.run([sys.executable,'tools/ci/social_limits_ui.py'],check=True,timeout=390)
    emit("social",status="home, setup, quiz ×3, ten minutes earned")

def random_run(idx,route):
    global events
    mark=f"seed-{idx:02d}-{route}"
    # A finite, recorded seed for each 500-event burst. Re-enter a known route
    # every burst and sample the foreground and accessibility tree at both ends.
    seedval=2026121900+API*100+idx
    seed("dark",True,True)
    start(route)
    time.sleep(.65)
    a=capture(mark+"-start")
    first=labels(a)
    assert first,"No application content before random burst"
    flags=["monkey","-p",PKG,"-s",str(seedval),"--throttle","45","--pct-touch","65","--pct-motion","23","--pct-nav","7","--pct-majornav","5","-v","500"]
    cmd=["adb","shell",*flags]
    with (OUT/"commands.sh").open("a") as f: f.write(shlex.join(cmd)+"\n")
    with (OUT/(mark+".log")).open("w") as f:
        proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
        watch=[]
        t0=time.monotonic()
        while proc.poll() is None:
            if time.monotonic()-t0>170:
                proc.kill(); raise TimeoutError("monkey timeout")
            time.sleep(3)
            focus=shell("dumpsys","window","windows")
            focus=[l.strip() for l in focus.splitlines() if "mCurrentFocus" in l or "mFocusedApp" in l]
            if not focus:
                focus=[l.strip() for l in shell("dumpsys","window").splitlines() if "mCurrentFocus" in l or "mFocusedApp" in l]
            png=subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=30)
            watch.append({"elapsed":round(time.monotonic()-t0,1),"windows":focus,"sha256":hashlib.sha256(png).hexdigest()})
    (OUT/(mark+"-samples.json")).write_text(json.dumps(watch,indent=2))
    raw=(OUT/(mark+".log")).read_text(errors="replace")
    matches=re.findall(r"Events injected:\s*(\d+)",raw)
    n=int(matches[-1]) if matches else 0
    events+=n
    b=capture(mark+"-end")
    last=labels(b)
    hits=sum(any(PKG in l for l in s["windows"]) for s in watch)
    emit("random",seed=seedval,route=route,requested=500,injected=n,rc=proc.returncode,
         foreground=hits,samples=len(watch),distinct_samples=len({w["sha256"] for w in watch}),
         before=first[:4],after=last[:4],labels_changed=first!=last,
         dropped=[s for s in raw.splitlines() if "Dropped:" in s][-1:])
    if idx%5==4:mem(mark)
    assert n==500 and proc.returncode==0,(n,proc.returncode)
    if not hits or not last: emit("check-coverage",route=route,seed=seedval)

if API==35:
    attempt("signed-upgrade",release)
    subprocess.run(["adb","uninstall",PKG],capture_output=True,timeout=60)
adb("install","debug.apk")
attempt("debug-first-launch",lambda:startup("debug-first-launch"))
if API==35:attempt("social-limits",social)
seed(["light","dark","light"][[26,31,35].index(API)],True,True)
if API==26:
    shell("wm","size","720x1280")
    shell("wm","density",360)
    shell("settings","put","system","font_scale","1.5")
elif API==31:
    shell("wm","size","1080x1920")
    shell("wm","density",420)
    shell("settings","put","system","font_scale","1.15")
routes="home focus knowledge more city prayer_settings prayer_journal reading_reminders quran quran_audio azkar quiz quiz_cards tasbih apps alarm qibla about guide progress shop shop_seller shop_product places zakat ramadan widgets language review training block_limit block_prayer onboarding_welcome onboarding_language onboarding_city onboarding_perms onboarding_finish"
for route in routes.split():
    attempt("tour-"+route,lambda:tour(route))
shell("wm","size","1080x2160")
shell("wm","density",420)
shell("settings","put","system","font_scale",1)
# No external network or app writes during fuzzing.
probe=subprocess.run(["adb","shell","ip route"],text=True,capture_output=True,timeout=10)
(OUT/"route-before-monkey.txt").write_text(probe.stdout)
assert not re.search(r"^default via",probe.stdout,flags=re.M),"unexpected guest network after isolation"
fuzz="home knowledge focus more quran azkar quiz tasbih prayer_journal prayer_settings city qibla progress reading_reminders guide apps alarm ramadan zakat quiz_cards"
for idx,route in enumerate(fuzz.split()):
    attempt(f"random-{idx:02d}",lambda:random_run(idx,route))
emit("summary",failures=FAIL,events=events)
assert not FAIL and events==10000,(FAIL,events)
