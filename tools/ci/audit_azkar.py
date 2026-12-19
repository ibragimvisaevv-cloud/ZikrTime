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
    assert id in {'azkar_source','azkar_count','azkar_next','azkar_previous','azkar_morning_tab','azkar_evening_tab','reader_options','azkar_resume_day','azkar_restart_day'},id
    # Android Compose Dialog is a separate root. Its resource IDs may be absent.
    # Strict text lookup remains scoped to this package, with no external links.
    dialog_labels={'azkar_resume_day':'Продолжить чтение','azkar_restart_day':'Начать заново'}
    if id in dialog_labels:
        t=ui()
        assert 'Утренние азкары' in texts(t)
        assert all(label in texts(t) for label in dialog_labels.values())
        ctl=locate_control(dialog_labels[id],'text')
    else:
        ctl=locate_control(id)
    assert ctl.get('package')==PKG and ctl.get('enabled')!='false',(id,ctl.attrib)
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

EXPECTED={"morning":[["morning_kingdom",1,"Muslim 2723b · Hisn al-Muslim 77","О благе наступившего дня"],["morning_bika",1,"Abu Dawud 5068 (sahih, al-Albani)","С Тобой мы встречаем утро"],["ikhlas",3,"Qur’an 112:1–4 · Abu Dawud 5082 (hasan)","Сура «Аль-Ихляс»"],["falaq",3,"Qur’an 113:1–5 · Abu Dawud 5082 (hasan)","Сура «Аль-Фаляк»"],["nas",3,"Qur’an 114:1–6 · Abu Dawud 5082 (hasan)","Сура «Ан-Нас»"],["sayyid_istighfar",1,"Al-Bukhari 6306","Саййид аль-истигфар"],["bismillah_protection",3,"Abu Dawud 5088 (sahih, al-Albani)","С именем Аллаха"],["subhanallah_100",100,"Muslim 2692","Прославление и хвала"],["morning_creation_praise",3,"Muslim 2726a","Утреннее прославление"]],"evening":[["evening_kingdom",1,"Muslim 2723b","О благе наступившей ночи"],["evening_bika",1,"Abu Dawud 5068 (sahih, al-Albani)","С Тобой мы встречаем вечер"],["ikhlas",3,"Qur’an 112:1–4 · Abu Dawud 5082 (hasan)","Сура «Аль-Ихляс»"],["falaq",3,"Qur’an 113:1–5 · Abu Dawud 5082 (hasan)","Сура «Аль-Фаляк»"],["nas",3,"Qur’an 114:1–6 · Abu Dawud 5082 (hasan)","Сура «Ан-Нас»"],["sayyid_istighfar",1,"Al-Bukhari 6306","Саййид аль-истигфар"],["bismillah_protection",3,"Abu Dawud 5088 (sahih, al-Albani)","С именем Аллаха"],["subhanallah_100",100,"Muslim 2692","Прославление и хвала"],["evening_perfect_words",3,"At-Tirmidhi 3604b (sahih, Darussalam)","Защита совершенными словами Аллаха"]]}
LOCALIZED={"tr":"Bugünün hayrını dilemek","az":"Bu günün xeyrini diləmək","uz":"Bugungi kunning yaxshiligini so‘rash","tg":"Дархости хайри имрӯз","kk":"Бүгінгі күннің жақсылығын тілеу","ky":"Бүгүнкү күндүн жакшылыгын тилөө","ru":"О благе наступившего дня","en":"Asking for the good of the day"}

def previous_day():
    data=state()
    data['morning']['day']='2023-01-02'
    put_pref('azkar_reading_v2','string',json.dumps(data))
    start_route()

def verify_profile():
    profile()
    hit('azkar_evening_tab')
    capture('evening1',observe('azkar_source'))
    assert state()['evening']['index']==0
    hit('azkar_morning_tab')
    assert state()['morning']['index']==1
    event('switch',index=state()['morning']['index'])
    for i in range(1,9):
        fast_scroll()
        hit('azkar_next',f'finish-{i+1}' if i==8 else None)
        if i<8:assert state()['morning']['index']==i+1
    end=state()
    event('skipped',complete=end['morning']['complete'],counts=end['morning']['counts'],progress=countEvents(),returned=end['morning']['index'])
    assert countEvents()==0 and not end['morning']['complete'] and end['morning']['index']==1
    capture('unmarked')
    fast_scroll()
    hit('azkar_previous')
    assert state()['morning']['index']==0
    previous_day()
    hit('azkar_resume_day','resume')
    assert state()['morning']['counts']=={'morning_kingdom':1}
    previous_day()
    hit('azkar_restart_day','restart')
    assert state()['morning']['counts']=={} and state()['morning']['index']==0
    assert state()['evening']['sessionId']==end['evening']['sessionId']
    event('day',restart=state()['morning']['counts'],evening_preserved=True)

def all_cards():
    for idx,period in enumerate(('morning','evening')):
        start_route()
        if period=='evening':hit('azkar_evening_tab')
        for i,(ident,n,cite,title) in enumerate(EXPECTED[period]):
            t=capture(f'{period}-{i+1}-head',observe('azkar_source'))
            assert title in texts(t),(title,texts(t)[:8])
            assert state()[period]['index']==i
            hit('azkar_source')
            sheet=capture(f'{period}-{i+1}-cite')
            assert cite in texts(sheet),(cite,texts(sheet)[:3])
            back()
            fast_scroll()
            if n==100:
                for j in range(5):
                    hit('azkar_count',n=20)
                    assert state()[period]['counts'][ident]==(j+1)*20,state()[period]['counts']
                    if j==2:
                        start_route()
                        if period=='evening':hit('azkar_evening_tab')
                        assert state()[period]['index']==i and state()[period]['counts'][ident]==60
                        fast_scroll()
            else:hit('azkar_count',n=n)
            assert state()[period]['counts'][ident]==n
            assert countEvents()==idx
            event('card',period=period,id=ident,count=n,source=cite)
            hit('azkar_next',f'{period}-{i+1}-count')
        assert state()[period]['complete'] and countEvents()==idx+1
        assert sum(state()[period]['counts'].values())==118
        event('complete',period=period,total=118,progress=countEvents())
    start_route('progress')
    capture('progress')
    assert prefs()['total_answered']=='37' and json.loads(prefs()['azkar_reading_v1'])['evening']['index']==2

def languages_and_rotation():
    for lang,label in LOCALIZED.items():
        start_route('azkar',lang)
        t=capture('language-'+lang,observe('azkar_title'))
        assert label in texts(t),(lang,label,texts(t)[:8])
        event('locale',language=lang,label=label)
    put_pref('appearance','string','dark')
    start_route()
    hit('reader_options')
    t=capture('text-size')
    assert '85%' in texts(t) and '150%' in texts(t),texts(t)[:8]
    slider=find_control(t,'reader_scale')
    if slider is None:
        candidates=[n for n in t.iter('node') if n.get('class')=='android.widget.SeekBar' and n.get('package')==PKG]
        assert len(candidates)==1,'Expected unique slider'
        slider=candidates[0]
    assert slider.get('package')==PKG
    l,u,r,b=visible_bounds(t,slider)
    assert r-l>80 and b>u
    shell('input','tap',r-10,(b+u)//2)
    time.sleep(.8)
    capture('maximum')
    back()
    shell('wm','size','900x2100')
    shell('settings','put','system','font_scale','1.35')
    time.sleep(2)
    capture('large-font',observe('reader_options'))
    locate_control('azkar_arabic')
    capture('large-arabic')
    hit('azkar_count','large-controls')
    assert state()['morning']['counts']=={'morning_kingdom':1}
    before=state()
    shell('settings','put','system','user_rotation',1)
    time.sleep(2)
    capture('landscape',observe('reader_options'))
    shell('settings','put','system','user_rotation',0)
    time.sleep(2)
    capture('portrait',observe('reader_options'))
    assert state()==before
    event('rotation',restored=True,count=state()['morning']['counts'])

if __name__=='__main__':
    try:
        verify_profile()
        all_cards()
        languages_and_rotation()
    except Exception:
        traceback.print_exc()
        try:
            t=capture('failure')
            event('failure',labels=[x[:69] for x in texts(t)[:9]])
        except Exception:pass
        raise
