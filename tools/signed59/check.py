from pathlib import Path
import json,re,time,os
from observer import P,D,sh,prepare,observe
version=os.environ['VERSION']
profile=os.environ['PROFILE']
def now():return int(sh('date','+%s'))*1000
def guard():
    for tool in ['iptables','ip6tables']:
        rules=sh(tool,'-S','OUTPUT').splitlines()
        assert rules[:3]==['-P OUTPUT DROP','-A OUTPUT -o lo -j ACCEPT','-A OUTPUT -j DROP'],rules[:3]
    assert sh('settings','get','global','airplane_mode_on')=='1'
    assert re.search(r'Active default network: (none|null)',sh('dumpsys','connectivity'),re.I)
    routes=(sh('ip','route','show','table','all')+'\n'+sh('ip','-6','route','show','table','all')).splitlines()
    assert not [s for s in routes if s.startswith('default') and not re.search(r'dev (lo|dummy0) ',s)]

def snap(name):
    guard()
    alarms=sh('dumpsys','alarm').splitlines()
    fires={}
    for i,line in enumerate(alarms):
        if P not in line or 'Alarm{' not in line:continue
        chunk=[line]
        for x in alarms[i+1:i+16]:
            if 'Alarm{' in x or not x.strip():break
            chunk.append(x)
            if 'operation=PendingIntent' in x:break
        block='\n'.join(chunk)
        epoch=re.search(r'(?:origWhen[ =]+|when=)(\d{13})',block)
        if '.FAJR_ALARM' not in block or 'tag=' not in block or not epoch:continue
        fires[int(epoch[1])]=block
    (D/(name+'-alarms.txt')).write_text('\n'.join(fires.values()))
    service=sh('dumpsys','activity','services',P)
    (D/(name+'-service.txt')).write_text(service)
    top=[x.strip()for x in sh('dumpsys','activity','activities').splitlines()if 'topResumedActivity' in x or 'mResumedActivity' in x]
    entry=dict(at=now(),kernel=sh('cat','/proc/sys/kernel/random/boot_id'),exact=sh('cmd','appops','get',P,'SCHEDULE_EXACT_ALARM'),bucket=sh('am','get-standby-bucket',P),due=list(fires),fg=bool(re.search(r'isForeground=true\s+foregroundId=42\b',service)),foreground=top)
    (D/(name+'.json')).write_text(json.dumps(entry,indent=2))
    print('ZT_SNAP',name,entry)
    return entry

assert sh('getprop','ro.kernel.qemu')=='1'or sh('getprop','ro.boot.qemu')=='1'
assert sh('settings','get','global','auto_time')=='0'
guard()
start=snap('01-home')
assert len(start['due'])==1 and ('deny' if profile=='reopen' else 'allow')in start['exact'].lower()
due=start['due'][0]
prepare()
if profile=='reopen':
    sh('am','start','-n',P+'/.MainActivity','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER')
    time.sleep(3)
    opened=snap('02-visible')
    assert any(P in x for x in opened['foreground'])
    sh('input','keyevent',3)
    time.sleep(2)
    closed=snap('03-home')
    assert closed['due']==[due] and not any(P in x for x in closed['foreground'])
target=due-43000
assert 1200000<target-now()<72*3600000
print('ZT_DUE',due,now(),target)
answer=sh('cmd','alarm','set-time',target)
time.sleep(3.2)
adjust=snap('04-adjusted')
assert abs(adjust['at']-target)<14000 and adjust['due']==[due]
assert not any(P in x for x in adjust['foreground'])
assert start['kernel']==adjust['kernel']
limit=time.monotonic()+120
late=None
until=due+(61000 if profile=='reopen' else 13000)
while now()<until and time.monotonic()<limit:
    if now()>=due+43000 and late is None:
        guard()
        late=observe('late')
    time.sleep(.8)
final=snap('05-result')
own,keys,items=observe('final')
assert final['kernel']==start['kernel'] and final['at']>=until
events=sh('logcat','-d','-b','events')+'\n'+sh('logcat','-d','-s','ActivityManager:I','FajrAlarm:I','*:S')
records=[x for x in events.splitlines() if P in x and any(w in x for w in ['AlarmService','AlarmActivity','AlarmReceiver','MainActivity','Exception','notification_'])or 'FajrAlarm' in x]
(D/'events.txt').write_text('\n'.join(records))
for line in records:
    if any(w in line for w in ['Alarm service start was restricted','ForegroundServiceStartNotAllowedException:', 'Restricted alarm notice','Background started FGS:']):print('ZT_EVENT',line[:345])
def active(ident):return len({k for k in keys if '|'+str(ident)+'|' in k})
def posted(ident):return [x for x in items if x['event']=='posted' and x.get('id')==ident]
def mentions(ident):return [s for s in own if 'NotificationRecord(' in s and re.search(r'\bid='+str(ident)+r'\b|\|'+str(ident)+r'\|',s)]
fallback=posted(4281)
normal=posted(42)
enqueues=[s for s in records if 'notification_enqueue' in s and ',4281,' in s]
blocked=any('ForegroundServiceStartNotAllowedException' in s or 'mAllowStartForeground false' in s or 'Background started FGS: Disallowed' in s for s in records)
submitted=sum('Restricted alarm notice submitted' in s for s in records)
next_day=len(final['due'])==1 and final['due'][0]>due
verdict=dict(version=version,profile=profile,planned=due,after_due_ms=final['at']-due,service_restricted=blocked,service_foreground=final['fg'],next_day=next_day,posts_4281=len(fallback),submitted=submitted,active_4281=active(4281),enqueue_4281=len(enqueues),dump_4281=len(mentions(4281)),posts_42=len(normal),active_42=active(42),dump_42=len(mentions(42)))
(D/'notice-verdict.json').write_text(json.dumps(verdict,indent=2))
print('ZT_VERDICT',json.dumps(verdict))
assert next_day and any(x['event']=='ready' for x in items) and not any(x['event']=='disconnected' for x in items)
if profile=='allow':
    assert final['fg'] and not blocked and active(42)==1 and mentions(42) and normal
    assert len({x['key'] for x in normal})==1 and not fallback and not active(4281) and not mentions(4281)
else:
    assert blocked and not final['fg'] and not normal and not active(42) and not mentions(42)
    if version=='59':
        assert len(fallback)==1 and len(enqueues)==1 and active(4281)==1 and mentions(4281)
        notice=fallback[0]
        assert notice['channel']=='fajr_alarm' and not notice['fgs'] and notice['canOpen']
        assert notice['title']=='Fajr alarm' and notice['text']==notice['bigText']=='Android could not start the audible alarm. Check alarm permissions.'
        assert all(x['event']!='removed' for x in items if x.get('id')==4281)
        assert [x for x in late[2] if x.get('id')==4281 and x['event']=='posted']==fallback
    else:
        assert not fallback and not active(4281) and not mentions(4281)
print('ZT_CHECKED',version,profile)
