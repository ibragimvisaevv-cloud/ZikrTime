"""Isolated API 35. Real gestures, observable state and bounded independent retries."""
import os
import traceback
from pathlib import Path
src = Path("tools/ci/audio_journeys.py")
exec(compile(src.read_text().split("\ndef streaming_background_and_interruption():")[0], str(src), "exec"))
# Launcher probe provides a clock-safe UI hierarchy, independently of the application process.
widgets={}
stuff=Path('tools/ci/widgets_launcher.py').read_text().split("\nshell('pm','clear',PKG)")[0]
exec(compile(stuff,'widget_helpers','exec'),widgets)
ui=widgets["ui"]
epoch=time.monotonic()
stats={}
errors={}
run_type=os.environ["RUN_TYPE"]
def event(name,**row):
    entry=json.dumps(dict(elapsed=round(time.monotonic()-epoch,2),category=name,**row),ensure_ascii=False)
    print(entry,flush=True)
    with (OUT/"duration.jsonl").open("a") as f:f.write(entry+"\n")

def invoke(label,fn,*args):
    before=time.monotonic()
    try:
        result=fn(*args)
        stats[label]=stats.get(label,0)+1
        event(label,ok=True,n=stats[label],seconds=round(time.monotonic()-before,3),result=result)
        return True
    except Exception as e:
        errors[label]=errors.get(label,0)+1
        n=errors[label]
        event(label,ok=False,n=n,seconds=round(time.monotonic()-before,3),error=str(e)[:370])
        if n<=4:
            mark=f"{label}-{n}-error"
            (OUT/(mark+".txt")).write_text(traceback.format_exc())
            try:capture(mark)
            except Exception:pass
        return False

def dump(sample):
    name=f"{run_type}-{sample}"
    mem=shell("dumpsys","meminfo",PKG)
    gfx=shell("dumpsys","gfxinfo",PKG,"framestats")
    (OUT/(name+"-mem.txt")).write_text(mem)
    (OUT/(name+"-gfx.txt")).write_text(gfx)
    event("metrics",label=sample,pid=shell("pidof",PKG).strip(),mem=[s.strip() for s in mem.splitlines() if re.search(r"\bTOTAL(?: PSS)?:?\s+\d+",s)][:2],frame=[s.strip() for s in gfx.splitlines() if re.search("Total frames|Janky frames|percentile",s)][:6])

def scroll():
    shell("input","swipe",490,1510,490,470,380)
    time.sleep(.28)

def button(el):
    l,t,r,b=bounds(el)
    assert r>l and b>t
    shell("input","tap",(l+r)//2,(t+b)//2)
    time.sleep(.35)

def rec(name,length=40):
    logfile=(OUT/(name+".record.txt")).open("w")
    return subprocess.Popen(["adb","shell","screenrecord","--size","540x1080","--bit-rate","1400000","--time-limit",str(length),"/sdcard/"+name+".mp4"],stdout=logfile,stderr=subprocess.STDOUT)

def done(proc,name):
    if proc.poll() is None:subprocess.run(["adb","shell","pkill","-2","screenrecord"],timeout=10)
    proc.wait(timeout=15)
    adb("pull","/sdcard/"+name+".mp4",OUT/(name+".mp4"))

def profile():
    global profile_pid
    adb("install","debug.apk")
    adb("install","fixtures/widget-ui.apk")
    shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales","ru")
    seed("light",True,True)
    start("home")
    time.sleep(1.3)
    capture(run_type+"-home")
    dump("first")
    profile_pid=shell("pidof",PKG).strip()

def app_reader():
    open_route("quran")
    observe("quran_index_list")
    tap_control("quran_surah_1")
    root=observe("quran_tools")
    assert find_control(root,"quran_index_list") is None
    tags=[n.get("resource-id") for n in root.iter("node") if n.get("resource-id","").startswith("quran_")]
    if stats.get("reader",0)%25==0:capture("reader-"+str(stats.get("reader",0)),root)
    scroll()
    shell("input","keyevent","KEYCODE_BACK")
    time.sleep(.45)
    observe("quran_index_list")
    return tags[:6]

def resume_audio():
    before=probe()["player"]
    assert before["isPlaying"]
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(.8)
    root=ui()
    assert "launcher" in next(root.iter("node")).get("package","").lower(), "check foreground"
    assert shell("pidof",PKG).strip()==profile_pid, "process changed"
    if stats.get("background",0)%25==0:
        screenshot("launcher-"+str(stats.get("background",0)))
        (OUT/"media-session.txt").write_text(shell("dumpsys","media_session"))
        (OUT/"notifications.txt").write_text(shell("dumpsys","notification"))
    now=probe()["player"]
    assert now["surahId"]==before["surahId"]
    assert now["isPlaying"] and now["positionMs"]>before["positionMs"],(before,now)
    observe("audio_screen")
    return [before["positionMs"],now["positionMs"]]

def initial_download(surah):
    online(True)
    select(surah)
    state=probe()
    if not downloadable(surah,state):
        tap_control("audio_download_player")
    finished=wait_state(lambda x:(downloadable(surah,x) or {}).get("status") in {"COMPLETED","FAILED"},"No terminal download state",95)
    entry=downloadable(surah,finished)
    assert entry["status"]=="COMPLETED" and int(entry["bytesDownloaded"])>20000,entry
    capture("stored-"+str(surah))
    return entry

def audio(surah):
    open_route(surah=surah)
    observe("audio_screen")
    state=probe()["player"]
    if state["playWhenReady"]:tap_control("audio_stop")
    tap_control("audio_play_pause")
    started=playing(surah,timeout=12)["player"]
    assert started["durationMs"]>0
    if stats.get("audio",0)%25==0:capture("play-"+str(stats.get("audio",0)))
    # Transport controls are used on downloaded media. A near-end marker is
    # reset with the actual seek control before switching tasks.
    if started["durationMs"]-started["positionMs"]<12000:
        tap_control("audio_seek_back")
    invoke("background",resume_audio)
    tap_control("audio_stop")
    stopped=wait_state(lambda x:not x["player"]["playWhenReady"] and not x["player"]["isPlaying"],"Stop was not observed",10)
    return dict(surah=surah,started=started["positionMs"],stopped=stopped["player"]["positionMs"])

def pin():
    widgets["home"]()
    widgets["pin"]("CompactPrayerWidget")
    return refresh()

def refresh():
    widgets["probe"]("refresh")
    data=json.loads(adb("exec-out","run-as",PKG,"cat","files/widget-probe.json"))
    ident=next(w["id"] for w in data["widgets"] if w["provider"]=="CompactPrayerWidget")
    state=json.loads(adb("exec-out","run-as",PKG,"cat",f"files/widget-render-{ident}.json"))
    assert state["next"]==data["next"] and state["city"]=="moscow",state
    return state

def switch_task():
    open_route("home")
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(.9)
    root=ui()
    assert "launcher" in next(root.iter("node")).get("package","").lower()
    open_route("home")
    root=ui()
    assert next(root.iter("node")).get("package")==PKG

def mixed():
    t0=time.monotonic()
    invoke("widget-pin",pin)
    available=[]
    if invoke("download",initial_download,114):available.append(114)
    if available:online(False)
    else:online(True)
    rec_name="reader-audio-home"
    recorder=rec(rec_name)
    i=0
    while time.monotonic()-t0<3600 or (i<130 and min(stats.get(key,0) for key in ["audio","reader","background"])<100):
        if time.monotonic()-t0>5100:break
        i+=1
        if i==20 or (not available and i in [3,12]):
            # Only two small publisher recordings, no repeated remote downloads.
            if invoke("download",initial_download,112) and 112 not in available:available.append(112)
            if available:online(False)
        if i in (1,5,20,50,75,100) or i%25==0:
            dump(str(i))
        if i%5==1:invoke("widget-refresh",refresh)
        if errors.get("reader",0)<4 or i%10==0:
            invoke("reader",app_reader)
        if errors.get("audio",0)<5 or i%8==0:
            if not invoke("audio",audio,available[i%len(available)] if available else 114):
                invoke("task-return",switch_task)
        else:
            invoke("task-return",switch_task)
        if i==2:invoke("recording",done,recorder,rec_name)
        # Keep exercising other real sections even after individual targets have been met.
        if i%3==0 or i>100:
            target="knowledge prayer_journal focus quran more city prayer_settings reading_reminders apps progress azkar quiz guide language about".split()[(i//3)%15]
            open_route(target)
            first=ui()
            scroll()
            second=ui()
            if i<49:capture("section-"+target,second)
            event("navigation",route=target,changed=ET.tostring(first)!=ET.tostring(second))
        if i%15==0:
            (OUT/"appwidget.txt").write_text(shell("dumpsys","appwidget"))
            event("checkpoint",round=i,active_seconds=int(time.monotonic()-t0),ok=stats,errors=errors)
    dump("last")
    elapsed=time.monotonic()-t0
    event("end",rounds=i,active_seconds=int(elapsed),ok=stats,errors=errors)
    assert elapsed>=3600 and min(stats.get(key,0) for key in ["audio","reader","background"])>=100
    assert available and stats.get("widget-refresh") and stats.get("widget-pin")
    assert shell("pidof",PKG).strip()==profile_pid
    lines=shell("logcat","-d","-s","ZikrSavedState:D","*:S")
    (OUT/"saved-state.txt").write_text(lines)
    sizes=[int(x) for x in re.findall(r"bytes=(\d+)",lines)]
    if (OUT/"logcat.txt").exists():
        lines=(OUT/"logcat.txt").read_text(errors="replace")
        sizes+=[int(x) for x in re.findall(r"ZikrSavedState: bytes=(\d+)",lines)]
    event("state-size",count=len(sizes),peak=max(sizes,default=-1),tail=sizes[-5:])
    assert sizes and max(sizes)<150000

def count_check(i):
    value=prefs()
    displayed=int(value.get("tasbih_count","0"))
    per_day=sum(int(v) for k,v in value.items() if k.startswith("tasbih_day_"))
    event("tasbih-step",input=i,stored=displayed,daily=per_day)
    return displayed==i and per_day==i

def counter():
    shell("wm","size","720x1280")
    shell("wm","density",320)
    seed("dark",True,True)
    put_pref("tasbih_target","int","0")
    start("tasbih")
    time.sleep(6)
    screenshot("tasbih-ready")
    assert count_check(0)
    failures=[]
    record=rec("tasbih",28)
    for i in range(1,21):
        # The installed Cosmos scene handles the real ACTION_DOWN/up sequence.
        adb("shell","for n in $(seq 1 50); do input tap 360 704; sleep .08; done")
        time.sleep(.8)
        if not count_check(i*50):failures.append(i*50)
        if i==1:invoke("tasbih-recording",done,record,"tasbih")
        if i in (1,5,10,15,20):
            dump("tasbih-"+str(i*50))
            screenshot("tasbih-"+str(i*50))
        if i==1 and int(prefs().get("tasbih_count","0"))==0:raise AssertionError("WebView did not count the first batch")
    start("tasbih")
    time.sleep(4)
    screenshot("tasbih-restored")
    assert count_check(1000) and not failures,failures
    return dict(controlled_taps=1000,daily=1000,post_restart=1000)

def change_and_check():
    prev=prefs()
    code,english,label=("grozny","Grozny","Грозный") if prev.get("city")!="Грозный" else ("ufa","Ufa","Уфа")
    open_route("city")
    button(locate_control("android.widget.EditText","class"))
    shell("input","text",english)
    time.sleep(.6)
    shell("input","keyevent","KEYCODE_BACK")
    time.sleep(.3)
    tap_control(label,"text")
    after=prefs()
    assert after["city"]==label and after["city_id"]!=prev["city_id"],(after.get("city"),after.get("city_id"))
    open_route("prayer_settings")
    tap_control("prayer_change_source")
    city_key="prayer_v1_city_"+code+"_regional_prayers_preferred"
    old=after.get(city_key,"true")
    tap_control("prayer_calculation_mode" if old=="true" else "prayer_regional_mode")
    time.sleep(.4)
    state=prefs()
    mode=state.get(city_key)
    assert mode in ("true","false") and mode!=old,(mode,old,city_key)
    shell("input","keyevent","KEYCODE_BACK")
    time.sleep(.45)
    open_route("home")
    val=locate_control("prayer_schedule_source").get("text","")
    assert val and (mode=="true" or "расч" in val.lower()),(label,val,mode)
    if stats.get("city-source",0)%25==0:capture("city-source-"+str(stats.get("city-source",0)))
    return dict(id=after["city_id"],label=label,regional=mode,source=val)

def setting():
    before=prefs()
    wanted="light" if before["appearance"]=="dark" else "dark"
    open_route("more")
    tap_control("appearance_"+wanted)
    after=prefs()
    assert after["appearance"]==wanted
    start("more")
    time.sleep(.55)
    restored=prefs()
    for key in ["appearance","city","city_id","tasbih_count"]+[k for k in after if k.startswith("prayer_v1_")]:
        assert restored.get(key)==after.get(key),(key,after.get(key),restored.get(key))
    root=ui()
    assert next(root.iter("node")).get("package")==PKG
    if stats.get("setting",0)%25==0:capture("theme-"+str(stats.get("setting",0)),root)
    return dict(before=before["appearance"],restored=restored["appearance"],city=restored["city"])

def cycle():
    invoke("tasbih",counter)
    shell("wm","size","1080x2160")
    shell("wm","density",420)
    start("home")
    rec_name="city-source-theme"
    recorder=rec(rec_name)
    for i in range(1,111):
        for label,fn in [("city-source",change_and_check),("setting",setting)]:
            if stats.get(label,0)<100 and errors.get(label,0)<6:
                invoke(label,fn)
        if i==2:invoke("recording",done,recorder,rec_name)
        if i%10==0 or i in [1,3]:dump("cycle-"+str(i))
        if all(stats.get(k,0)>=100 or errors.get(k,0)>=6 for k in ("city-source","setting")):break
    event("end",rounds=i,ok=stats,errors=errors)
    assert stats.get("tasbih")==1 and stats.get("city-source")==100 and stats.get("setting")==100

profile()
if run_type=="mixed":mixed()
elif run_type=="cycles":cycle()
else:raise ValueError(run_type)
assert not errors,errors
