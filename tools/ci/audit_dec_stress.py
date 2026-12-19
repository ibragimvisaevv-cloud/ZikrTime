"""Repeatable, foreground-gated Android stress runs. Only the debug APK on a disposable emulator."""
import collections, csv, os, shlex, traceback
from pathlib import Path
src=Path("tools/ci/guide_journeys.py")
exec(compile(src.read_text().split("\ndef fresh_skip_and_upgrade():")[0],str(src),"exec"))
api=int(shell("getprop","ro.build.version.sdk").strip())
base=int(os.environ["PROFILE_SEED"])
assert api==int(os.environ["PROFILE_API"])
assert shell("getprop","ro.kernel.qemu").strip()=="1" or shell("getprop","ro.boot.qemu").strip()=="1"
epoch=time.monotonic()
OUT.mkdir(exist_ok=True)
(OUT/"screens").mkdir(exist_ok=True)
def log(kind,**row):
    entry=json.dumps(dict(kind=kind,api=api,elapsed=round(time.monotonic()-epoch,2),**row),ensure_ascii=False)
    print(entry,flush=True)
    with (OUT/"audit.jsonl").open("a") as f:f.write(entry+"\n")

def stats(tag):
    m=shell("dumpsys","meminfo",PKG)
    g=shell("dumpsys","gfxinfo",PKG,"framestats")
    (OUT/(tag+"-mem.txt")).write_text(m)
    (OUT/(tag+"-gfx.txt")).write_text(g)
    log("metrics",tag=tag,pid=shell("pidof",PKG).strip(),mem=[s.strip() for s in m.splitlines() if re.search(r"\bTOTAL(?: PSS)?:?\s+\d+",s)][:2],frame=[s.strip() for s in g.splitlines() if re.search("Total frames|Janky frames|percentile",s)][:6])

def dismiss_system():
    # Clear transient system trays, launcher and permission windows. Never authorize a prompt.
    subprocess.run(["adb","shell","cmd","statusbar","collapse"],capture_output=True,timeout=10)
    shell("input","keyevent","KEYCODE_BACK")
    shell("input","keyevent","KEYCODE_HOME")

def prepare(route,i):
    seed("dark" if api==34 else "light",True,True)
    start(route)
    for k in range(4):
        time.sleep(1.5 if k==0 else .7)
        root=ui()
        screen=next(root.iter("node"))
        owner=screen.get("package")
        words=[s[:60] for n in root.iter("node") if n.get("package")==PKG for s in (n.get("text") or n.get("content-desc"),) if s]
        if owner==PKG and len(words)>=2:
            (OUT/(f"{i:03d}-{route}.xml")).write_bytes(ET.tostring(root,encoding="utf-8"))
            if i<20 or i%8==0:
                try:screenshot(f"{i:03d}-{route}")
                except subprocess.CalledProcessError:
                    time.sleep(.9)
                    screenshot(f"{i:03d}-{route}-retry")
            return words
        log("not-ready",i=i,attempt=k,owner=owner,nodes=sum(1 for _ in root.iter("node")),words=len(words))
        if owner!=PKG:
            dismiss_system()
            start(route)
    raise RuntimeError("No accessible foreground content")

def launch_burst(i,route,quota):
    words=prepare(route,i)
    if i%10==0:stats(f"burst-{i}")
    number=base+i
    cmd=["adb","shell","am","instrument","-w","-e","seed",str(number),"-e","count",str(quota),"com.zikrtime.widgetprobe/.DumpInstrumentation"]
    with (OUT/"commands.sh").open("a") as f:
        f.write("# route="+route+" seed="+str(number)+"\n"+shlex.join(cmd)+"\n")
    raw=subprocess.check_output(cmd,text=True,timeout=130)
    match=re.search(r"AUDIT=(\{[^\n]*\})",raw)
    assert match,raw[-550:]
    data=json.loads(match[1])
    rows=adb("exec-out","run-as","com.zikrtime.widgetprobe","cat","files/trace.csv")
    (OUT/f"gestures-{i:03d}.csv").write_text(rows)
    count=sum(1 for _ in csv.DictReader(rows.splitlines()))
    assert count==data["gestures"]==data["taps"]+data["swipes"]==data["foreground"] and 0<=count<=quota
    log("burst",i=i,route=route,content=words[:5],**data)
    if data["reason"].startswith("window-"):
        dismiss_system()
    if data["reason"]=="input-rejected":
        raise RuntimeError("Gesture dispatch rejected")
    return data

def offline():
    if subprocess.run(["bash","tools/ci/stress_network_verify.sh","last_check"],capture_output=True,timeout=20).returncode:
        raise RuntimeError("Firewall or route verification failed")
    net=shell("dumpsys","connectivity")
    match=re.search(r"Active default network:\s*(\S+)",net)
    if not match or match[1].lower() not in ("none","null","0"):
        (OUT/"network-check.txt").write_text(net)
        raise RuntimeError("No confirmed network isolation")
offline()
adb("install","debug.apk")
adb("install","fixtures/widget-ui.apk")
import hashlib
apk_path=shell("pm","path",PKG).strip().splitlines()[0].split(":",1)[1]
actual=shell("sha256sum",apk_path).split()[0]
target=hashlib.sha256(Path("debug.apk").read_bytes()).hexdigest()
assert actual==target,(actual,target)
log('installed-debug',apk=actual)
(OUT/"permissions-before.txt").write_text(shell("dumpsys","package",PKG))
p=shell("dumpsys","package",PKG)
assert "versionCode=58 " in p
log("profile",base=base,resolution=shell("wm","size").strip(),density=shell("wm","density").strip(),
    font=shell("settings","get","system","font_scale").strip(),fingerprint=shell("getprop","ro.build.fingerprint").strip())
routes="home knowledge focus more quran azkar quiz prayer_journal prayer_settings city qibla progress reading_reminders guide apps alarm ramadan zakat quiz_cards language".split()
totals=collections.Counter()
byroute=collections.Counter()
seen=set()
issues=[]
for i in range(150):
    if totals["gestures"]>=10000:break
    if time.monotonic()-epoch>2850:break
    offline()
    route=routes[i%len(routes)]
    try:
        data=launch_burst(i,route,min(200,10000-totals["gestures"]))
        for key in ("gestures","taps","swipes","foreground","sampled","states","input_events"):
            totals[key]+=data[key]
        byroute[route]+=data["gestures"]
        if data["states"]>=2:seen.add(route)
        if i%5==4:log("progress",byroute=byroute,totals=totals,changed=sorted(seen))
    except Exception as ex:
        issues.append(i)
        (OUT/f"issue-{i:03d}.txt").write_text(traceback.format_exc())
        log("issue",i=i,route=route,error=str(ex)[:200])
        if len(issues)>=4 and totals["gestures"]==0:raise
        if len(issues)>15:raise
        dismiss_system()
        time.sleep(.5)
offline()
(OUT/"permissions-after.txt").write_text(shell("dumpsys","package",PKG))
log("summary",byroute=byroute,totals=totals,changed=sorted(seen),issues=issues)
assert totals["gestures"]==totals["foreground"]==10000
assert len(seen)>=8 and sum(v>=50 for v in byroute.values())>=12
assert not issues,issues
