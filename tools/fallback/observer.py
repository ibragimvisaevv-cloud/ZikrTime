from pathlib import Path
import re, json, time, subprocess as sp
P='com.zikrtime.app'
H='com.zikrtime.cityprobe'
D=Path('evidence')
def sh(*args):
    z=sp.run(['adb','shell',*map(str,args)],capture_output=True,timeout=22)
    return z.stdout.decode(errors='replace').replace('\r','').strip()

def notices():
    lines=sh('run-as',H,'cat','files/fajr.jsonl')
    return [json.loads(v) for v in lines.splitlines() if v.startswith('{') and v.endswith('}')]

def prepare():
    assert sh('getprop','ro.kernel.qemu')=='1'or sh('getprop','ro.boot.qemu')=='1'
    assert sh('settings','get','global','airplane_mode_on')=='1'
    component=H+'/.FajrNotice'
    print('ZT_LISTENER_ENABLE',sh('cmd','notification','allow_listener',component)[:200])
    for n in range(14):
        items=notices()
        if items and items[-1]['event']=='ready':break
        if n==6:
            # Fallback only on the fresh isolated emulator. Preserve all existing listeners.
            last=sh('settings','get','secure','enabled_notification_listeners')
            if not last or last=='null':last=''
            if component not in last.split(':'):
                sh('settings','put','secure','enabled_notification_listeners',(last+':' if last else '')+component)
        time.sleep(.45)
    print('ZT_LISTENER_READY',items)
    observe('before')

def observe(stage):
    raw=sh('dumpsys','notification','--noredact')
    if 'NotificationRecord(' not in raw:
        raw=sh('dumpsys','notification')
    own=[]
    inside=False
    for line in raw.splitlines():
        if 'NotificationRecord(' in line:
            inside=P in line
            if inside:own.append(line)
            continue
        if not inside:continue
        if not line.startswith(' ') or 'pkg=' in line and P not in line:
            inside=False
            continue
        if any(s in line for s in ('android.title=', 'android.text=', 'android.bigText=', 'mChannel=NotificationChannel{mId=\'fajr_alarm\'','foregroundId=', 'mCreationTimeMs=', 'mUpdateTimeMs=','mPostTime=')):
            own.append(line)
    (D/('notices-'+stage+'-system.txt')).write_text('\n'.join(own))
    cmd=[l.strip() for l in sh('cmd','notification','list').splitlines() if '|'+P+'|' in l]
    (D/('notices-'+stage+'-keys.txt')).write_text('\n'.join(cmd))
    found=notices()
    (D/('notices-'+stage+'.json')).write_text(json.dumps(found,indent=2,ensure_ascii=False))
    print('ZT_NOTICE',stage,found[-5:])
    print('ZT_KEYS',stage,cmd)
    for line in own[:16]:
        if any(x in line for x in ('NotificationRecord(', 'android.title=', 'android.text=', 'android.bigText=')):print('ZT_DUMP',stage,line.strip()[:260])
    return own,cmd,found

def verify(profile,report,events):
    own,keys,items=observe('final')
    source=(D/'source.txt').read_text().strip()
    fixed=source=='f4b5e2951bea40735b1c9e8f7e849f1580634ae0'
    assert source in ['f4b5e2951bea40735b1c9e8f7e849f1580634ae0','6017ba2b3522dec588c5fa95df0f91fbbbc47d7a']
    expected='Android could not start the audible alarm. Check alarm permissions.'
    records=[x for x in events.splitlines() if P in x and 'notification_' in x]
    (D/'notification-events.txt').write_text('\n'.join(records))
    target=[s for s in records if 'notification_enqueue' in s and ',4281,' in s]
    print('ZT_ENQUEUED',len(target),[x[:210]for x in target[:3]])
    restricted='ForegroundServiceStartNotAllowedException' in events or 'Alarm service start was restricted' in events or any('mAllowStartForeground false' in l and P in l for l in events.splitlines())
    submitted=events.count('Restricted alarm notice submitted')
    activekeys=lambda n:set(k for k in keys if '|'+str(n)+'|' in k)
    nls=[x for x in items if x['event']=='posted' and x['id']==4281]
    normal=[x for x in items if x['event']=='posted' and x['id']==42]
    dump=[x for x in own if 'NotificationRecord(' in x and re.search(r'\bid=4281\b|\|4281\|',x)]
    ready=any(x['event']=='ready' for x in items)
    confirmed=bool(dump and (activekeys(4281) or nls))
    detail=any(x.get('text')==expected and x.get('bigText')==expected and x.get('channel')=='fajr_alarm' and x.get('title')=='Fajr alarm' and x.get('canOpen') and not x.get('fgs')for x in nls)
    allouts=dict(source=source,profile=profile,denied_service_start=restricted,submitted=submitted,listener_ready=ready,posts_4281=len(nls),posts_42=len(normal),active_4281=len(activekeys(4281)),active_42=len(activekeys(42)),enqueue_4281=len(target),records_4281=len(dump),confirmed_4281=confirmed,correct_4281_content=detail,foreground=report['alarm_service'],signal=report['real_signal'],next_day=report['next_day'],observed_ms=report['after_due_ms'])
    print('ZT_VERDICT',json.dumps(allouts))
    (D/'notice-verdict.json').write_text(json.dumps(allouts,indent=2))
    assert ready,'listener unavailable, inspect system dump independently'
    if profile=='allow':
        assert report['real_signal'] and report['alarm_service'] and normal and report['next_day']
        assert not restricted and not submitted and not nls and not dump
    elif profile=='reopen':
        assert restricted,'Android did not reproduce foreground service denial'
        assert not report['real_signal'] and not report['alarm_service'] and not normal and report['next_day']
        assert not json.loads((D/'04-result.json').read_text())['last_signal'], 'false delivery was recorded'
        if fixed:
            assert submitted==1 and confirmed and detail and len(nls)==1 and len(activekeys(4281))<=1
            assert not any(x['event']=='removed' and x['id']==4281 for x in items)
            assert len(target)<=1, 'repeated fallback notification enqueue'
            assert len([x for x in json.loads((D/'notices-late.json').read_text()) if x['event']=='posted' and x['id']==4281])==1
            assert not any(x['event']=='disconnected' for x in items)
        else:
            assert not submitted and not nls and not dump
    elif profile=='deny':
        if not restricted:
            assert not submitted and not nls and not dump
    print('ZT_CHECKED',source[:8],profile)
