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
def profile_state(label0):
    system=sh('cmd','overlay','list').splitlines()
    info=sh('dumpsys','window','displays').splitlines()
    print('ZT_NAV',label0,sh('settings','get','secure','navigation_mode'),sh('settings','get','secure','user_setup_complete'),[(v.strip())for v in system if 'navbar' in v or '[x]' in v and 'cutout' in v][:12],flush=True)
    (OUT/(label0+'.txt')).write_text('\n'.join(v for v in info if 'Cutout' in v or 'NavigationBar' in v or 'navigationBars' in v))
    return system
def snapshot(tag):
    time.sleep(.8)
    r=dump()
    if latest.get('pkg')!=P:
        print('Unexpected system window',latest.get('pkg'))
        raise RuntimeError('Unexpected window after '+tag)
    return save(tag,r)
def main():
    startapp()
    profile_state('gesture')
    first()
    write('Grozny')
    r=snapshot('01-ime-search')
    assert hasime()and hit(r,'$input')[14]
    # The system keyboard action is at the lower right in this AVD, without any text suggestions tapped.
    print('ZT_DISPLAY',sh('wm','size'),sh('wm','density'))
    sh('input','tap',668,1164)
    r=snapshot('02-ime-search-result')
    check('IME search',not hasime() and hit(r,'$input') and hit(r,'$input')[2]=='Grozny',ime=hasime(),field=label(r,hit(r,'$input')))
    closeime()
    r,n=waittag('$input',6,.35)
    tapnode(n)
    time.sleep(.7)
    assert hasime()
    sh('input','keyevent','KEYCODE_NUMPAD_ENTER')
    r=snapshot('03-numpad-enter')
    check('Numpad Enter',not hasime()and hit(r,'$input')and hit(r,'$input')[2]=='Grozny',ime=hasime(),field=label(r,hit(r,'$input')))
    closeime()
    r,n=waittag('choose_city_grozny',5,.5)
    tapnode(n)
    waittag('onboarding_step_3')
    r=snapshot('04-schedule')
    sh('settings','put','global','animator_duration_scale','1')
    sh('settings','put','global','transition_animation_scale','1')
    sh('settings','put','global','window_animation_scale','1')
    time.sleep(.6)
    done=False
    for i,(start,end,y,ms) in enumerate([(7,388,731,170),(712,339,635,170),(0,390,500,130),(719,310,883,230),(7,571,917,340)]):
        if not hit(r,'onboarding_step_3'):break
        sh('input','touchscreen','swipe',start,y,end,y,ms)
        time.sleep(.7)
        r=snapshot('05-edge-'+str(i))
        if hit(r,'onboarding_step_2'):done=True;break
    check('edge back with system animation',done,attempts=i+1)
    sysui=sh('dumpsys','activity','service','com.android.systemui/.SystemUIService')
    lines=[x.strip()for x in sysui.splitlines() if re.search('EdgeBack|EdgeWidth|mAllowGesture|mEdgeHeight|mIsBackGestureAllowed|mIsGesturalModeEnabled|mBackGesture|BackGestureClassifier|mIsNavBarShown|mIsNavBarTransient|mNavBarMode|EdgeSwipe|mCurrentRotation',x)]
    print("ZTEDGE",lines[:28])
    if not done:
        # Keep an app page open, use normal motion and the same user interaction with more samples.
        sh('input','touchscreen','swipe',12,631,533,641,430)
        r=snapshot('05-edge-slow')
        check('edge-back-second',bool(hit(r,'onboarding_step_2')))
        if hit(r,'onboarding_step_2'):done=True
    if not done:
        sh('input','keyevent',4)
        r=snapshot('05-key-back')
    assert hit(r,'onboarding_step_2')
    system=profile_state('before-buttons')
    if not any('com.android.internal.systemui.navbar.threebutton' in v for v in system):
        check('three-button mode available',False)
        return
    sh('cmd','overlay','enable-exclusive','--category','com.android.internal.systemui.navbar.threebutton')
    time.sleep(2)
    system=profile_state('buttons')
    assert any('[x] com.android.internal.systemui.navbar.threebutton' in v for v in system)
    r=snapshot('06-buttons')
    assert hit(r,'onboarding_step_2') and not hasime()
    sh('input','tap',180,1512)
    r=snapshot('07-buttons-back')
    check('three-button back',bool(hit(r,'onboarding_step_1')),text=[x[1]for x in r if x[1]][:10])
start()
try:main()
finally:sock.sendall(b'end\n')
