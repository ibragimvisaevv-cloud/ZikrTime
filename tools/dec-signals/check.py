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
def pickcity():
    before=read('fajr_delivery').get('next_alarm')
    launch('city');snap('city-picker');tap_control('Search for a city','text')
    shell('input','text','Grozny');time.sleep(1);snap('city-seek');tap_control('Grozny','text');time.sleep(3)
    snap('city-changed');after=read('fajr_delivery').get('next_alarm');city=read().get('city_id');alarm('grozny')
    result('UI change Moscow to Grozny',city=='grozny' and after!=before,before=before,after=after,city=city,plan=inspect())
def prepare():
    if read().get('city_id')!='grozny':probe('city',city='grozny')
    config('alarm',alarm_on=False)
    snap('alarm-off')
    result('Fajr disabled',not read('fajr_delivery').get('next_alarm'))
    tap_control('Wake me up for Fajr','text');time.sleep(2);snap('alarm-on')
    result('UI enable Fajr',read().get('alarm_on')=='true' and bool(read('fajr_delivery').get('next_alarm')))
def voice_ui():
    tap_control('Ahmed Khalaf · Adhan II','text');time.sleep(.5)
    result('sound selection',read().get('alarm_sound')=='athan_khalaf_two',value=read().get('alarm_sound'))
    labels=snap('voice-choices')
    tap_control('Listen','content-desc');time.sleep(.9)
    audio=sounds('preview')
    result('preview',any('started' in l.lower() for l in audio),audio=audio,labels=snap('voice-preview')[:30])
def test_ui():
    go('alarm')
    launch('alarm');tap_control('Test the alarm (in 10 seconds)','text');time.sleep(.5)
    due=int(read('fajr_delivery').get('next_test') or 0)
    assert due>0,'no next_test'
    sleeping=lock();waituntil(due+2600)
    audio=sounds('test')
    hist=read('fajr_last_signal');visible=notif('test')
    labels=snap('alarm-test')
    result('10s test while locked',hist.get('kind')=='test' and str(due)==hist.get('planned_at') and any('channel=fajr_alarm' in s for s in visible),asleep=sleeping,history=hist,audio=audio,labels=labels[:15])
    stop('test')
def trigger_fajr(name='fajr',snooze=False,silent=False):
    due=int(read('fajr_delivery').get('next_alarm') or 0)
    assert due>0,'no due time'
    clock(due-17000,2);alarm('pre-'+name)
    shell('input','keyevent','KEYCODE_HOME');sleeping=lock()
    waituntil(due+2600);audio=sounds(name)
    hist=read('fajr_last_signal');visible=notif(name)
    active=any('channel=fajr_alarm' in s for s in visible)
    expected='snooze' if snooze else 'fajr'
    labels=snap('alarm-'+name)
    result('delivery '+name,((hist.get('planned_at')!=str(due) and not active) if silent else (hist.get('kind')==expected and hist.get('planned_at')==str(due) and active)),due=due,history=hist,active=active,asleep=sleeping,labels=labels[:15],audio=audio)
    if silent:awake();return
    if name=='fajr':
        tap_control('Snooze 5 min','text');time.sleep(1)
        s=int(read().get('alarm_snooze_at') or 0)
        result('snooze set 5 minutes',s>0 and abs(s-now()-300000)<7000 and str(s)==read('fajr_delivery').get('next_alarm'),at=s)
        awake();return
    stop(name)
def stop(name):
    try:tap_control("I'm awake",'text')
    except Exception:
        try:tap_control('I’m awake','text')
        except Exception:
            awake()
            shell_try('run-as',PKG,'/system/bin/am','startservice','-n',PKG+'/.alarm.AlarmService','-a',PKG+'.ALARM_STOP')
            result('UI stop '+name,False)
    time.sleep(2);active=any('channel=fajr_alarm' in s for s in notif(name+'-stop'))
    result('no ringing '+name,not active);awake()
def prepare_real():
    awake();clock(time_at(19,1,0));config('alarm',alarm_on=True,alarm_offset=30,alarm_snooze=True,alarm_sound='athan_khalaf_fajr',alarm_snooze_at=None)
    d=inspect();due=int(read('fajr_delivery').get('next_alarm') or 0);prayer=ms(d['at'])
    result('Fajr offset 30 min',d['next']=='FAJR' and prayer-due==1800000,expected=prayer,alarm=due,city=d['city'])
def ms(t):return int(dt.datetime.fromisoformat(t.split('[')[0]).timestamp()*1000)
def signal(name,day,hour,mode,channel,post=True,**args):
    awake();clock(time_at(day,hour,0));config(notify=mode!='off',notify_adhan=mode=='adhan',prayer_brief_tone='1' if mode=='brief' else '0',alarm_on=False,**args)
    state=inspect();due=ms(state['at']);key='prayer_delivered_'+state['next']
    shell('input','keyevent','KEYCODE_HOME');clock(due-15000,2);scheduled=alarm('pre-'+name)
    waituntil(due+2300);audio=sounds(name)
    history=read();posted=history.get(key)==str(due);visible=notif(name)
    present=any('channel='+channel+' ' in l for l in visible)
    save('last-'+name,history.get('last_prayer_signal_v1',''))
    result(name,posted==post and (not post or present),schedule=state,planned=due,delivered=history.get('last_prayer_signal_v1'),visible=present,audio=audio)
    shell('cmd','statusbar','expand-notifications');time.sleep(1);snap('signal-'+name);shell('cmd','statusbar','collapse')
def no_notif():
    shell('pm','revoke',PKG,P);time.sleep(1)
    signal('denied-notifications',20,8,'adhan','prayer_adhan_athan_khalaf_one',False,notify_voice='athan_khalaf_one')
    clock(time_at(20,1,0));config(alarm_on=True)
    trigger_fajr('permission-denied',False,True)
def restore():
    shell('pm','grant',PKG,P)
    signal('granted-notifications',20,13,'adhan','prayer_adhan_athan_khalaf_one',True,notify_voice='athan_khalaf_one')
def inexact():
    op=permission('deny');clock(time_at(21,1,0));config(alarm_on=True)
    due=int(read('fajr_delivery')['next_alarm']);clock(due-14000,2)
    a=alarm('exact-denied')
    result('permission exact denied',('deny' in op or 'ignore' in op) and bool(due),op=op,summary=a[:750])
    waituntil(due+9000);hist=read('fajr_last_signal')
    result('inexact at +9s (lateness observation)',hist.get('planned_at')==str(due),planned=due,history=hist)
    if any('channel=fajr_alarm' in l for l in notif('inexact')):stop('inexact')
def exact():
    op=permission('allow');clock(time_at(22,1,0));config(alarm_on=True);a=alarm('exact-restored')
    shell('dumpsys','battery','unplug');shell('cmd','power','set-mode','1');time.sleep(1)
    low=shell('settings','get','global','low_power').strip()
    result('permission restored with battery saver',low=='1' and 'allow' in op,op=op,saver=low,summary=a[:700])
    trigger_fajr('battery-saver')
def reboot():
    shell('cmd','power','set-mode','0');shell('dumpsys','battery','reset')
    clock(time_at(19,1,0));config(alarm_on=True)
    shell('input','keyevent','KEYCODE_HOME')
    adb('reboot');adb('wait-for-device');end=time.monotonic()+180
    while shell('getprop','sys.boot_completed').strip()!='1':
        if time.monotonic()>end:raise AssertionError('boot timeout')
        time.sleep(2)
    awake();time.sleep(12);a=alarm('after-boot')
    result('boot without app launch','AlarmReceiver' in a and 'PrayerAlarmReceiver' in a,summary=a[:1200],due=read('fajr_delivery'))
    trigger_fajr('reboot')
def friday(label,hour):
    clock(time_at(18,hour,0));config(friday_reminders=True,alarm_on=False)
    d=inspect();due=ms(d['at'])-3600000
    assert due>now(),'base time not early enough for Friday slot'
    clock(due-17000,2);alarm('pre-'+label)
    waituntil(due+7000);active=notif(label)
    expected='id=3002 ' if hour==9 else 'id=3003 '
    ok=any('channel=friday ' in l and expected in l for l in active)
    result(label,ok,due=due,checked=now(),prayer=d['next'],records=[l[:240] for l in active if 'friday' in l])
    shell('cmd','statusbar','expand-notifications');time.sleep(1);snap(label);shell('cmd','statusbar','collapse')

def accuratecity():
    # Keep the new city's choice, without clock broadcasts, from before the UI selection until
    # after the old city's planned alarm. This rules out a stale PendingIntent hidden by TIME_SET.
    clock(time_at(19,1,0));probe('city',city='moscow');config('home',alarm_on=True,alarm_offset=30)
    before=int(read('fajr_delivery')['next_alarm'])
    clock(before-52000);launch('city')
    tap_control('Search for a city','text');shell('input','text','Grozny');time.sleep(1)
    shell('input','keyevent','KEYCODE_BACK');time.sleep(1);snap('correct-city-list')
    choices=[n for n in ui().iter('node') if n.get('text')=='Grozny' and 'EditText' not in n.get('class','')]
    assert choices,'Grozny missing from list'
    l,t,r,b=map(int,re.findall(r'\d+',choices[-1].get('bounds')))
    shell('input','tap',(l+r)//2,(t+b)//2);time.sleep(3)
    snap('city-chosen')
    current=read().get('city_id');new=int(read('fajr_delivery')['next_alarm'])
    raw=shell('dumpsys','alarm').split('Alarm Stats:')[0];save('city-after-submit',raw)
    before_pending=any('origWhen '+str(before) in l and PKG in l for l in raw.splitlines())
    result('Grozny UI tap removes Moscow alarm',current=='grozny' and before!=new and not before_pending,city=current,old=before,new=new,old_remains=before_pending)
    waituntil(before+3600)
    hist=read('fajr_last_signal')
    result('no old Fajr after city change',current=='grozny' and hist.get('planned_at')!=str(before) and not any('channel=fajr_alarm' in s for s in notif('no-old')),history=hist,second_check=now(),old=before)
def friday_alarm(label,hour):
    clock(time_at(18,hour,0))
    config('alarm',alarm_on=True,friday_reminders=True,alarm_snooze=True)
    state=inspect();due=ms(state['at'])-3600000
    assert due>now()
    launch('alarm')
    btn=locate_control('Test the alarm (in 10 seconds)','text')
    l,t,r,b=map(int,re.findall(r'\d+',btn.get('bounds')))
    # Inexact alarms may be batched. Schedule an actual user-accessible 10s alarm test to wake
    # the system after the Friday slot, never invoke FridayReceiver or send its broadcast.
    clock(due-7800)
    shell('input','tap',(l+r)//2,(t+b)//2);time.sleep(1)
    wakeup=int(read('fajr_delivery').get('next_test') or 0)
    alarm('before-'+label);waituntil(due+8000)
    active=notif(label);expected='id=3002 ' if hour==9 else 'id=3003 '
    ok=any('channel=friday ' in l and expected in l for l in active)
    result(label,ok,due=due,checked=now(),prayer=state['next'],companion_alarm=wakeup,records=[l[:240] for l in active if 'friday' in l])
    if any('channel=fajr_alarm' in l for l in active):stop(label)
    shell('cmd','statusbar','expand-notifications');time.sleep(1);snap(label);shell('cmd','statusbar','collapse')
def startup():
    shell('cmd','power','set-mode','0');shell('dumpsys','battery','reset')
    clock(time_at(19,1,0));config(alarm_on=True,notify=True)
    shell('input','keyevent','KEYCODE_HOME')
    adb('reboot');adb('wait-for-device');end=time.monotonic()+180
    while shell('getprop','sys.boot_completed').strip()!='1':
        if time.monotonic()>end:raise AssertionError('boot timeout')
        time.sleep(2)
    awake();end=time.monotonic()+60
    while time.monotonic()<end:
        time.sleep(4)
        raw=shell('dumpsys','alarm')
        lines=[l.strip() for l in raw.split('Alarm Stats:')[0].splitlines() if PKG in l and ('FAJR_ALARM' in l or 'PrayerAlarmReceiver' in l or 'FridayReceiver' in l)]
        if any('FAJR_ALARM' in l for l in lines) and any('PrayerAlarmReceiver' in l for l in lines):break
    save('after-boot-registration',raw)
    result('automatic boot alarm registration',any('FAJR_ALARM' in l for l in lines) and any('PrayerAlarmReceiver' in l for l in lines),visible=lines[:8],due=read('fajr_delivery'))
    trigger_fajr('reboot')
def player():
    import uuid
    awake();shell('cmd','connectivity','airplane-mode','disable');shell('svc','wifi','enable');shell('svc','data','enable')
    time.sleep(8)
    def inspect_player():
        token=uuid.uuid4().hex
        shell('am','start','-W','-n',MAIN,'--ez','qa_audio_probe','true','--es','qa_audio_probe_id',token)
        time.sleep(.35)
        raw=json.loads(adb('exec-out','run-as',PKG,'cat','files/qa-audio-state.json'))
        assert raw['probeId']==token
        return {k:raw['player'].get(k) for k in ['surahId','isPlaying','playWhenReady','positionMs','durationMs','error']}
    clock(time_at(19,15,0));config(notify=True,notify_adhan=True,notify_voice='athan_khalaf_one',alarm_on=False)
    due=ms(inspect()['at'])
    shell('am','start','-S','-W','-n',MAIN,'--es','qa_screen','quran_audio','--ei','qa_surah','1','--es','qa_lang','en','--ez','qa_onboarded','true')
    time.sleep(3)
    tap_control('audio_play_pause')
    end=time.monotonic()+50
    while time.monotonic()<end:
        before=inspect_player()
        if before['isPlaying']:break
        time.sleep(.8)
    snap('playing-before')
    assert before['isPlaying'],'player not started '+str(before)
    clock(due-17000,1)
    active=inspect_player();shell('input','keyevent','KEYCODE_HOME')
    waituntil(due+3000);channels=notif('pause-on-adhan')
    after=inspect_player();snap('after-adhan')
    result('real adhan pauses Quran playback',active['isPlaying'] and not after['isPlaying'] and not after['playWhenReady'] and any('channel=prayer_adhan' in l for l in channels),before=active,after=after,posted=read().get('last_prayer_signal_v1'))
def saver():
    shell('pm','grant',PKG,P)
    clock(time_at(22,1,0));config(alarm_on=True)
    shell('dumpsys','battery','unplug');shell('cmd','power','set-mode','1');time.sleep(1)
    low=shell('settings','get','global','low_power').strip()
    result('Android 15 battery saver active',low=='1',saver=low)
    trigger_fajr('battery-saver')

step('setup',setup)
step('change-city',accuratecity)
step('enable',prepare)
step('voice',voice_ui)
step('test-ui',test_ui)
step('prepare-real',prepare_real)
step('fajr',trigger_fajr)
if int(read().get('alarm_snooze_at') or 0)>now():step('snooze',trigger_fajr,'snooze',True)
step('quiet',signal,'quiet',19,8,'quiet','prayer_quiet_v1')
step('short',signal,'short',19,13,'brief','prayer_brief_v1')
step('adhan',lambda:signal('adhan',19,15,'adhan','prayer_adhan_athan_khalaf_two',notify_voice='athan_khalaf_two'))
step('off',signal,'off',19,17,'off','prayer_quiet_v1',False)
step('notification-denied',no_notif)
step('notification-restored',restore)
step('battery',saver)
step('boot',startup)
step('friday-before-jumuah',friday_alarm,'friday-before-jumuah',9)
step('friday-before-maghrib',friday_alarm,'friday-before-maghrib',15)
step('player',player)
(OUT/'completed.txt').write_text('Alarm tests completed; individual results in alarm-checks.json')
