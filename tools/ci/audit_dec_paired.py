"""Paired tests on disposable AVDs with real app APKs and synthetic private profiles."""
from pathlib import Path
import statistics,hashlib
c=Path("tools/ci/guide_journeys.py")
exec(compile(c.read_text().split("\ndef fresh_skip_and_upgrade():")[0],str(c),"exec"))
def metric(label,**kw):
    d=dict(test=label,version=ver,**kw)
    print("ZTMETRIC",json.dumps(d,ensure_ascii=False),flush=True)
    with (OUT/"metrics.jsonl").open("a") as out:out.write(json.dumps(d,ensure_ascii=False)+"\n")

def pref():
    seed("light",True,True)
    p=prefs_tree()
    for node in p.iter():
        key=node.get('name')
        if key=="city":node.text="Грозный"
        if key=="city_id":node.text="grozny"
        if key=="lat":node.set("value","43.3178")
        if key=="lon":node.set("value","45.6949")
    write_tree(p)
def open_home(period='NIGHT',route='home'):
    stamp=time.monotonic()
    report=shell("am","start","-S","-W","-n",PKG+"/.MainActivity","--es","qa_screen",route,
             "--es","qa_lang","ru","--es","qa_period",period)
    load=re.search(r"TotalTime:\s*(\d+)",report)
    if not load:raise AssertionError(report)
    time.sleep(.65)
    return int(load[1])
def dump(stage):
    memory=shell("dumpsys","meminfo",PKG)
    gfx=shell("dumpsys","gfxinfo",PKG,"framestats")
    (OUT/f"{ver}-{stage}-mem.txt").write_text(memory)
    (OUT/f"{ver}-{stage}-gfx.txt").write_text(gfx)
    def val(k,src=gfx):
        m=re.search(k+r'\s*[:=]\s*(\d+)',src)
        return int(m[1]) if m else None
    metric(stage,pss_kb=val('TOTAL PSS',memory),rss_kb=val('TOTAL RSS',memory),frames=val("Total frames rendered"),
           missed=val('Janky frames'),p50_ms=val('50th percentile'),p95_ms=val('95th percentile'))
def swipe_test(name,repeat=6):
    shell("dumpsys","gfxinfo",PKG,"reset")
    before=prefs()
    for i in range(repeat):
        for a,b in [(1610,525),(1400,600),(660,1510),(515,1700)]:
            shell("input","swipe",792,a,792,b,400)
            time.sleep(.22)
    dump(name)
    after=prefs()
    def marks(v):return {k:v[k] for k in v if k.startswith(('prayed_', 'journal_', 'tasbih_day_', 'quiz_'))}
    assert marks(before)==marks(after)
    metric("swipes",n=repeat*4,no_accidental_marks=True)
def action(*args):
    return subprocess.run(['adb','shell',*args],capture_output=True,timeout=20,text=True)
def try_pressure():
    shell('input','keyevent','KEYCODE_HOME')
    time.sleep(1.6)
    proc=shell('pidof',PKG).strip()
    for level in ['RUNNING_LOW','RUNNING_CRITICAL','COMPLETE']:
        x=action('am','send-trim-memory',PKG,level)
        metric('trim',level=level,rc=x.returncode,response=(x.stdout+x.stderr)[:200])
    st=action('cmd','devicestoragemonitor','force-low','-f')
    try:
        metric('storage-low-signal',rc=st.returncode,response=(st.stdout+st.stderr)[:200])
        time.sleep(1.8)
        x=action('am','start','-W','-n',PKG+'/.MainActivity')
        time.sleep(1)
        capture(str(ver)+'-return')
        profile=prefs()
        assert profile['city_id']=='grozny' and str(profile['limit'])=='37'
        metric('resume',same_process=proc==shell('pidof',PKG).strip(),city=profile['city_id'],limit=profile['limit'],returned=x.returncode)
    finally:
        if st.returncode==0:action('cmd','devicestoragemonitor','reset','-f')
def sample(code):
    global ver
    ver=code
    apk=Path(f"images/{ver}.apk")
    assert str(OUT)=='ci-out'
    adb("install",apk)
    shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales","ru")
    pref()
    metric('profile',sha256=hashlib.sha256(apk.read_bytes()).hexdigest(),screen=shell('wm','size').strip())
    t0=open_home();time.sleep(1.4)
    tree=capture(f'{ver}-night')
    assert find_control(tree,'home_change_city') is not None
    metric('first-launch',ms=t0)
    cold=[open_home() for _ in range(7)]
    metric('cold',ms=cold,median=statistics.median(cold))
    dump('ready')
    swipe_test('scroll')
    open_home('DAY')
    time.sleep(1)
    capture(f'{ver}-day')
    shell('input','swipe',633,1600,633,365,520)
    time.sleep(.9)
    capture(f'{ver}-rows')
    open_home('DAY','more')
    time.sleep(1)
    capture(f'{ver}-theme')
    try_pressure()
    dump('after-pressure')
    crash=shell("logcat","-d","-b","crash")
    assert ('Process: '+PKG) not in crash
    metric("done",package_ok=True)
    # Both locally installed instances were created by this ephemeral job.
    adb('uninstall',PKG)

for ver in [57,58]:
    try:sample(ver)
    except Exception as e:
        metric('failure',why=str(e)[:620])
        try:capture(str(ver)+'-failure')
        except Exception:pass
        raise
