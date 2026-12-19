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

    # A scrolled-away shortcut must never remain tappable below the compact header.
    shot=capture('opened')
    def target(tree,key):
        row=find_control(tree,key)
        assert row is not None, (key,[(r.get("text") or r.get('resource-id'))for r in tree.iter('node') if r.get('text') or r.get('resource-id')][:18])
        return bounds(row)
    x1,top,x2,bottom=target(shot,'home_quran_open')
    edge=target(shot,'horizon_panel')[1]
    collapse=edge-263
    metric('open',edge=edge,button=[x1,top,x2,bottom],collapse=collapse)
    covered=0
    for n,rate in enumerate([.81,.898,.97]):
        if n>0:
            open_home();time.sleep(1)
        dist=int(collapse*rate)+24
        shell("input","swipe",711,1730,711,1730-dist,1640)
        time.sleep(1.2)
        scrolled=capture('partial-'+str(n))
        offset=edge-target(scrolled,'horizon_panel')[1]
        x=(x1+x2)//2; y=(top+bottom)//2-offset
        ratio=offset/collapse
        metric('hidden-hit',x=x,y=y,ratio=ratio,still_accessible=find_control(scrolled,'home_quran_open')is not None)
        if ratio<.748 or y<82:continue
        shell('input','tap',x,y)
        time.sleep(2.5)
        clicked=ui()
        metric('active',n=n,labels=[a.get('resource-id') or a.get('text') for a in clicked.iter('node') if a.get('text') or a.get('resource-id')][:9])
        for attempt in range(3):
            try:
                clicked=capture('hit-'+str(n)+'-'+str(attempt))
                break
            except subprocess.CalledProcessError:
                metric('blank-sample',n=n,attempt=attempt)
                time.sleep(1.5)
        else: raise AssertionError("The content did not appear")
        metric('transition',n=n,opened_reader=find_control(clicked,'quran_index_list')is not None,still_home=find_control(clicked,'horizon_scroll')is not None)
        assert find_control(clicked, 'horizon_scroll') is not None
        assert find_control(clicked, 'quran_index_list') is None
        covered+=1
    assert covered>=2,covered
    metric('post-collapse-covered',n=covered)
    shell('input','swipe',400,332,400,1680,680)
    time.sleep(1.0)
    again=capture('reveal-again')
    x1,top,x2,bottom=target(again,'home_quran_open')
    shell('input','tap',(x1+x2)//2,(top+bottom)//2)
    observe('quran_index_list')
    metric('visible-button',opened=True)
    open_home()
    swipe_test('scroll')
    metric('end',done=True)
ver=58
sample(58)
