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

lang='ru'
vals=langvalues(lang)
data=dict(screens=[],heads={},silent=[],small=[])
def check(case,ok,**details):
    row=dict(case=case,ok=bool(ok),**details)
    print("ZTCUT "+json.dumps(row,ensure_ascii=False),flush=True)
    (OUT/'checks.jsonl').open('a').write(json.dumps(row,ensure_ascii=False)+'\n')
def startapp():
    sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
    sh('am','start','-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
    waittag('onboarding_next',limit=18)
def textnode(r,x):
    return next((v for v in r if v[2]==x or v[4]==x),None)
def tapnode(n):
    assert latest.get('pkg')==P and n
    sh('input','tap',(n[7]+n[9])//2,(n[8]+n[10])//2);time.sleep(.8)
def closeime():
    if hasime():sh('input','keyevent',4);time.sleep(.7)
def write(text):
    r,n=waittag('$input',6,.35)
    if n[10]>H*.83:swipe()
    r,n=waittag('$input')
    tapnode(n)
    time.sleep(.5)
    sh('input','text',text);time.sleep(1.2)
def first():
    tap('onboarding_next');waittag('onboarding_step_1')
    tap('onboarding_next');waittag('onboarding_step_2')
def run():
    startapp()
    r=save('01-cutout')
    check('title',bool(hit(r,'onboarding_next')),status=sh("settings","get","global","animator_duration_scale"),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'))
    first()
    write('zzxyz')
    r=save('02-empty')
    reset=textnode(r,vals['action_reset'])
    check('no-results',bool(reset),ime=hasime(),texts=[x[2]for x in r if x[2]][:14])
    if not reset:
        closeime()
        for _ in range(3):
            r=dump();reset=textnode(r,vals['action_reset'])
            if reset:break
            swipe()
    if reset:tapnode(reset)
    r=save('03-reset')
    check('reset',bool(hit(r,'$input')and 'zzxyz' not in hit(r,'$input')[2]))
    if not hit(r,'$input'):swipe(False)
    write('Petropavlovsk')
    r=save('04-long-result')
    n=hit(r,'choose_city_petropavlovsk_kamchatsky')
    check('long-name-above-keyboard',bool(n),ime=hasime(),label=label(r,n),query=label(r,hit(r,'$input')))
    def screen(name):
        time.sleep(1.0)
        r=dump()
        print('ZTSCREEN',name,latest.get('pkg'),[(x[1]or x[3],x[2],x[14]) for x in r if x[2]or x[14]][:22])
        if latest.get('pkg')=='com.google.android.permissioncontroller':
            check('no-accidental-permission',False,where=name)
            sh('input','keyevent',4);time.sleep(.7)
            r=dump()
        assert latest.get('pkg')==P
        r=save(name)
        return r
    sh('input','keyevent',66)
    r=screen('05-after-search')
    check('search-action',not hasime()and hit(r,'$input')and 'Petropavlovsk' in hit(r,'$input')[2],page=[x[1]for x in r if x[1]][:10])
    closeime()

    sh('settings','put','system','user_rotation',1)
    time.sleep(2)
    r=screen('06-horizontal')
    for _ in range(5):
        if hit(r,'$input'):break
        sh('input','swipe',800,510,800,308,300);time.sleep(.5)
        r=screen('06-horizontal-scroll')
    x=hit(r,'$input')
    check('rotation-query',x and 'Petropavlovsk' in x[2],size=r[0][7:11],query=label(r,x))
    sh('settings','put','system','user_rotation',0);time.sleep(2)
    r=screen('07-return')
    for _ in range(4):
        if hit(r,'$input'):break
        swipe()
        r=screen('07-portrait-scroll')
    x=hit(r,'$input')
    check('restore-query',x and 'Petropavlovsk' in x[2],size=r[0][7:11],query=label(r,x))
    if hit(r,'$input')and 'Petropavlovsk' not in hit(r,'$input')[2]:
        if hit(r,'$input')[2]:call('text',n=hit(r,'$input')[0],v='')
        write('Petropavlovsk')
    r,n=waittag('choose_city_petropavlovsk_kamchatsky',5,.5)
    tapnode(n)
    waittag('onboarding_step_3')
    r=save('08-city')
    check('long-city-card',bool(hit(r,'city_schedule_card')),text=[x[2]for x in r if x[2]][:10])
    sh('input','touchscreen','swipe',1,H//2,W*3//5,H//2,220)
    time.sleep(1)
    r=save('09-gesture')
    check('left-edge-back',bool(hit(r,'onboarding_step_2')),current=[x[1]for x in r if x[1]][:10])
    if not hit(r,'onboarding_step_2'):sh('input','keyevent',4);time.sleep(.7)
    r=save('10-city-return')
    x=hit(r,'$input')
    if x and x[2]:
        call('text',n=x[0],v='')
        time.sleep(.5)
    closeime()
    write('Petropavlovsk')
    r=save('11-selected')
    x=hit(r,'choose_city_petropavlovsk_kamchatsky')
    check('radio-selected',bool(x and (x[16] or x[12] or x[19])),state=x[12:26] if x else [],name=label(r,x))
    closeime()
    sh('input','keyevent',4);time.sleep(.6)
    r=save('12-language')
    if not hit(r,'onboarding_step_1'):return
    eng=textnode(r,'English')
    if eng:tapnode(eng);time.sleep(2)
    r=save('13-language-en')
    check("explicit-english",label(r,hit(r,'onboarding_next'))==langvalues("en")["action_continue"],next=label(r,hit(r,'onboarding_next')))
    ru=textnode(r,'Русский')
    if ru:tapnode(ru);time.sleep(2)
    r=save('14-language-ru')
    check("explicit-russian",label(r,hit(r,'onboarding_next'))==langvalues("ru")["action_continue"],next=label(r,hit(r,'onboarding_next')))
    if hit(r,'theme_quick_toggle'):
        a=label(r,hit(r,'theme_quick_toggle'))
        tap('theme_quick_toggle');time.sleep(1)
        r=save('15-theme')
        b=label(r,hit(r,'theme_quick_toggle'))
        check("theme-quick",bool(b and b!=a),before=a,after=b)
start()
try:run()
except Exception as e:
    if isinstance(e,sp.CalledProcessError):print(e.output[:360])
    traceback.print_exc()
    if latest.get('pkg')==P:save('failure')
    raise
finally:
    sock.sendall(b'end\n')
