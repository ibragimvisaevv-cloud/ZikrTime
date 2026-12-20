from pathlib import Path
import os,json,re,time,datetime as dt,subprocess as sp,xml.etree.ElementTree as ET
P='com.zikrtime.app'
D=Path('evidence')
profile=os.environ['PROFILE']
import observer
def sh(*args):
    z=sp.run(['adb','shell',*map(str,args)],capture_output=True,timeout=18)
    return z.stdout.decode(errors='replace').replace('\r','').strip()
def pref(file):
    v=sh('run-as',P,'cat','shared_prefs/'+file+'.xml')
    if not v.startswith('<?xml'):return {}
    return {x.get('name'):x.get('value',x.text or '')for x in ET.fromstring(v)if x.get('name')in ('next_alarm','planned_at','fired_at','kind','alarm_on')}
def current():return int(sh('date','+%s'))*1000
def read(n):return json.loads((D/'enabled'/n/'snapshot.json').read_text())
pre=read('before')
boot=read('after')
assert pre['boot']!=boot['boot'] and pre['prefs']['alarm_on']==boot['prefs']['alarm_on']=='true'
due=int(boot['prefs']['next_alarm'])
assert due==int(pre['prefs']['next_alarm'])
assert all(any(v['kind']=='FAJR_ALARM' and v['epoch']==due for v in state['active'])for state in (pre,boot))
def snapshot(name):
    lines=sh('dumpsys','alarm').splitlines()
    chunks=[]
    for i,line in enumerate(lines):
        if '.FAJR_ALARM' in line and 'tag=' in line:
            chunk=[lines[i-1]]
            for x in lines[i:i+15]:
                if not x.strip()or 'Alarm{' in x:break
                chunk.append(x)
                if 'operation=PendingIntent' in x:break
            chunks.append('\n'.join(chunk))
    alarms='\n'.join(chunks)
    service=sh('dumpsys','activity','services',P)
    top=sh('dumpsys','activity','activities')
    foreground=[x.strip()for x in top.splitlines()if 'topResumedActivity' in x or 'mResumedActivity' in x]
    entry=dict(at=current(),uptime=sh('cat','/proc/uptime'),mode=sh('cmd','appops','get',P,'SCHEDULE_EXACT_ALARM'),bucket=sh('am','get-standby-bucket',P),last_signal=pref('fajr_last_signal'),schedule=pref('fajr_delivery'),service_active='AlarmService' in service and ('isForeground=true' in service or 'foregroundId=42' in service),top=foreground,policies=[x.strip()for x in alarms.splitlines()if 'policyWhenElapsed' in x or 'type=RTC_WAKEUP' in x])
    (D/(name+'-alarms.txt')).write_text(alarms)
    (D/(name+'-service.txt')).write_text(service)
    (D/(name+'.json')).write_text(json.dumps(entry,indent=2))
    print('ZT_CLOCK',name,json.dumps(entry))
    return entry
assert sh('getprop','ro.kernel.qemu')=='1'or sh('getprop','ro.boot.qemu')=='1'
assert sh('settings','get','global','auto_time')=='0'
assert sh('settings','get','global','airplane_mode_on')=='1'
observer.prepare()
before=snapshot('01-boot')
if profile=='reopen':
    sh('am','start','-n',P+'/.MainActivity','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
    time.sleep(3)
    sh('input','keyevent',3)
    time.sleep(2)
    snapshot('02-reopened')
target=due-43000
print('ZT_DUE',due,'now',current(),'target clock',target)
assert 0<target-current()<72*3600000
t=dt.datetime.fromtimestamp(target/1000,dt.timezone.utc)
for cmd in [('cmd','alarm','set-time',target),('date','-u',t.strftime('%m%d%H%M%Y.%S')),('date','-u','@'+str(target//1000))]:
    answer=sh(*cmd)
    print('ZT_ADJUST',cmd,answer[:200])
    time.sleep(1.6)
    if abs(current()-target)<=7000:break
assert abs(current()-target)<=11000,'clock did not change'
time.sleep(2)
adjust=snapshot('03-after-time')
seen_late=False
limit=time.monotonic()+124
while current()<due+61000 and time.monotonic()<limit:
    if pref('fajr_last_signal').get('kind')=='fajr':
        time.sleep(11)
        break
    if not seen_late and current()>=due+43000:
        observer.observe('late')
        seen_late=True
    time.sleep(.8)
final=snapshot('04-result')
events=sh('logcat','-d','-b','events')+'\n'+sh('logcat','-d','-s','ActivityManager:I','FajrAlarm:I','*:S')
records=[x for x in events.splitlines() if P in x and any(w in x for w in ['AlarmService','AlarmActivity','BootReceiver','AlarmReceiver','MainActivity','Exception'])or 'FajrAlarm' in x]
(D/'events.txt').write_text('\n'.join(records))
for line in records:
    if any(w in line for w in ['Alarm service start was restricted','ForegroundServiceStartNotAllowedException:', 'Restricted alarm notice','Background started FGS:']):print('ZT_EVENT',line[:355])
history=final['last_signal']
broadcast=sh('dumpsys','activity','broadcasts')
time_events=[l.strip()for l in broadcast.splitlines()if 'android.intent.action.TIME_SET' in l]
(D/'time-events.txt').write_text('\n'.join(time_events))
fired=history.get('kind')=='fajr'and int(history.get('planned_at','-1'))==due and int(history.get('fired_at','0'))>=due
report=dict(profile=profile,due=due,clock_target=target,time_set=bool(time_events),real_signal=fired,delta_ms=int(history['fired_at'])-due if fired else None,alarm_service=final['service_active'],next_day=int(final['schedule'].get('next_alarm','0'))>due,after_due_ms=final['at']-due)
print('ZT_RESULT',json.dumps(report))
(D/'result.json').write_text(json.dumps(report,indent=2))
observer.verify(profile,report,events)
assert final['at']>=due
if profile=='allow':assert fired and report['alarm_service']and report['next_day']
