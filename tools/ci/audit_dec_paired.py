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

import traceback
ver=58
shell("settings","put","global","auto_time","0")
shell("settings","put","global","auto_time_zone","0")
shell("settings","put","system","time_12_24","24")
shell("wm","size","900x3630");shell("wm","density",320)
ru={}
for file in Path("app/src/main/res/values-ru").glob("*.xml"):
    for n in ET.parse(file).getroot():
        if n.tag=="string":ru[n.get("name")]=n.text
def texts(tr):return [n.get("text") or n.get("content-desc") or n.get("resource-id") for n in tr.iter("node") if n.get("text") or n.get("content-desc") or n.get("resource-id")]
def tap(n):
    l,t,r,b=bounds(n)
    shell("input","tap",(l+r)//2,(t+b)//2)
    time.sleep(.65)
def captured(name):
    tree=ui()
    capture(name,tree)
    return tree
def fasting():
    import datetime as dt
    from zoneinfo import ZoneInfo
    pref()
    expected=next(l.strip().split('\t')for p in Path("app/src/main/assets/prayer").glob("*.tsv")for l in p.read_text(encoding="utf-8-sig").splitlines()if l.startswith("grozny\t2026-03-01\t"))
    epoch=int(dt.datetime(2026,3,1,11,45,tzinfo=ZoneInfo("Europe/Moscow")).timestamp())
    shell("cmd","alarm","set-time",epoch*1000)
    open_home(route="ramadan")
    tr=captured("fast")
    values=texts(tr)
    assert all(any(value in t for t in values) for value in [expected[2],expected[6]]),(expected,values[:24])
    metric("fasting-clocks",schedule=expected,visible=values[:14])
    def day(t,n):
        return next(v for v in t.iter('node') if v.get("checkable")=='true' and v.get('content-desc','').startswith(str(n)+' марта'))
    now=day(tr,1);future=day(tr,3)
    assert future.get("enabled")=="false" and now.get("enabled")=="true"
    tap(future)
    assert not prefs().get("ramadan_fasts")
    tap(now)
    assert prefs().get("ramadan_fasts")==["2026-03-01"],prefs().get("ramadan_fasts")
    open_home(route="ramadan")
    tr=captured("checked")
    current=day(tr,1)
    assert current.get("checked")=="true"
    tap(current)
    assert not prefs().get("ramadan_fasts")
    metric("fasting-mark",future=False,restart=True,unmark=True)
    for shift,name in [(-1,"earlier"),(1,"later"),(0,"none")]:
        title=ru["ramadan_shift_"+name]
        tap_control(title,"text")
        assert int(prefs().get("ramadan_shift",-10))==shift
        open_home(route="ramadan")
        tree=captured("shift-"+name)
        assert int(prefs()["ramadan_shift"])==shift
        assert all(any(value in t for t in texts(tree)) for value in [expected[2],expected[6]])
        metric("fasting-shift",shift=shift,values=texts(tree)[:8])
def funds():
    pref()
    base={"cash":"8500.85","bank":"0","goods":"0","owed":"0","gold_g":"0","silver_g":"0","debts":"0","gold_price":"100.01","silver_price":"10.01","by":"gold"}
    invalid=ru['zakat_invalid_value']
    for case,changed,expect in [('zero',{'cash':''},'0 ₽'),('valid',{},'212,52 ₽'),('minus',{'bank':'-1'},invalid),('wrong',{'goods':'2..42'},invalid),('long',{'gold_g':'9'*128},invalid),('no-quotes',{'gold_price':'','silver_price':''},None),('debts',{'debts':'90000'},'0 ₽'),('silver',{'cash':'6000','by':'silver'},'150 ₽')]:
        values=base|changed
        put_pref("zakat_inputs","string",json.dumps(values))
        open_home(route="zakat")
        tr=captured("form-"+case)
        shown=texts(tr)
        assert expect is None or any(expect==t for t in shown),(case,expect,shown[:16])
        assert json.loads(prefs().get('zakat_inputs'))==values
        if case=='no-quotes':
            assert "—" in shown, shown[:14]
            tap_control(ru['zakat_update_prices'],'text')
            time.sleep(2)
            tr=captured("no-connection")
            assert json.loads(prefs()['zakat_inputs'])==values
            assert any(ru["zakat_prices_failed"] in t for t in texts(tr)),texts(tr)[-12:]
        metric("form",case=case,top=shown[:5])
def help_card():
    pref()
    open_home(route="more")
    for i in range(10):
        tr=ui()
        n=find_control(tr,"feedback_open")or find_control(tr,ru["qf_feedback"],"text")
        if n is not None:break
        shell("input","swipe",580,2740,580,1050,613)
    assert n is not None,texts(tr)[-14:]
    capture("help",tr)
    tap(n)
    time.sleep(1.3)
    tr=captured("help-blank-bot")
    assert any(q.get('package')==PKG for q in tr.iter('node'))
    metric('help-offline',foreground=True,no_bot=True)
failed=[]
for k,action in [('fasting',fasting),('funds',funds),('help',help_card)]:
    try:
        action()
        metric(k,passed=True)
    except Exception as exc:
        traceback.print_exc()
        failed.append(k)
        metric(k,passed=False,reason=str(exc)[:390])
metric("end",failures=failed)
assert not failed,failed
