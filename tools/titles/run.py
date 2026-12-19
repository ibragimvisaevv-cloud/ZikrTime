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

W,H=600,1280
phase=os.environ['PHASE']
OUT=OUT/phase
OUT.mkdir(exist_ok=True)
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
def select():
    sh('am','force-stop',P)
    sh('pm','clear',P)
    sh('cmd','locale','set-app-locales',P,'--user','0','--locales',lang)
    adb('logcat','-c')
    def target(route):
        sh('am','start','-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','--ez','qa_onboarded','true','--es','qa_screen',route)
    target('home')
    waittag('home_change_city',limit=20)
    r=save('00-home')
    nav=next((x for x in r if x[5]and x[7]>W*.68 and x[9]>W*.9 and x[8]>H*.75 and x[10]<H-12 and x[10]-x[8]>56 and x[9]-x[7]<W*.28),None)
    btn=label(r,nav) if nav else ''
    tapped=False
    if nav:
        tapnode(nav)
        try:
            waittag('section_scroll',limit=4)
            tapped=True
        except RuntimeError:pass
    if not tapped:
        sh('am','force-stop',P)
        target('more')
        waittag('section_scroll',limit=15)
    time.sleep(.8)
    r=save('01-title')
    v=hit(r,'section_title') or next((x for x in r if x[2] and x[7]>=34 and x[8]<240),None)
    def measured(compact):
        s=adb('logcat','-d','-s','HorizonMeasure:I','*:S').splitlines()
        return next((x.split('HorizonMeasure: ')[-1]for x in s[::-1]if 'compact='+compact in x),'')
    control=hit(r,'theme_quick_toggle')
    report=measured('false')if phase=='after'else ''
    title=v[2] if v else ''
    result=dict(phase=phase,lang=lang,profile=profile,click=tapped,button=btn,title=title,top=v[7:11]if v else [],buttonBounds=control[7:11]if control else [],heading=bool(v and v[15]),layout=report)
    for i in range(3):
        sh('input','swipe',W//2,840,W//2,245,325);time.sleep(.6)
        r=dump()
        if hit(r,'section_compact_title')or phase=='before':break
    r=save('02-compact')
    compact=hit(r,'section_compact_title')
    result.update(collapsed=compact[2]if compact else '',small=compact[7:11]if compact else [],collapsedLayout=measured('true')if phase=='after'else '')
    result['ok']=bool(v and title and (phase=='before' or (result['heading'] and result['collapsed']==title and 'lines=1' in report and 'overflow=false' in report and 'lines=1' in result['collapsedLayout'] and 'overflow=false' in result['collapsedLayout'])))
    return result
start()
fails=0
for lang in ['ru','en','uz','tg','kk','ky','az','tr']:
    try:out=select()
    except Exception as e:
        traceback.print_exc()
        out=dict(phase=phase,lang=lang,profile=profile,failure=str(e)[:250],ok=False)
    print("ZTTITLE",json.dumps(out,ensure_ascii=False),flush=True)
    (OUT/(lang+'.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2))
    if not out['ok']:fails+=1
sock.sendall(b'end\n')
if fails:raise RuntimeError('Heading checks failed '+str(fails))