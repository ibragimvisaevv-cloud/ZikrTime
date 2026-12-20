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
W,H=900,1900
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
    time.sleep(1.0)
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
    time.sleep(.8)
    rows,v=waittag(tag)
    if tag!='$input' and v[5] and v[23]:
        if call('click',n=v[0]).get('ok'):
            time.sleep(1.0)
            return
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

lang='en'
vals=langvalues(lang)
phase=os.environ['PHASE']
OUT=OUT/phase
OUT.mkdir(exist_ok=True)
data=dict(screens=[],heads={},silent=[],small=[])
def launch():
    print('ZT_LANG',sh('getprop','persist.sys.locale'))
    sh('am','start','-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
    waittag('onboarding_next',limit=23)
    tap('onboarding_next');waittag('onboarding_step_1')
    tap('onboarding_next');waittag('onboarding_step_2')
    rows,entry=waittag('$input',6,.35)
    if entry[10]>H*.83:swipe()
    tap('$input');time.sleep(.8)
    sh('input','text','Grozny');time.sleep(.9)
    waittag('choose_city_grozny')
    save('01-city')
    tap('choose_city_grozny')
    # Release builds can advance straight from a permission page into the guide.
    # Choose the visible action from one tree per iteration. A disappearing
    # onboarding page must not keep the probe waiting for an obsolete button.
    for attempt in range(14):
        time.sleep(1.05)
        r=dump()
        if latest.get('pkg')!=P:continue
        if hit(r,'home_change_city') and not hit(r,'guide_screen'):break
        tag=next((k for k in ('guide_skip','guide_skip_welcome','onboarding_next') if hit(r,k)),None)
        if not tag:continue
        n=hit(r,tag)
        print('ZT_NAV',attempt,tag,n[7:11])
        if n[5] and n[23] and call('click',n=n[0]).get('ok'):
            time.sleep(.65)
        else:
            fresh=dump()
            button=hit(fresh,tag)
            if latest.get('pkg')==P and button and button[5] and button[23]:tapnode(button)
    waittag('home_change_city',limit=10)
    save('02-home')
def tapnode(n):
    assert latest.get('pkg')==P and n and n[5] and n[23]
    x,y=(n[7]+n[9])//2,(n[8]+n[10])//2
    assert 0<x<W and 0<y<H
    sh('input','tap',x,y)
    time.sleep(.8)
def switch(tag=None,title=None,verify_only=False):
    for i in range(13):
        r=dump()
        assert latest.get('pkg')==P
        if tag:n=hit(r,tag)
        else:
            candidates=[v for v in r if v[5]and v[23]and (v[24] or v[3].endswith('Switch'))and (not title or title in label(r,v))]
            n=candidates[0] if candidates else None
        if n and n[10]-n[8]>=55 and n[8]>35 and n[10]<H-45:
            return r,n
        if n and n[8]<55:swipe(False)
        else:swipe()
    print('ZT_NO_SWITCH',tag,title,[(x[1]or x[3],label(r,x)[:100],x[12],x[24])for x in r if x[5]],flush=True)
    raise RuntimeError('Switch unavailable')
def configure():
    launch()
    time.sleep(1)
    # This is the ordinary in-app alarm entry point, also used by its notification.
    sh('am','start','-n',A,'-f','0x20000000','--es','open','alarm')
    time.sleep(2.5)
    for i in range(18):
        r=dump()
        if latest.get('pkg')==P and any(x[2]==vals['alarm_title'] for x in r):break
        time.sleep(.65)
    assert latest.get('pkg')==P and any(x[2]==vals['alarm_title'] for x in r)
    save('03-alarm-settings')
    for attempt in range(2):
        r,s=switch()
        print('ZT_SETTINGS',[(v[1],v[2],v[12])for v in r if v[1]or v[2]][:17],s[7:11])
        assert s[8]<850 and s[7]>400
        if not s[12]:
            tapnode(s)
            time.sleep(1.5)
        raw=sh('dumpsys','alarm')
        if any('tag=' in line and '.FAJR_ALARM' in line for line in raw.splitlines()):break
        time.sleep(.8)
    assert any('tag=' in line and '.FAJR_ALARM' in line for line in raw.splitlines())
    save('04-alarm-enabled')
    sh('input','keyevent',3)
    time.sleep(2)
start()
try:
    configure()
except Exception:
    r=dump()
    if latest.get('pkg')==P:
        print('ZT_UI_FAIL',[(x[1],x[2][:85])for x in r if x[1]or x[2]][:28])
        save('troubleshooting',r)
    raise
finally:
    sock.sendall(b'end\n')
