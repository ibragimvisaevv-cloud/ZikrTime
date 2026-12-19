"""Read the actual Android state. No app intents are sent here."""
from pathlib import Path
import subprocess as sp,re,sys,json,time,xml.etree.ElementTree as ET
P='com.zikrtime.app'
phase,step=sys.argv[1:]
out=Path('evidence')/phase/step
out.mkdir(parents=True,exist_ok=True)
def adb(*args,optional=False):
    p=sp.run(['adb',*map(str,args)],capture_output=True,timeout=30)
    if p.returncode and not optional:raise RuntimeError('adb failure '+str(args[:3])+': '+p.stderr.decode()[:150])
    return p.stdout.decode('utf8','replace').replace('\r','').strip()
def sh(*args,**kwargs):return adb('shell',*args,**kwargs)
def write(name,data):
    if not isinstance(data,str):data='\n'.join(data)
    (out/name).write_text(data+'\n')
def around(raw,pattern,before,after):
    a=raw.splitlines()
    keep=set()
    for i,line in enumerate(a):
        if re.search(pattern,line):keep.update(range(max(i-before,0),min(i+after+1,len(a))))
    return [a[i]for i in sorted(keep)]
def prefs(name):
    x=sh('run-as',P,'cat','shared_prefs/'+name+'.xml',optional=True)
    if not x.startswith('<?xml'):return {}
    keep={'city_id','onboarded','notify','alarm_on','alarm_offset','alarm_days','reading_enabled_FRIDAY','reading_enabled_BEDTIME','reading_due_BEDTIME','reading_due_FRIDAY','prayer_check_enabled','prayer_check_delay','prayer_check_due','next_alarm'}
    return {n.get('name'):n.get('value',n.text or '') for n in ET.fromstring(x) if n.get('name')in keep}
if step=='after':
    # Wait for the boot broadcasts. Keep waiting if only the prayer-check listener ran.
    for i in range(40):
        text=sh('dumpsys','alarm')
        if 'READING_REMINDER' in text and (phase=='friday'or 'FAJR_ALARM' in text) :break
        time.sleep(1)
    time.sleep(5)
else:time.sleep(2)
boot=sh('cat','/proc/sys/kernel/random/boot_id')
number=sh('settings','get','global','boot_count')
stamp=int(sh('date','+%s'))*1000
uptime=sh('cat','/proc/uptime')
raw=sh('dumpsys','alarm')
lines=raw.splitlines()
active=[]
kindreg=r'FAJR_ALARM|PRAYER_CHECK_REMINDER|READING_REMINDER|PrayerAlarmReceiver|FridayReceiver'
for i,line in enumerate(lines):
    if P not in line or 'Alarm{' not in line:continue
    chunk=[line]
    for v in lines[i+1:i+16]:
        if 'Alarm{' in v or not v.strip():break
        chunk.append(v)
        if 'operation=PendingIntent' in v:break
    block='\n'.join(chunk)
    kind=re.search(kindreg,block)
    epoch=re.search(r'(?:origWhen[ =]+|when=)(\d{13})',block)
    if not kind or 'tag=' not in block:continue
    operation=re.search('PendingIntentRecord\\{(\\w+)',block)
    ref=re.search(r'Alarm\{([a-f0-9]+)',line)
    active.append(dict(kind=kind[0],epoch=int(epoch[1])if epoch else None,record=ref[1]if ref else '',operation=operation[1]if operation else '',block=block))
uniq={a['record'] or a['block']:a for a in active}
active=list(uniq.values())
write('alarm.txt',around(raw,r'com\.zikrtime\.app|Pending alarm|nowRTC=|Upcoming alarm clocks',1,8))
pending=sh('dumpsys','activity','-a','intents',P,optional=True)
write('intents.txt',around(pending,r'com\.zikrtime\.app',1,4))
foreground=sh('dumpsys','activity','activities',optional=True)
top=[x.strip()for x in foreground.splitlines()if 'topResumedActivity' in x or 'mResumedActivity' in x]
write('foreground.txt',top)
if step=='after':
    broadcasts=sh('dumpsys','activity','-a','broadcasts',optional=True)
    write('broadcasts.txt',around(broadcasts,r'com\.zikrtime\.app|android\.intent\.action\.BOOT_COMPLETED',6,6))
    events=adb('logcat','-d','-b','events',optional=True)
    pkglog=adb('logcat','-d','-s','ActivityManager:I','BroadcastQueue:I','BroadcastQueueModernImpl:I','*:S',optional=True)
    service=[s for s in (events+'\n'+pkglog).splitlines()if P in s or 'BOOT_COMPLETED' in s]
    write('startup.txt',service)
    for line in service:
        if P in line and any(s in line for s in ['am_proc_start','Start proc','RECEIVER','BOOT_COMPLETED','MainActivity']):print('ZT_DISPATCH',line[:250])
    print('ZT_BROADCAST',[(l.strip()[:195])for l in broadcasts.splitlines() if P in l and 'Receiver' in l][:12])
# The first read as the application's UID happens only after collecting the system records.
state={**prefs('zikrtime'),**prefs('fajr_delivery')}
summary=dict(phase=phase,step=step,boot=boot,number=number,date=stamp,uptime=uptime,top=top,prefs=state,active=active)
write('snapshot.json',json.dumps(summary,ensure_ascii=False,indent=2))
print('ZT_STATE',step,json.dumps(state,ensure_ascii=False))
print('ZT_ALARMS',step,[(a['kind'],a['epoch'],a['record'],a['operation'])for a in active])
print('ZT_EXCERPTS',step,[l.strip()[:166]for l in lines if P in l][:17])
print('ZT_FOREGROUND',step,top[:2])
if state.get('next_alarm')and int(state['next_alarm'])-stamp<1200000:
    raise RuntimeError('Do not test when an audible alarm is near')
if any(P in t for t in top):raise RuntimeError('Target UI unexpectedly in foreground')
