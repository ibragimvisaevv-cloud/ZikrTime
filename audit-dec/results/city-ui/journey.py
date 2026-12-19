"""Observe UI + real AlarmManager + real AppWidgetHost. No private preferences, app test flags or app internals. Exact visible names mapped to unique IDs."""
import csv, datetime as dt, json, os, re, socket, subprocess as sp, sys, time, traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
D=Path(__file__).parent
P='com.zikrtime.app'
A=P+'/.MainActivity'
PROBE='com.zikrtime.cityprobe'
OUT=Path('evidence')
CITIES=list(csv.DictReader((D/'catalog.csv').open(encoding='utf-8-sig')))
assert len(CITIES)==len(set(c['id'] for c in CITIES))==len(set(c['ru'] for c in CITIES))==146
part=int(sys.argv[1])
# Include one initially bundled city and one fallback case early in each shard.
order=['grozny','moscow','abakan','anadyr']
CITIES.sort(key=lambda c:(order.index(c['id']) if c['id'] in order else 1000,c['id']))
allCities=CITIES.copy()
CITIES=CITIES[part::int(os.getenv('SHARDS','4'))]
if os.getenv('SAMPLE')=='yes':
    allcities={c['id']:c for c in csv.DictReader((D/'catalog.csv').open(encoding='utf-8-sig'))}
    CITIES=[allcities[key] for key in ['grozny','moscow','abakan']]
labels=['Фаджр','Восход','Зухр','Аср','Магриб','Иша']
keys=['fajr','sunrise','dhuhr','asr','maghrib','isha']
hh=re.compile(r'(?<![\d:])([0-2]?\d:[0-5]\d)(?![\d:])')
def adb(*args, binary=False):
    data=sp.check_output(['adb',*map(str,args)],timeout=15,stderr=sp.STDOUT)
    return data if binary else data.decode('utf-8','replace').strip()
def sh(*args):return adb('shell',*args)
def visible_id():
    seen=set(strings(dump()))
    names=[r["id"]for r in allCities if r["ru"] in seen]
    return names[0] if len(names)==1 else ""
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
def setdate(city,day):
    epoch=int(dt.datetime(2026,12,day,9,0,tzinfo=ZoneInfo(city['zone'])).timestamp())
    if abs(call('time')['epoch']//1000-epoch)>120:
        rc=sh('cmd','alarm','set-time',epoch*1000)
        if abs(call('time')['epoch']//1000-epoch)>5:
            sh('date','@'+str(epoch))
        if abs(call('time')['epoch']//1000-epoch)>5:raise ValueError('date not changed '+rc)
def dump():
    global latest
    latest=call('dump')
    r=latest['rows']
    # Preserve OS failure evidence, then dismiss only Pixel Launcher's own dialog.
    if "Pixel Launcher isn't responding" in strings(r):
        q=next((v for v in r if v[2]=='Close app'),None)
        if q:
            stamp='launcher-anr-'+str(time.monotonic_ns())
            save(stamp);shot(stamp)
            print('DISMISS_LAUNCHER_ANR',stamp,flush=True)
            tap(q)
            time.sleep(.8)
            latest=call('dump')
    return latest['rows']
def wait(f,limit=10):
    end=time.monotonic()+limit
    while True:
        rows=dump()
        result=f(rows)
        if result:return result
        if time.monotonic()>end:
            raise TimeoutError('UI timeout '+str([n[2] or n[1] for n in rows if n[2] or n[1]])[:600])
        time.sleep(.13)
def find(rows,tag):return next((r for r in rows if r[1]==tag or r[1].endswith('/'+tag)),None)
def editable(rows):return next((r for r in rows if r[11] or r[3]=='android.widget.EditText'),None)
def tag(name,limit=10):return wait(lambda rows:find(rows,name),limit)
def strings(rows):return [r[2] for r in rows if r[2]]
def tap(node):
    if not node[5] or not call('click',n=node[0])['ok']:
        sh('input','tap',(node[7]+node[9])//2,(node[8]+node[10])//2)
def shot(name):
    if call('shot').get('saved'):
        (OUT/'screens'/(name+'.jpg')).write_bytes(adb('exec-out','run-as',PROBE,'cat','files/current.jpg',binary=True))
def save(name):
    (OUT/'dumps'/(name+'.json')).write_text(json.dumps(latest,ensure_ascii=False))
def home(cold=False,seed=False):
    args=['am','start']
    if cold:sh('am','force-stop',P)
    args+=['-n',A,'-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER']
    sh(*args)
    if seed:
        tag("onboarding_next",45)
        tap(tag("onboarding_next"))
        tag("onboarding_step_1")
        time.sleep(.45)
        tap(tag("onboarding_next"))
        tag("onboarding_step_2")
        field=wait(editable)
        assert call("text",n=field[0],v="Грозный")["ok"]
        tag("choose_city_grozny",12)
        time.sleep(.65)
        for attempt in range(3):
            rs=dump()
            if find(rs,'onboarding_step_3'):break
            item=find(rs,'choose_city_grozny')
            if item and find(rs,"onboarding_step_2"):
                print("FIRST CITY TAP",attempt,item)
                tap(item)
            time.sleep(1.35)
        for page in [3,4]:
            tag("onboarding_step_"+str(page))
            time.sleep(.6)
            tap(tag("onboarding_next"))
        tap(tag('guide_skip',16))
    tag('home_change_city',20 if seed else 10)
def select(row):
    city=row['ru']
    tap(tag('home_change_city'))
    field=wait(editable)
    if not call('text',n=field[0],v=city)['ok']: raise ValueError('search rejected')
    def target(rows):
        if not editable(rows) or city not in editable(rows)[2]:return
        return next((r for r in rows if r[2]==city and not r[11] and r[3]!='android.widget.EditText'),None)
    which=wait(target)
    time.sleep(.28)
    which=wait(target)
    row['query']=editable(latest['rows'])[2]
    row['hit']=which[2]
    save(row['id']+'-search')
    tap(which)
    arrived=wait(lambda rows:find(rows,'city_schedule_done') or (find(rows,'home_change_city') and city in strings(rows)))
    if isinstance(arrived,list):
        save(row['id']+'-summary')
        row['city_preview']='|'.join(strings(latest['rows']))
        shot(row['id']+'-summary')
        tap(arrived)
        wait(lambda rows:find(rows,'home_change_city') and city in strings(rows))
    row['selected']=visible_id()
def schedule(rows):
    # Read each time in the same row as its prayer title, not a random countdown.
    result=[]
    for label in labels:
        candidates=[]
        for n in rows:
            if n[2]!=label:continue
            for r in rows:
                m=hh.search(r[2])
                if m and r[7]>n[7] and abs((r[8]+r[10])-(n[8]+n[10]))<65:
                    candidates.append((r[8],m.group(1).zfill(5)))
        if not candidates:return []
        result.append(max(candidates)[1])
    return result
def observe(row,name):
    tag('home_change_city')
    alltexts=strings(latest['rows'])
    current=next((x for x in alltexts if '·' in x and re.search(r'\d',x)), '')
    nexttime=next((x.zfill(5) for x in alltexts if hh.fullmatch(x)), '')
    nextname=next((x for x in alltexts if x in labels),'')
    save(row['id']+'-'+name+'-top')
    if not schedule(latest['rows']) or not find(latest['rows'],'prayer_schedule_source'):
        sh('input','swipe','265','1850','265','1330','260')
        time.sleep(.25)
    times=wait(schedule,4)
    texts=strings(latest['rows'])
    source=find(latest['rows'],'prayer_schedule_source')
    if not source:
        time.sleep(.2)
        source=find(dump(),'prayer_schedule_source')
    row[name+'_date']=current
    row[name+'_times']='|'.join(times)
    row[name+'_next']=nextname+' '+nexttime
    row[name+'_source']=source[2] if source else ''
    row[name+'_epoch']=latest['epoch']
    row[name+'_city']=row['ru'] if row['ru'] in alltexts else ''
    save(row['id']+'-'+name)
    shot(row['id']+'-'+name)
    return times
def evidence(row,name):
    alarms=sh('dumpsys','alarm')
    lines=alarms.splitlines()
    chunks=['\n'.join(lines[max(0,i-1):i+8]) for i,l in enumerate(lines) if P in l and 'PrayerAlarmReceiver' in l]
    (OUT/'dumps'/(row['id']+'-'+name+'-alarm.txt')).write_text('\n--\n'.join(chunks))
    alarm=next((m[1] for chunk in chunks if (m:=re.search(r'\borigWhen[= ]+(\d{13})',chunk))),None)
    if not alarm:alarm=next((m[1] for chunk in chunks if (m:=re.search(r'\bwhen=(\d{13})',chunk))),None)
    row[name+'_alarm']=alarm or ''
    row[name+'_alarm_proof']=next((chunk[:700] for chunk in chunks if 'origWhen' in chunk),'')
    widget=call('widget')
    (OUT/'dumps'/(row['id']+'-'+name+'-widget.json')).write_text(json.dumps(widget,ensure_ascii=False))
    row[name+'_widget']='|'.join(widget['values']) or widget['provider']
def method_text(rows,method):
    return next((r for r in rows if r[2]==method or r[2].startswith(method+'\n')),None)
def alternate_method(row,expanded):
    # With no local table, change a real calculation method, then restore it in the same city.
    methods=['Духовное управление мусульман России','Всемирная исламская лига','Диянет, Турция',
             'Умм аль-Кура, Мекка','Египетское управление геодезии','Университет исламских наук, Карачи',
             'Исламское общество Северной Америки']
    original=next((m for m in methods if m in row['day_source']),None)
    if not original or not method_text(expanded,original):return False
    alternate=next((m for m in methods if m!=original and method_text(expanded,m)),None)
    if not alternate:return False
    row['action']='change_method'
    row['initial_method']=original
    row['alternate_method']=alternate
    tap(method_text(expanded,alternate))
    time.sleep(.28)
    switched=dump()
    row['alternate']='|'.join(strings(switched)[:18])
    save(row['id']+'-alternate')
    shot(row['id']+'-alternate')
    header=lambda rows,method:any(method in text and '·' in text for text in strings(rows))
    row['alternate_seen']='yes' if header(switched,alternate) else 'not verified'
    tap(wait(lambda rs:method_text(rs,original),2))
    time.sleep(.24)
    row['restored']='yes' if header(dump(),original) else 'not verified'
    return True
def source(row):
    tap(tag('prayer_notification_settings'))
    node=wait(lambda rs:find(rs,'prayer_change_source') or find(rs,'prayer_regional_mode'))
    save(row['id']+'-settings')
    shot(row['id']+'-settings')
    row['settings']='|'.join(strings(latest['rows'])[:10])
    if node[1].endswith('prayer_change_source'):
        tap(node)
        time.sleep(.48)
        expanded=dump()
        save(row['id']+'-choices')
        shot(row['id']+'-choices')
        row['choices']='|'.join(strings(expanded)[:16])
        if find(expanded,'prayer_regional_mode') and find(expanded,'prayer_calculation_mode'):
            row['action']='prefer_calculation'
            tap(find(expanded,'prayer_calculation_mode'))
            time.sleep(.6)
            choices=dump()
            row['alternate']='|'.join(strings(choices)[:14])
            row['alternate_seen']='yes' if any(('Расчёт ·' in t or 'Полярная оценка' in t or 'Расчётное время' in t) for t in strings(choices)) else 'not verified'
            save(row['id']+'-alternate')
            shot(row['id']+'-alternate')
            if not find(choices,'prayer_regional_mode'):
                tap(tag('prayer_change_source',2))
            tap(tag('prayer_regional_mode'))
            time.sleep(.6)
            after=dump()
            row['restored']='yes' if row['day_source'] in strings(after) else 'not verified'
        elif not alternate_method(row,expanded):
            row['alternate']='no-local-option'
            row['restored']='not-applicable'
        for _ in range(3):
            sh('input','keyevent','4')
            time.sleep(.25)
            if find(dump(),'horizon_scroll'):return
        tag('horizon_scroll')
        return
    def state(rows):
        element=find(rows,'prayer_regional_mode')
        if not element:return
        return next((r for r in rows if r[5] and r[8]>=element[8]-5 and r[10]<=element[10]+5),element)
    switch=state(latest['rows'])
    old=switch[12]
    tap(switch)
    wait(lambda rs:(s:=state(rs)) and s[12]!=old)
    time.sleep(.3)
    dump()
    row['alternate']='|'.join(strings(latest['rows'])[:10])
    save(row['id']+'-alternate')
    shot(row['id']+'-alternate')
    tap(state(latest['rows']))
    wait(lambda rs:(s:=state(rs)) and s[12]==old)
    row['restored']='yes'
    sh('input','keyevent','4')
    tag('horizon_scroll')
def execute(row):
    setdate(row,19)
    select(row)
    times=observe(row,'day')
    row.update(dict(zip(keys,times)))
    evidence(row,'day')
    try:
        source(row)
    except Exception as e:
        row['source_error']=str(e)[:800]
        save(row['id']+'-source-error')
        shot(row['id']+'-source-error')
        print('source error',row['id'],str(e)[:500])
    row['pid']=sh('pidof',P)
    home(cold=True)
    row['newpid']=sh('pidof',P)
    observe(row,'reopen')
    row['restarted_id']=visible_id()
    if not find(latest['rows'],'home_change_city'):
        sh('input','swipe','260','420','260','2100','240')
        tag('home_change_city')
    sh('input','keyevent','3')
    setdate(row,20)
    home()
    time.sleep(.28)
    observe(row,'tomorrow')
    evidence(row,'tomorrow')
    if not find(latest['rows'],'home_change_city'):
        sh('input','swipe','260','420','260','2100','240')
        tag('home_change_city')
    row['status']='observed'
def preview():
    # Additional screenshots in a conventional portrait viewport.
    sh('wm','size','864x1920')
    sh('wm','density','360')
    time.sleep(1.3)
    home(cold=True)
    for c in CITIES:
        setdate(c,19)
        tap(tag('home_change_city'))
        field=wait(editable)
        call('text',n=field[0],v=c['ru'])
        hit=wait(lambda rs:next((r for r in rs if r[2]==c['ru'] and not r[11] and r[3]!='android.widget.EditText'),None))
        tap(hit)
        tag('prayer_change_source')
        time.sleep(.65)
        shot(c['id']+'-phone-card')
        tap(tag('prayer_change_source'))
        time.sleep(.85)
        shot(c['id']+'-phone-source')
        sh('input','keyevent','4')
        time.sleep(.65)
        if not find(dump(),'city_schedule_done'):
            sh('input','swipe','400','1500','400','450','300')
        tap(tag('city_schedule_done'))
        tag('home_change_city')
        time.sleep(.5)
        shot(c['id']+'-phone-home')
        sh('input','swipe','450','1630','450','390','300')
        time.sleep(.8)
        shot(c['id']+'-phone-today')
        home(cold=True)
def publish():
    fields=list(dict.fromkeys(k for row in records for k in row))
    with (OUT/'observations.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fields)
        writer.writeheader()
        writer.writerows(records)
    (OUT/'summary.json').write_text(json.dumps(dict(part=part,sha=os.getenv('REF_TEST'),planned=len(CITIES),attempted=len(records),
        observed=sum(row['status']=='observed' for row in records),selected=sum(row['id']==row.get('selected') for row in records),
        restored=sum(row['id']==row.get('restarted_id') for row in records),airplane=offline),indent=2))
records=[]
latest={}
offline=sh('settings','get','global','airplane_mode_on')
assert offline=='1'
start()
setdate(CITIES[0],19)
try:home(seed=True)
except Exception:
    dump()
    save("onboarding-failed")
    shot("onboarding-failed")
    raise
print('fixture',call('widget'),sh('date'),flush=True)
broken=0
for city in CITIES:
    started=time.monotonic()
    row=dict(city,status='incomplete')
    records.append(row)
    try:
        execute(row)
        broken=0
    except Exception as e:
        broken+=1
        traceback.print_exc()
        row['error']=str(e)[:800]
        try:
            dump();save(row['id']+'-error');shot(row['id']+'-error')
        except Exception: traceback.print_exc()
        try:home(cold=True)
        except Exception:traceback.print_exc()
    row['seconds']=round(time.monotonic()-started,2)
    print(len(records),row['id'],row['status'],row.get('day_times'),row['seconds'])
    publish()
    if broken>=3:break
if os.getenv('PHONE')=='yes':
    try:preview()
    except Exception: traceback.print_exc()
(OUT/'logcat.txt').write_text(sh('logcat','-d','-t','1500'))
stream.write(b'end\n');stream.flush()
if not all(r['status']=='observed' for r in records) or len(records)!=len(CITIES):sys.exit(1)
