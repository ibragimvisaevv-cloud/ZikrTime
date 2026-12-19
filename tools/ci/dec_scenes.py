"""Diagnostic Android screenshots of unchanged builds. No external UI actions. Network state is recorded independently."""
import subprocess,time,re,xml.etree.ElementTree as ET,json,hashlib,sys,zipfile
from pathlib import Path
P='com.zikrtime.app'
out=Path('scene-results');out.mkdir(exist_ok=True)
events=[]
size,dpi,scale=sys.argv[1:]
width,height=map(int,size.split('x'))
def adb(*args,timeout=60):return subprocess.check_output(['adb',*map(str,args)],timeout=timeout)
def sh(*args):return adb('shell',*args).decode().strip()
def event(**kw):
    events.append(kw); print(json.dumps(kw,ensure_ascii=False),flush=True)
    (out/'events.json').write_text(json.dumps(events,ensure_ascii=False,indent=2))
def tree():
    for _ in range(7):
        time.sleep(.36)
        try:
            raw=adb('exec-out','uiautomator','dump','/dev/tty',timeout=18)
            root=ET.fromstring(raw[raw.index(b'<?xml'):raw.index(b'</hierarchy>')+12])
            if any(n.get('package')==P for n in root.iter('node')):return root
            info=[(n.get('package'),n.get('text') or n.get('resource-id')) for n in root.iter('node') if n.get('text') or n.get('resource-id')]
            event(info='interrupt',visible=info[:12],active=sh('dumpsys','window','windows').split('mCurrentFocus=')[-1][:130])
            if any('Pixel Launcher' in (v or '') and 'respond' in (v or '') for _,v in info):
                close=next((n for n in root.iter('node') if n.get('resource-id')=='android:id/aerr_close'),None)
                if close is not None:
                    x,y,u,v=map(int,re.findall('-?\\d+',close.get('bounds')))
                    sh('input','tap',(x+u)//2,(y+v)//2);time.sleep(2)
            elif any(q and ('launcher' in q or 'systemui' in q or q=='android') for q,_ in info):
                sh('cmd','statusbar','collapse')
                sh('wm','dismiss-keyguard')
                if _ in (1,4):open_route(*previous)
        except Exception as e:print(type(e).__name__,str(e)[:100])
    crash=adb('logcat','-b','crash','-d').decode(errors='replace')
    print(crash[:1800])
    (current/'interrupt.png').write_bytes(adb('exec-out','screencap','-p'))
    raise RuntimeError('No app in hierarchy')
def open_route(route,period='DAY',hide=False):
    global previous
    previous=(route,period,hide)
    res=sh('am','start','-S','-W','-n',P+'/.MainActivity','--es','qa_screen',route,'--es','qa_lang','ru','--ez','qa_onboarded','true','--es','qa_period',period,'--ez','qa_tilt','false','--ez','qa_parallax','false','--ez','qa_hide_scene',str(hide).lower())
    if 'Error' in res:raise RuntimeError(res)
    print('launch',route,period,res[:320],flush=True)
    time.sleep(2.7)
    timing=re.search(r'TotalTime:\s*(\d+)',res)
    event(info='launch',route=route,period=period,hide=hide,reading=int(timing.group(1)) if timing else None)
def capture(label,root=None,mem=None):
    if root is None:root=tree()
    text=[n.get('text') for n in root.iter('node') if n.get('package')==P and n.get('text')]
    if len(text)<2:raise ValueError((label,'empty'))
    ET.ElementTree(root).write(current/(label+'.xml'),encoding='UTF-8')
    data=adb('exec-out','screencap','-p')
    assert data.startswith(b'\x89PNG')
    dims=[int.from_bytes(data[i:i+4],'big') for i in [16,20]]
    assert dims==[width,height],dims
    (current/(label+'.png')).write_bytes(data)
    mem=mem or sh('dumpsys','meminfo',P)
    (current/(label+'.mem')).write_text(mem)
    summary=next((x for x in mem.splitlines() if 'TOTAL PSS:' in x),'')
    event(variant=variant,scene=label,dimensions=dims,heading=text[:3],appearance=sum(t=='Оформление' for t in text),memory=summary,sha256=hashlib.sha256(data).hexdigest())
    return root
assert '1' in [sh('getprop','ro.boot.qemu'),sh('getprop','ro.kernel.qemu')]
sh('input','keyevent','KEYCODE_WAKEUP')
sh('wm','dismiss-keyguard')
sh('settings','put','global','stay_on_while_plugged_in',3)
sh('settings','put','system','screen_off_timeout',1800000)
sh('settings','put','system','font_scale',scale)
sh('settings','put','system','accelerometer_rotation',0)
sh('settings','put','system','user_rotation',0)
sh('settings','put','system','time_12_24','24')
sh('wm','size',size);sh('wm','density',dpi)
sh('cmd','connectivity','airplane-mode','enable')
for radio in ['data','wifi']:sh('svc',radio,'disable')
cmd=sh('cmd','-l')
if 'ethernet' in cmd:
    try:print(sh('cmd','ethernet','help')[:680])
    except subprocess.CalledProcessError:print('ethernet help unavailable')
sh('settings','put','secure','location_mode',0)
time.sleep(2)
# Capture only the app. No submission controls or links are used. Airplane mode does not imply absence of virtual Ethernet.
routes=sh('ip','route','show','table','all')
active=[s.strip() for s in sh('dumpsys','connectivity').splitlines() if 'active default network' in s.lower()]
event(info='network',active=active,defaults=[l for l in routes.splitlines() if 'default via' in l])
event(info='emulator',sdk=sh('getprop','ro.build.version.sdk'),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'),plane=sh('settings','get','global','airplane_mode_on'),route=sh('ip','route')[:70])
assert sh('settings','get','global','airplane_mode_on')=='1'

current=out/'after'
current.mkdir(exist_ok=True)
variant='after'
apk=next(Path('after').rglob('*.apk'))
adb('logcat','-c')
assert 'Success' in adb('install',str(apk),timeout=120).decode()
assert 'versionCode=58 ' in sh('dumpsys','package',P)
event(info='install',variant=variant,code=58,sha=hashlib.sha256(apk.read_bytes()).hexdigest())
with zipfile.ZipFile(apk) as z:
    for name in ['nebula','horizon_dawn','horizon_night','horizon_portrait_day','horizon_portrait_night','sky_dawn','sky_night','sky_day','sky_sunset','tasbih_still']:
        matches=[p for p in z.namelist() if p.endswith('/'+name+'.webp')]
        assert len(matches)==1,(name,matches)
        packed=z.read(matches[0])
        event(info='apk-scene',variant=variant,name=name,path=matches[0],bytes=len(packed),sha256=hashlib.sha256(packed).hexdigest())
sh('cmd','locale','set-app-locales',P,'--user',0,'--locales','ru')
sh('cmd','uimode','night','no')
sh('input','keyevent','KEYCODE_WAKEUP')
sh('wm','dismiss-keyguard')
open_route('home')
tree()
samples=out/'samples'
samples.mkdir(exist_ok=True)
def opened(route,root):
    if route=='home':return any(n.get('resource-id')=='horizon_time' for n in root.iter('node'))
    return sum(n.get('text')=='Оформление' for n in root.iter('node'))==1
def movement(name):
    sh('input','swipe',width//2,int(height*.55),width//2,int(height*.38),530)
    time.sleep(.85)
    capture(name+'-moving')
    sh('input','swipe',width//2,int(height*.72),width//2,int(height*.18),570)
    time.sleep(.9)
    capture(name+'-scrolled')
# Four paired cold process restarts per screen. ABBA-BAAB counterbalances first and second positions.
for route in ['home','more']:
    open_route(route)
    assert opened(route,tree())
    for i,hide in enumerate([False,True,True,False,True,False,False,True],1):
        variant='before' if hide else 'after'
        current=out/variant
        current.mkdir(exist_ok=True)
        open_route(route,'DAY',hide)
        root=tree()
        assert opened(route,root)
        mem=sh('dumpsys','meminfo',P)
        sample=route+'-'+str(i)+'-'+('off' if hide else 'on')
        (samples/(sample+'.mem')).write_text(mem)
        ET.ElementTree(root).write(samples/(sample+'.xml'),encoding='UTF-8')
        pid=int(re.search(r'MEMINFO in pid (\d+)',mem).group(1))
        pss=int(re.search(r'TOTAL PSS:\s*(\d+)',mem).group(1))
        rss=int(re.search(r'TOTAL RSS:\s*(\d+)',mem).group(1))
        native=int(re.search(r'Native Heap:\s*(\d+)',mem).group(1))
        event(info='sample',name=sample,screen=route,idx=i,hide=hide,pid=pid,pss=pss,rss=rss,native=native)
        if i<=2:capture('home-day' if route=='home' else 'more',root,mem)
    variant='after'
    current=out/variant
    open_route(route)
    capture(route+'-start')
    movement(route)
for period in ['DAWN','SUNSET','NIGHT']:
    open_route('home',period)
    capture('home-'+period.lower())
sh('cmd','uimode','night','yes')
time.sleep(1)
for hide in [False,True]:
    variant='before' if hide else 'after'
    current=out/variant
    open_route('more','NIGHT',hide)
    capture('more-dark')
crash=adb('logcat','-b','crash','-d').decode(errors='replace')
(out/'crash.txt').write_text(crash)
assert 'Process: '+P not in crash
event(info='complete',native_frame_count=len([e for e in events if 'scene' in e]),samples=len([e for e in events if e.get('info')=='sample']))
