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
    seed(palette,True,True)
    p=prefs_tree()
    for node in p.iter():
        key=node.get('name')
        if key=="city":node.text="Грозный"
        if key=="city_id":node.text="grozny"
        if key=="lat":node.set("value","43.3178")
        if key=="lon":node.set("value","45.6949")
    write_tree(p)


import glob,datetime as dt,traceback
ver=58
palette='light'
shell('wm','size','900x3500')
shell('wm','density',265)
shell('settings','put','system','font_scale','1.0')
shell('settings','put','global','auto_time','0')
shell('cmd','alarm','set-time',str(int(dt.datetime(2026,3,1,10,0,tzinfo=dt.timezone.utc).timestamp()*1000)))
pref()
def labels(t):
    return [n.get('text') or n.get('content-desc') for n in t.iter('node') if n.get('text')or n.get('content-desc')]
def snapshot(s):
    t=capture(s)
    metric(s,labels=labels(t)[:40])
    return t
def raw_values():
    return json.loads(prefs().get('zakat_inputs','{}'))
def type_number(field,v):
    tap_control('zakat_'+field)
    shell('input','text',v)
    time.sleep(.8)
    if 'mInputShown=true' in shell('dumpsys','input_method'):shell('input','keyevent',4)
    time.sleep(.8)
    assert raw_values().get(field)==v[:128],(field,v,raw_values())
def see_due(t,due):
    assert (due+'₽') in [re.sub(r'\s','',v) for v in labels(t)],labels(t)[:5]
def prices():
    pref()
    start('zakat')
    observe('zakat_cash')
    r=snapshot('empty')
    assert '—' in labels(r)
    type_number('cash','1000000')
    type_number('gold_price','10000')
    start('zakat')
    observe('zakat_cash')
    see_due(snapshot('amount'),"25000")
    type_number('debts','150000')
    start('zakat')
    observe('zakat_cash')
    see_due(snapshot('nisab-inclusive'),"21250")
    type_number('silver_g','1')
    start('zakat')
    t=snapshot('missing-silver-price')
    assert '—' in labels(t)
    type_number('silver_price','100')
    start('zakat')
    see_due(snapshot('both-quotes'),"21252,5")
    metric('assets-verified',values=raw_values())
    for test in range(2):
        buttons=[n for n in ui().iter('node') if 'обновить' in n.get('text','').lower()]
        assert buttons
        l,t,r,b=bounds(buttons[0])
        shell('input','tap',(l+r)//2,(t+b)//2)
        time.sleep(2)
        x=snapshot('cbr-offline-'+str(test))
        see_due(x,'21252,5')
def bad():
    pref()
    start('zakat')
    observe('zakat_cash')
    type_number('cash','8'*140)
    start('zakat')
    t=snapshot('capped')
    assert '—' in labels(t)
    assert len(raw_values()['cash'])==128
    type_number('bank','12.4.3')
    start('zakat')
    t=snapshot('malformed-decimal')
    assert '—' in labels(t)
def ramadan():
    pref()
    start('ramadan')
    t=snapshot('ramadan-grozny')
    def boxes(r):return [n for n in r.iter('node') if n.get('checkable')=='true' and (n.get('class')=='android.widget.CheckBox' or (n.get('text')or'').isdigit())]
    assert all(x in str(labels(t)) for x in ('05:20','17:49'))
    a=boxes(t)
    metric("boxinfo",boxes=len(a),check=[(n.get('text'),n.get('checked'),n.get('enabled'))for n in a])
    assert len(a)>=15
    def press(n):
        l,t,r,b=bounds(n)
        shell('input','tap',(l+r)//2,(t+b)//2)
        time.sleep(.4)
    assert a[0].get('checked')=='false'
    press(a[0])
    t=snapshot('fast-marked')
    assert boxes(t)[0].get('checked')=='true'
    start('ramadan')
    t=snapshot('fast-restarted')
    a=boxes(t)
    assert a[0].get('checked')=='true'
    assert a[-1].get('enabled')=='false'
    press(a[-1])
    assert boxes(ui())[-1].get('checked')=='false'
    press(a[0])
    r=snapshot('fast-restored')
    assert boxes(r)[0].get('checked')=='false'
    res={}
    for path in glob.glob('app/src/main/res/values-ru/*.xml'):
        for item in ET.parse(path).getroot():
            if item.get('name','').startswith('ramadan_shift'):res[item.get('name')]=''.join(item.itertext())
    for tag in ['earlier','later','none']:
        text=res['ramadan_shift_'+tag]
        tap_control(text,'text')
        start('ramadan')
        snapshot('shift-'+tag)
def helpbutton():
    pref()
    start('more')
    for visit in ['first','retry']:
        tap_control('feedback_open')
        time.sleep(.8)
        t=snapshot('offline-'+visit)
        assert any(n.get('package')==PKG for n in t.iter('node'))
        assert locate_control('feedback_open').get('enabled')=='true'
def compact():
    pref()
    shell('wm','size','600x1400')
    shell('wm','density',320)
    shell('settings','put','system','font_scale','1.4')
    start('more')
    locate_control('settings_guide')
    snapshot('compact-140')
    tap_control('settings_guide')
    observe('guide_screen')
    snapshot('compact-open')
issues=[]
for action in [prices,bad,ramadan,helpbutton,compact]:
    try:action();metric('verified',case=action.__name__)
    except Exception as e:
        issues.append(action.__name__);traceback.print_exc()
        try:snapshot(action.__name__+'-inspection')
        except:pass
assert not issues,issues
