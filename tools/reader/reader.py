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
    return 'mInputShown=true' in raw or 'mIsInputViewShown=true' in raw

lang='ru'
data=dict(screens=[],heads={},silent=[],small=[])
TB='com.google.android.marvin.talkback'
svc=TB+'/'+TB+'.TalkBackService'
def act(name):
    time.sleep(.8)
    r=dump()
    focus=[dict(role=x[3],text=label(r,x)[:100],id=x[1],bounds=x[7:11],heading=x[15]) for x in r if x[17]]
    view=dict(step=name,pkg=latest.get('pkg'),focused=focus,headings=[x[2]for x in r if x[15]])
    if latest.get('pkg')==P:save(name,r)
    elif latest.get('pkg')==TB:view['system_dialog']=[x[2] for x in r if x[2]][:5]
    print('ZT_READER '+json.dumps(view,ensure_ascii=False),flush=True)
    return r
def launch():
    sh('am','start','-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
def status():
    proof=sh('dumpsys','accessibility')
    (OUT/'service.txt').write_text(proof)
    print("ZT_SERVICE",json.dumps([l.strip()[:420]for l in proof.splitlines() if any(k in l for k in ('TalkBackService','touchExplorationEnabled','TouchExploration','TalkBack','mIsTouchExplorationEnabled','isAccessibilityEnabled','isTouchExplorationEnabled','enabledServices'))][:18]))
    print('ZT_ENABLED',sh('settings','get','secure','enabled_accessibility_services'),sh('settings','get','secure','touch_exploration_enabled'))
def step(name,how):
    r=dump()
    if latest['pkg']!=P:return False
    if how=='swipe':
        sh('input','touchscreen','swipe',W//5,H//2,W*4//5,H//2,90)
    elif how=='keys':
        sh('input','keycombination','KEYCODE_ALT_LEFT','KEYCODE_DPAD_RIGHT')
    elif how=='tab':
        sh('input','keyevent','61')
    result=act(name)
    return latest['pkg']==P
start()
sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
launch();waittag('onboarding_next',limit=18)
old=sh('settings','get','secure','enabled_accessibility_services')
if old not in ('','null'):raise RuntimeError('Unexpected existing accessibility service')
try:
    if 'package:'+TB not in sh('pm','list','packages',TB):raise RuntimeError('Built-in TalkBack unavailable')
    sh('settings','put','secure','enabled_accessibility_services',svc)
    sh('settings','put','secure','accessibility_enabled','1')
    time.sleep(8)
    status()
    r=act('00-enabled')
    if latest['pkg']==TB:
        sh('input','keyevent',4)
        act('00-closed')
    launch()
    time.sleep(2)
    act('01-return')
    for n in range(5):step('02-swipe-'+str(n),'swipe')
    for n in range(4):step('03-shortcut-'+str(n),'keys')
    for n in range(3):step('04-tab-'+str(n),'tab')
    for page in [1,2]:
        rows,v=waittag('onboarding_next',limit=7)
        if latest.get('pkg')!=P or not v:break
        print("ZT_CLICK_NEXT",call('click',n=v[0]))
        time.sleep(1.25)
        act('05-step-'+str(page))
        for n in range(5):step('06-page-'+str(page)+'-swipe-'+str(n),'swipe')
    if latest.get('pkg')==P:status()
finally:
    sh('settings','put','secure','accessibility_enabled','0')
    sh('settings','delete','secure','enabled_accessibility_services')
    sock.sendall(b'end\n')
