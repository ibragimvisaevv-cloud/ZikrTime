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

import wave,struct,math
def ms(t):return int(dt.datetime.fromisoformat(t.split('[')[0]).timestamp()*1000)
def guard():
    for table in ('iptables','ip6tables'):
        f=shell(table,'-w','-S','OUTPUT').splitlines()
        assert f[:3]==['-P OUTPUT DROP','-A OUTPUT -o lo -j ACCEPT','-A OUTPUT -j DROP'],f[:3]
    assert 'Active default network: none' in shell('dumpsys','connectivity')
def alarmstate(name):
    sv=save('service-'+name,shell('dumpsys','activity','services',PKG))
    aa=save('audio-'+name,shell('dumpsys','audio'))
    nl=save('notification-'+name,shell('dumpsys','notification','--noredact'))
    current=nl.split('Historical notifications')[0].split('Archive (')[0].split('  Notification Archive')[0].split('Snoozed notifications')[0]
    active=[l.strip()[:190] for l in current.splitlines() if 'NotificationRecord(' in l and 'pkg='+PKG+' ' in l]
    return dict(service=any('ServiceRecord{' in l and 'alarm.AlarmService' in l for l in sv.splitlines()),
                audio=any('AudioPlaybackConfiguration' in l and 'state:started' in l and 'USAGE_ALARM' in l for l in aa.splitlines()),
                current=active,app_notice=PKG+'|42|' in shell('cmd','notification','list'))
def press_match(words):
    root=ui()
    for n in root.iter('node'):
        label=n.get('text','').lower().replace('’',"'")
        if any(w==label for w in words):
            l,t,r,b=map(int,re.findall(r'\d+',n.get('bounds')))
            if r>l and b>t:
                shell('input','tap',(l+r)//2,(t+b)//2)
                return label
def friday(label,hour):
    guard();awake();clock(time_at(25,hour,0))
    probe('city',city='grozny');config('alarm',alarm_on=True,notify=False,friday_reminders=True,alarm_snooze=True)
    state=inspect();due=ms(state['at'])-3600000
    assert due>now() and dt.datetime.fromtimestamp(due/1000,UTC3).weekday()==4
    launch('alarm')
    btn=locate_control('Test the alarm (in 10 seconds)','text')
    l,t,r,b=map(int,re.findall(r'\d+',btn.get('bounds')))
    clock(due-7400)
    shell('input','tap',(l+r)//2,(t+b)//2);time.sleep(.6)
    companion=read('fajr_delivery').get('next_test')
    locked=lock();waituntil(due+7200)
    state_before=alarmstate(label+'-ringing')
    expected='id=3002 ' if hour==9 else 'id=3003 '
    friday_ok=any('channel=friday ' in line and expected in line for line in state_before['current'])
    hist=read('fajr_last_signal')
    result(label+'-delivery',friday_ok and hist.get('planned_at')==companion and (state_before['service'] or state_before['audio']),actual=state_before,expected_friday=due,companion=companion,locked=locked,history=hist)
    snap(label+'-before')
    action=press_match(["i'm awake",'turn off','я проснулся','выключить'])
    if not action:
        awake();shell('cmd','statusbar','expand-notifications');time.sleep(1)
        snap(label+'-shade');action=press_match(['turn off','выключить'])
    time.sleep(2);state_after=alarmstate(label+'-stopped')
    snap(label+'-after')
    result(label+'-stop',bool(action) and not state_after['service'] and not state_after['audio'] and not state_after['app_notice'],
           action=action,after=state_after)
    awake();shell('cmd','statusbar','expand-notifications');time.sleep(1);snap(label+'-reminder')
    shell('cmd','statusbar','collapse')
    launch('prayer_settings');tap_control('Friday prayer reminders','text');time.sleep(1.6)
    pending=shell('dumpsys','alarm').split('Alarm Stats:')[0].split('Alarm delivery history')[0]
    save(label+'-disabled',pending)
    result(label+'-disabled',read().get('friday_reminders')=='false',pending_tags=[l.strip() for l in pending.splitlines() if 'FridayReceiver' in l and 'tag=' in l][:4])
def frame():
    raw=adb('exec-out','run-as',PKG,'cat','files/player-measurement.json')
    try:return json.loads(raw)
    except Exception:return {}
def playback():
    guard();awake();clock(time_at(24,15,0));probe('city',city='grozny')
    config(notify=True,notify_adhan=True,notify_voice='athan_khalaf_one',alarm_on=False,friday_reminders=False)
    state=inspect();due=ms(state['at']);pre=read().get('prayer_delivered_'+state['next'])
    assert pre!=str(due),'previous test occurrence already marked'
    # Local non-speech sine carrier. Unmodified app engine and unmodified AlarmManager receiver.
    # No network fetch, device output or server. Android emulator launched with -noaudio.
    with wave.open('fixtures/synthetic.wav','wb') as f:
        f.setparams((1,2,8000,0,'NONE','not compressed'))
        f.writeframes(b''.join(struct.pack('<h',int(900*math.sin(2*math.pi*220*i/8000))) for i in range(8000))*90)
    adb('push','fixtures/synthetic.wav','/data/local/tmp/synthetic.wav')
    shell('run-as',PKG,'cp','/data/local/tmp/synthetic.wav','files/synthetic.wav')
    with (OUT/'probe.txt').open('w') as log:
        guard()
        proc=subprocess.Popen(['adb','shell','am','instrument','-w','com.zikrtime.adhanprobe/.PlaybackProbe'],stdout=log,stderr=log)
        start=time.monotonic();first={}
        try:
            while time.monotonic()-start<28 and proc.poll() is None:
                time.sleep(1);first=frame()
                if first.get('isPlaying') and first.get('getCurrentPosition',0)>800:break
            if not first.get('isPlaying'):
                print((OUT/'probe.txt').read_text()[-1400:])
                raise AssertionError('No verified local media playback')
            clock(due-15000,1)
            time.sleep(1);before=frame();shell('input','keyevent','KEYCODE_HOME')
            sounds('media-playing');waituntil(due+2300)
            after=frame();sounds('media-interrupted');notices=notif('media-interrupted')
            actual=read().get('last_prayer_signal_v1','').split('|')
            confirmed=len(actual)==5 and actual[2]==str(due) and actual[4]=='adhan' and any('channel=prayer_adhan' in l for l in notices)
            result('new real adhan delivery',confirmed,planned=due,delivered='|'.join(actual),previous=pre)
            time.sleep(3);later=frame()
            result('actual app player paused by new adhan',confirmed and before.get('isPlaying') and after.get('isPlaying')==False and after.get('getPlayWhenReady')==False and after.get('getCurrentPosition',0)>before.get('getCurrentPosition',0) and later.get('ms',0)>after.get('ms',0)+2000 and abs(after.get('getCurrentPosition')-later.get('getCurrentPosition'))<=200,
                   before=before,after=after,later=later)
            shell('cmd','statusbar','expand-notifications');time.sleep(1);snap('new-adhan-player');shell('cmd','statusbar','collapse')
        finally:
            shell('am','force-stop',PKG)
            try:proc.wait(timeout=10)
            except Exception:proc.kill()
step('setup',setup)
step('friday-jumuah',friday,'friday-jumuah',9)
step('friday-hour',friday,'friday-hour',15)
step('player',playback)
guard()
(OUT/'completed.txt').write_text('Done. Per-test assertions in alarm-checks.json.')
