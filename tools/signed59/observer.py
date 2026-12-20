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

