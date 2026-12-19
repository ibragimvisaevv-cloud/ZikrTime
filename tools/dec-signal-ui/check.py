"""Instrument real AlarmManager delivery. Disposable API 35 emulator only. No receiver injection."""
exec(compile(open("tools/ci/widgets_launcher.py").read().split("shell('pm','clear',PKG)")[0],'ui','exec'))
import datetime as dt, traceback
UTC3=dt.timezone(dt.timedelta(hours=3))
P='android.permission.POST_NOTIFICATIONS'
MAIN=PKG+'/.MainActivity'
def shell_try(*a):
    return subprocess.run(['adb','shell',*map(str,a)],text=True,capture_output=True,timeout=30).stdout
def read(name='zikrtime'):
    raw=adb('exec-out','run-as',PKG,'cat','shared_prefs/'+name+'.xml')
    return {n.get('name'):n.get('value',n.text or '') for n in ET.fromstring(raw)} if raw.startswith('<?') or raw.startswith('<map') else {}
def result(name,ok,**kw):
    d=dict(test=name,passed=bool(ok),**kw);checks.append(d);print(json.dumps(d,ensure_ascii=False),flush=True)
    (OUT/'alarm-checks.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False))
def step(name,fn,*args):
    print('STEP',name,flush=True)
    try:fn(*args)
    except Exception as e:
        traceback.print_exc()
        result(name,False,error=str(e))
        try:snap('failed-'+name)
        except Exception:pass
        try:awake()
        except Exception:pass
def save(name,raw):
    (OUT/(name+'.txt')).write_text(raw)
    return raw
def snap(name):
    with (OUT/'screens'/(name+'.png')).open('wb') as f:subprocess.run(['adb','exec-out','screencap','-p'],stdout=f,timeout=20,check=True)
    try:
        r=ui()
        (OUT/(name+'.xml')).write_bytes(ET.tostring(r))
        return [v for n in r.iter('node') for v in [n.get('text',''),n.get('content-desc','')] if v]
    except Exception:return []
def time_at(day,hh,mm):
    return int(dt.datetime(2026,12,day,hh,mm,tzinfo=UTC3).timestamp()*1000)
def now():return int(shell('date','+%s'))*1000
def clock(ms,delay=1):
    shell('settings','put','global','auto_time',0);shell('cmd','alarm','set-time',ms);time.sleep(delay)
    assert abs(now()-ms-delay*1000)<5000,'clock change not applied'
def waituntil(ms):
    diff=(ms-now())/1000
    if diff>90:raise ValueError('time drift '+str(diff))
    if diff>0:time.sleep(diff)
def awake():
    shell('input','keyevent','KEYCODE_WAKEUP');shell('wm','dismiss-keyguard');time.sleep(1)
def go(page='home'):
    shell('am','start','-W','-n',MAIN,'--es','qa_screen',page,'--es','qa_lang','en','--ez','qa_onboarded','true');time.sleep(2)
def config(page='home',**changes):
    root=prefs_tree()
    for key,value in changes.items():
        for n in list(root):
            if n.attrib['name']==key:root.remove(n)
        if value is None:continue
        if type(value)==str:ET.SubElement(root,'string',name=key).text=value
        else:ET.SubElement(root,'boolean' if type(value)==bool else 'int',name=key,value=str(value).lower())
    write_tree(root);go(page)
def alarm(name):
    txt=shell('dumpsys','alarm')
    save('alarm-'+name,txt)
    return '\n'.join(l for l in txt.splitlines() if PKG in l and ('RTC' in l or 'ELAPSED' in l or 'WAKEUP' in l))
def notif(name):
    txt=save('notification-'+name,shell('dumpsys','notification','--noredact'))
    return [l.strip() for l in txt.splitlines() if 'NotificationRecord(' in l and 'pkg='+PKG in l and 'Notification(channel=' in l and 'Archive' not in l][:12]
def sounds(name):
    raw=save('audio-'+name,shell('dumpsys','audio'))
    save('media-'+name,shell('dumpsys','media.player'))
    save('sessions-'+name,shell('dumpsys','media_session'))
    return [l.strip()[:330] for l in raw.splitlines() if 'state:started' in l or 'state:started' in l.lower() or 'event:start' in l or 'usage=USAGE_ALARM' in l][-6:]
def inspect():
    probe('inspect');return json.loads(adb('exec-out','run-as',PKG,'cat','files/widget-probe.json'))
def lock():
    shell('input','keyevent','KEYCODE_SLEEP');time.sleep(.6)
    return any(s in shell('dumpsys','power') for s in ['mWakefulness=Asleep','mWakefulness=Dozing'])
def permission(mode):
    shell('appops','set',PKG,'SCHEDULE_EXACT_ALARM',mode)
    time.sleep(1)
    return shell('appops','get',PKG,'SCHEDULE_EXACT_ALARM').strip()
def setup():
    shell('pm','clear',PKG);shell('settings','put','global','auto_time_zone',0);shell('cmd','alarm','set-timezone','Europe/Moscow')
    shell('svc','wifi','disable');shell('svc','data','disable');shell_try('cmd','connectivity','airplane-mode','enable')
    shell('pm','grant',PKG,P);permission('allow');shell_try('appops','set',PKG,'USE_FULL_SCREEN_INTENT','allow')
    clock(time_at(19,1,0));go();go();config(online_times=False,notify=True,blocking=False,alarm_on=True,alarm_offset=30,alarm_snooze=True,alarm_wake_check=False,alarm_vibrate=False,alarm_max_volume=False,alarm_sound='athan_khalaf_fajr',friday_reminders=True)
    net=save('network',shell('dumpsys','connectivity'))
    result('offline',shell('settings','get','global','airplane_mode_on').strip()=='1',default=[l.strip() for l in net.splitlines() if 'Active default network' in l])
    before=read('fajr_delivery').get('next_alarm');alarm('moscow')
    result('initial Moscow schedule',bool(before),due=before,city=inspect())

def initial():
    probe('city',city='grozny');clock(time_at(19,8,0))
    config('prayer_settings',alarm_on=True,notify=False,notify_adhan=False,notify_voice='athan_khalaf_one',prayer_brief_tone='0',friday_reminders=False,personal_progress_enabled=True,prayer_check_enabled='false')
def ui_case(label,day,hour,title,setting,desired,mode,second=None):
    clock(time_at(day,hour,0));launch('prayer_settings')
    tap_control(title,'text');time.sleep(1)
    if second:tap_control(second,'text');time.sleep(1)
    snap('chosen-'+label)
    values=read()
    result('UI '+label,values.get(setting)==desired,key=setting,stored=values.get(setting))
    state=inspect();due=ms(state['at']);shell('input','keyevent','KEYCODE_HOME')
    clock(due-14500,2)
    alarm('before-'+label);waituntil(due+2600)
    active=notif(label);audio=sounds(label);values=read()
    event=values.get('last_prayer_signal_v1','').split('|')
    actual_mode=event[4] if len(event)==5 and event[2]==str(due) else 'off'
    result('UI event '+label,actual_mode==mode,plan=due,expected=mode,mode=actual_mode,history=event,active=[l[:170] for l in active[:4]],audio=audio)
    shell('cmd','statusbar','expand-notifications');time.sleep(.8);snap('notification-'+label);shell('cmd','statusbar','collapse')
def schedule_batch(name,due):
    # A legitimate 10 s Fajr test is the second coalescing alarm. No broadcast injection.
    launch('alarm');btn=locate_control('Test the alarm (in 10 seconds)','text')
    l,t,r,b=map(int,re.findall(r'\d+',btn.get('bounds')))
    clock(due-7200);shell('input','tap',(l+r)//2,(t+b)//2);time.sleep(1)
    alarm(name+'-pending')
    companion=read('fajr_delivery').get('next_test')
    waituntil(due+9000)
    entries=notif(name)
    if any('channel=fajr_alarm' in s for s in entries):
        root=ui()
        options=[n for n in root.iter('node') if 'awake' in n.get('text','')]
        if options:
            l,t,r,b=map(int,re.findall(r'\d+',options[0].get('bounds')))
            shell('input','tap',(l+r)//2,(t+b)//2)
    shell('cmd','statusbar','expand-notifications');time.sleep(.8);snap('notification-'+name);shell('cmd','statusbar','collapse')
    return entries,companion
def journal():
    clock(time_at(19,10,0));launch('prayer_settings')
    tap_control('Prayer check reminders','content-desc');tap_control('15 min','text');time.sleep(1);snap('journal-ui')
    values=read();key=values.get('prayer_check_due','');d=key.split('|')
    result('journal 15 minute selector',values.get('prayer_check_enabled')=='true' and values.get('prayer_check_delay')=='15',due=key)
    due=int(d[2]);entries,other=schedule_batch('journal',due)
    result('actual quiet missed-prayer check',any('channel=quiet_prayer_check_v1' in s for s in entries),history=read().get('prayer_check_shown'),companion=other,due=due)
    launch('prayer_settings');tap_control('Prayer check reminders','content-desc');time.sleep(1)
    result('journal disabled removes scheduled reminder',read().get('prayer_check_enabled')=='false' and not read().get('prayer_check_due'))
def friday():
    clock(time_at(18,9,0));launch('prayer_settings')
    tap_control('Friday prayer reminders','text');time.sleep(1);snap('friday-ui')
    result('UI Friday enabled',read().get('friday_reminders')=='true')
    due=ms(inspect()['at'])-3600000
    entries,other=schedule_batch('friday-ui',due)
    result('UI Friday slot posted',any('channel=friday ' in s for s in entries),due=due,companion=other)
    launch('prayer_settings');tap_control('Friday prayer reminders','text');time.sleep(.5)
    result('UI Friday disabled',read().get('friday_reminders')=='false')
def ms(t):return int(dt.datetime.fromisoformat(t.split('[')[0]).timestamp()*1000)
step('setup',setup)
step('bootstrap',initial)
step('quiet',ui_case,'quiet',19,8,'Remind at prayer time','notify','true','quiet')
step('brief',ui_case,'brief',19,13,'Short notification sound','prayer_brief_tone','1','brief')
step('adhan',ui_case,'adhan',19,15,'Adhan sound','notify_voice','athan_khalaf_two','adhan','Ahmed Khalaf · Adhan II')
step('off',ui_case,'off',19,17,'Remind at prayer time','notify','false','off')
step('journal',journal)
step('friday',friday)
