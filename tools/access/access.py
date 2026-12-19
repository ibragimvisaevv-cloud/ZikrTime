"""External accessibility probe, no direct app state access."""
import csv, datetime as dt, json, os, re, socket, subprocess as sp, sys, time, traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
D=Path(__file__).parent
P='com.zikrtime.app'
A=P+'/.MainActivity'
PROBE='com.zikrtime.cityprobe'
OUT=Path('evidence')
def adb(*args, binary=False):
    data=sp.check_output(['adb',*map(str,args)],timeout=15,stderr=sp.STDOUT)
    return data if binary else data.decode('utf-8','replace').strip()
def sh(*args):return adb('shell',*args)
def start():
    global stream,sock
    proc=sp.Popen(['adb','shell','am','instrument','-w',PROBE+'/.CityProbe'],stdout=(OUT/'probe.log').open('a'),stderr=sp.STDOUT)
    for _ in range(60):
        time.sleep(.15)
        try:
            sock=socket.create_connection(('127.0.0.1',18187),timeout=10)
            stream=sock.makefile('rwb')
            call('time')
            return
        except (OSError,ValueError):pass
    raise RuntimeError('probe unavailable: '+(OUT/'probe.log').read_text()[-500:])
def call(action,**fields):
    stream.write((json.dumps(dict(a=action,**fields))+'\n').encode())
    stream.flush()
    reply=json.loads(stream.readline())
    if 'error' in reply: raise RuntimeError(reply['error'])
    return reply
def dump():
    global latest
    latest=call('dump')
    return latest['rows']

latest={}
profile=os.environ['PROFILE']
W,H=(640,1280) if profile=='compact' else (720,1560)
def langvalues(lang):
    folder=Path("app/src/main/res")/('values' if lang=='en' else 'values-'+lang)
    return {v.get("name"):v.text for x in folder.glob("*.xml") for v in ET.parse(x).getroot().findall("string")}
def hit(rows,tag):
    return next((v for v in rows if v[1]==tag or v[1].endswith('/'+tag) or tag=='$input' and v[11]),None)
def label(rows,v):
    if not v:return ''
    labels=[]
    for n in rows[v[0]:]:
        if n!=v and n[22]<=v[22]:break
        for j in [2,4,19,20]:
            if n[j] and n[j] not in labels:labels.append(n[j])
    return ' '.join(labels)
def save(screen,rows=None):
    if rows is None:rows=dump()
    out=OUT/lang
    out.mkdir(exist_ok=True)
    (out/(screen+'.json')).write_text(json.dumps(rows,ensure_ascii=False))
    if call('shot').get('saved'):(out/(screen+'.jpg')).write_bytes(adb('exec-out','run-as',PROBE,'cat','files/current.jpg',binary=True))
    data["screens"].append(screen)
    data['heads'][screen]=[label(rows,x)[:75]for x in rows if x[15]]
    for x in rows:
        if not x[5] or not x[23] or not x[13] or not (x[9]>x[7] and x[10]>x[8]):continue
        txt=label(rows,x)
        if not txt:data["silent"].append([screen,x[1],x[3],x[7:11]])
        if min(x[9]-x[7],x[10]-x[8])<96:
            data['small'].append([screen,x[1]or txt[:24],x[7:11]])
    return rows
def swipe(up=True):
    sh('input','swipe',W//2,int(H*(.67 if up else .48)),W//2,int(H*(.48 if up else .67)),315)
    time.sleep(.28)
def waittag(tag,scroll=0,limit=6):
    begin=time.monotonic()
    while True:
        r=dump(); n=hit(r,tag)
        if n and latest.get('pkg')==P:return r,n
        if time.monotonic()-begin>limit:break
        time.sleep(.17)
    for step in range(abs(scroll)):
        if latest.get('pkg')!=P:break
        swipe(scroll>0)
        r=dump();n=hit(r,tag)
        if n:return r,n
    raise RuntimeError(tag+' unavailable, package='+latest.get('pkg')+' labels='+str([x[1] or x[2] for x in r if x[1] or x[2]])[:305])
def tap(tag):
    rows,v=waittag(tag)
    x,y=(v[7]+v[9])//2,(v[8]+v[10])//2
    assert latest.get('pkg')==P and 0<x<W and 0<y<H
    sh("input","tap",x,y);time.sleep(.45)
def focus(tag):
    rows,v=waittag(tag)
    status=call('afocus',n=v[0])
    rows,x=waittag(tag)
    data['focus'].append(dict(tag=tag,label=label(rows,x),action=status.get('ok',False),focused=x[17] or status.get('focused',False)))
def hasime():
    raw=sh('dumpsys','input_method')
    first=re.search(r'\bmInputShown=(true|false)',raw)
    if first:return first[1]=='true'
    first=re.search(r'\bmIsInputViewShown=(true|false)',raw)
    return bool(first and first[1]=='true')
def run():
    sh('am','force-stop',P)
    sh('pm','clear',P)
    sh('cmd','locale','set-app-locales',P,'--user','0','--locales',lang)
    data['icon']=False
    sh('input','keyevent',3);time.sleep(1)
    sh('input','swipe',W//2,int(H*.84),W//2,int(H*.14),410);time.sleep(1.2)
    r=dump()
    if 'launcher' in latest['pkg']:
        icon=next((x for x in r if re.match('^(Зикр[- ]?тайм|Зікір[- ]?тайм|Zikr[ -]?Time)',x[2] or x[4],re.I)),None)
        if icon:
            save('00-drawer',r)
            sh('input','tap',(icon[7]+icon[9])//2,(icon[8]+icon[10])//2)
            time.sleep(3.9)
            dump()
            data['icon']=latest['pkg']==P
    if not data['icon']:
        sh('am','start','-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
    waittag('onboarding_next',limit=16)
    time.sleep(.75)
    r=save('01-welcome')
    data['welcome']=label(r,hit(r,'onboarding_next'))
    data['start_translation']=data['welcome']==vals['action_start']
    theme=hit(r,'theme_quick_toggle')
    data['theme']=label(r,theme)
    data['theme_expected']=vals['appearance_light' if profile=='compact' else 'appearance_dark']
    if theme:focus('theme_quick_toggle')
    focus('onboarding_next')
    for _ in range(3):
        sh('input','keyevent',61)
        time.sleep(.23);r=dump()
        data['tab_order'].append([(x[1],label(r,x)[:55])for x in r if x[14]])
    tap('onboarding_next');waittag('onboarding_step_1')
    r=save('02-language')
    data['title_translation']=any(x[2]==vals['onboarding_language_title']for x in r)
    data['radio_labels']=[x[19] for x in r if x[19] and x[5] and x[13]]
    data['radio_labels_localized']=bool(data['radio_labels'])and all(s in [vals['a11y_choice_selected'],vals['a11y_choice_unselected']] for s in data['radio_labels'])
    if hit(r,'onboarding_back'):focus('onboarding_back')
    tap('onboarding_next');waittag('onboarding_step_2')
    r=save('03-city')
    data['city_translation']=any(x[2]==vals['onboarding_city_title']for x in r)
    rows,entry=waittag('$input',6,.35)
    if entry[10]>H*.83:swipe()
    r=save('04-search')
    data['input_empty']=label(r,hit(r,'$input'))
    focus('$input')
    tap('$input');time.sleep(.8)
    data['ime']=hasime()
    r=save('05-keyboard')
    if not hit(r,'$input') or not hit(r,'$input')[14]:
        raise RuntimeError('edit focus missing after tap')
    sh('input','text','Grozny');time.sleep(.57)
    r=save('06-typed')
    x=hit(r,'$input')
    data['typed']=x[2] if x else ''
    data['input_label_after']=label(r,x)
    data['input_hint_after']=x[20] if x else ''
    data['keyboard_result_visible']=bool(hit(r,'choose_city_grozny'))
    data['result_name']=label(r,hit(r,'choose_city_grozny'))
    data['result_is_radio']=any('RadioButton' in y[3] for y in r)
    result=hit(r,'choose_city_grozny')
    data['choice_description']=result[19] if result else ''
    data['choice_localized']=data['choice_description']==vals['a11y_choice_unselected']
    data['result_bounds']=result[7:11] if result else []
    data['result_tall']=bool(result and (result[10]-result[8])>=96)
    data['keyboard_focused']=bool(x and x[14])
    if data["ime"]:
        sh('input','keyevent',4);time.sleep(1.0)
        data["keyboard_closed"]=not hasime()
        waittag('onboarding_step_2')
    sh('input','keyevent',4);time.sleep(.45)
    r=save('07-back')
    data['system_back']=hit(r,'onboarding_step_1') is not None
    if data['system_back']:
        tap('onboarding_next');waittag('onboarding_step_2')
        rows,entry=waittag('$input',6,.35)
        if entry[10]>H*.83:swipe()
        tap('$input');time.sleep(.7)
        if hit(dump(),'$input')[2] !='Grozny':sh('input','text','Grozny')
        time.sleep(1.2)
        r=save('08-city-confirm')
        data['before_choose_ime']=hasime()
        if hit(r,'choose_city_grozny') and latest.get('pkg')==P:
            tap('choose_city_grozny');waittag('onboarding_step_3')
            time.sleep(.8);r=save('09-schedule')
            data['picked']=bool(hit(r,'onboarding_step_3'))
            data['picked_closed_ime']=not hasime()
            data['schedule_title']=any(x[2]==vals['settings_prayer_times']for x in r)
            if lang=='ru':
                tap('onboarding_next');waittag('onboarding_step_4')
                tap('onboarding_next');waittag('guide_skip')
                tap('guide_skip');waittag('home_change_city',limit=10)
                snap=save('10-home')
                data['tabs']=[(x[1],label(snap,x)[:75],x[7:11])for x in snap if x[5] and x[8]>H*.8]
                waittag('home_quran_open',5,.5)
                tap('home_quran_open')
                waittag('quran_surah_1',6,.5)
                tap('quran_surah_1')
                waittag('quran_fullscreen',limit=9)
                tap('quran_fullscreen')
                waittag('quran_exit_fullscreen',limit=9)
                r=save('11-reader')
                data['exit_label']=label(r,hit(r,'quran_exit_fullscreen'))
        else:
            data['picked']=False
    data['finished']=True
start()
data=None
fail=0
for lang in ['ru','en','uz','tg','kk','ky','az','tr']:
    vals=langvalues(lang)
    data=dict(lang=lang,profile=profile,heads={},screens=[],silent=[],small=[],tab_order=[],focus=[],finished=False)
    try:run()
    except Exception as e:
        if isinstance(e,sp.CalledProcessError):print(e.output[:360])
        fail+=1
        data['failure']=str(e)[:360]
        traceback.print_exc()
        try:
            if latest.get('pkg')==P:save('failure')
        except Exception as e2:print(e2)
    (OUT/(lang+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print("ZTA11Y "+json.dumps(data,ensure_ascii=False),flush=True)
try:sock.sendall(b'end\n')
except OSError:pass
if fail:raise RuntimeError('UI flow failures '+str(fail))
