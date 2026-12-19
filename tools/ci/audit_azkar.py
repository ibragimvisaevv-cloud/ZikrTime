from pathlib import Path
import traceback
h=Path('tools/ci/guide_journeys.py')
exec(compile(h.read_text().split('\ndef fresh_skip_and_upgrade():')[0],str(h),'exec'))
def screenshot(name):
    (OUT/'screens'/(name+'.png')).write_bytes(subprocess.check_output(['adb','exec-out','screencap','-p'],timeout=45))
def event(v,**kv):
    msg=json.dumps(dict(group=v,**kv),ensure_ascii=False)
    print("ZIKR-AZKAR",msg,flush=True)
    with (OUT/'observations.jsonl').open('a')as f:f.write(msg+'\n')
def start_route(route='azkar',lang='ru'):
    shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales",lang)
    time.sleep(.6)
    shell('am','start','-S','-W','-n',PKG+'/.MainActivity','--es','qa_screen',route,'--es','qa_lang',lang)
    time.sleep(1.7)
def state():return json.loads(prefs().get('azkar_reading_v2','{}'))
def countEvents():
    return sum('material:azkar:' in json.dumps(x) for x in json.loads(prefs().get('personal_progress_ledger','{}')).get('events',[]))
def back():shell('input','keyevent',4);time.sleep(.8)
def texts(t):return [n.get('text') for n in t.iter('node') if n.get('text')]
def fast_scroll(down=True):
    if down:shell('input','swipe',64,1780,64,425,105)
    else:shell('input','swipe',64,420,64,1770,120)
    time.sleep(.95)
def button(id,name=None):
    assert id in {'azkar_source','azkar_count','azkar_next','azkar_previous','azkar_morning_tab','azkar_evening_tab','reader_options'},id
    ctl=locate_control(id)
    assert ctl.get('package')==PKG
    x,y,r,b=bounds(ctl)
    if name:screenshot(name)
    return ((x+r)//2,(y+b)//2)
def hit(id,name=None,n=1):
    xy=button(id,name)
    assert id=='azkar_count' or n==1
    if n==1:shell('input','tap',*xy)
    else:
        assert 1<n<=100
        adb("shell",f"for i in $(seq 1 {n}); do input tap {xy[0]} {xy[1]}; sleep .06; done")
    time.sleep(.5)
def profile():
    seed('light',True,True)
    put_pref('total_answered','int','37')
    put_pref('azkar_reading_v1','string','{"last":"evening","evening":{"index":2}}')
    start_route('knowledge')
    capture('knowledge')
    tap_control('Утренние азкары','text')
    assert state()['morning']['index']==0
    capture('morning-1',observe('azkar_source'))
    hit('azkar_source')
    sheet=capture('source')
    assert any('2723b' in x for x in texts(sheet)),texts(sheet)[:3]
    back()
    fast_scroll()
    hit('azkar_count','controls')
    assert state()['morning']['counts']=={'morning_kingdom':1}
    hit('azkar_next')
    assert state()['morning']['index']==1
    start_route()
    after=state()
    assert after['morning']['index']==1 and sum(after['morning']['counts'].values())==1
    assert prefs()['total_answered']=='37' and json.loads(prefs()['azkar_reading_v1'])['evening']['index']==2
    event('preserved',after=after['morning']['index'],counts=after['morning']['counts'])
def select_tab(title):
    t=ui()
    matches=[n for n in t.iter('node') if n.get('text')==title and n.get('package')==PKG]
    assert len(matches)==1,(title,texts(t)[:6])
    x,y,r,b=visible_bounds(t,matches[0]);assert r-x>24 and b-y>15
    shell('input','tap',(x+r)//2,(y+b)//2)
    time.sleep(.65)

def before():
    profile()
    select_tab('Вечерние азкары')
    capture('evening1',observe('azkar_source'))
    assert state()['evening']['index']==0
    select_tab('Утренние азкары')
    assert state()['morning']['index']==1
    event('switch',index=state()['morning']['index'])
    for i in range(1,9):
        fast_scroll()
        hit('azkar_next',f'finish-{i+1}' if i==8 else None)
        if i<8:assert state()['morning']['index']==i+1
    end=state()
    observed=countEvents()
    event('skipped',complete=end['morning']['complete'],counts=end['morning']['counts'],progress=observed)
    assert observed==1 and end['morning']['complete'] and sum(end['morning']['counts'].values())==1
    start_route('progress')
    capture('progress')
    start_route('azkar','tr')
    t=capture('tr')
    event('tr',mixed=any('Asking for' in x for x in texts(t)),labels=texts(t)[:8])
if __name__=='__main__':
    try:before()
    except Exception:
        traceback.print_exc()
        try:
            t=capture('failure')
            event('failure',labels=[x[:69] for x in texts(t)[:9]])
        except Exception:pass
        raise
