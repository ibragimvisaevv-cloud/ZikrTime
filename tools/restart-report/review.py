from pathlib import Path
import collections,csv,datetime as dt,hashlib,json,re,sys
D=Path('reports')
app='com.zikrtime.app'
def read(p):return json.loads(p.read_text())
def when(n):return dt.datetime.fromtimestamp(n/1000,dt.timezone.utc).isoformat()
def label(a,prefs):
    if a['kind']=='READING_REMINDER':
        if str(a['epoch'])==prefs.get('reading_due_FRIDAY'):return 'Чтение в пятницу'
        if str(a['epoch'])==prefs.get('reading_due_BEDTIME'):return 'Чтение перед сном'
        raise ValueError('Unmatched reading intent')
    return {'FAJR_ALARM':'Будильник фаджра','PrayerAlarmReceiver':'Начало намаза','PRAYER_CHECK_REMINDER':'Напоминание отметить намаз'}[a['kind']]
def op(a):
    # setAlarmClock also has a showIntent that is independent of the delivery operation.
    m=re.search(r'operation=PendingIntent\{[^\n]*?PendingIntentRecord\{(\w+)\s+com\.zikrtime\.app\s+broadcastIntent',a['block'])
    return m[1]if m else ''
def save(name,headers,rows):
    with (D/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
alarms=[];boots=[];settings=[]
for source in sorted(D.glob('api*')):
    api=source.name
    assert 'android.permission.INTERNET' not in (source/'manifest.txt').read_text()
    assert 'android.permission.RECEIVE_BOOT_COMPLETED' in (source/'permissions.txt').read_text()
    assert 'versionCode=58' in (source/'package.txt').read_text()
    full=read(source/'checks.json')
    assert all(v['ok']for v in full)
    for case in ('enabled','friday'):
        here=source/case
        b,a=[read(here/z/'snapshot.json')for z in ('before','after')]
        p=here/'after'
        log=(p/'startup.txt').read_text()
        broadcast=(p/'broadcasts.txt').read_text()
        print('RECEIVERS',api,case)
        lines=[s.strip()for s in broadcast.splitlines() if app in s or 'android.intent.action.BOOT_COMPLETED' in s]
        for s in lines[:25]:print('INTENT',s[:250])
        events=[l for l in log.splitlines()if app in l and 'BootReceiver' in l]
        print('START',events[:2])
        assert b['boot']!=a['boot'] and int(a['number'])==int(b['number'])+1
        assert b['prefs']==a['prefs']
        assert not any(app in x for x in a['top'])
        assert not any('MainActivity' in s and ('am_proc_start' in s or 'Start proc' in s)for s in log.splitlines()if app in s)
        print('BROADCAST_SUMMARY',api,case,len(events),len(lines),'actual boot',any('BOOT_COMPLETED' in s for s in lines))
        names=[s for s in ('BootReceiver','ReadingReceiver','PrayerCheckReceiver')if app+'.prayer.'+s in broadcast]
        boots.append([api,case,b['number'],a['number'],b['boot'],a['boot'],when(b['date']),when(a['date']),len(b['active']),len(a['active']),bool(events),'; '.join(names),bool('BOOT_COMPLETED' in broadcast),'; '.join(a['top'])])
        for k in sorted(a['prefs']):
            settings.append([api,case,k,b['prefs'][k],a['prefs'][k],a['prefs'][k]==b['prefs'][k]])
        old={(x['kind'],x['epoch']):x for x in b['active']}
        assert len(old)==len(a['active'])==(5 if case=='enabled' else 1)
        for t in a['active']:
            orig=old[t['kind'],t['epoch']]
            title=label(t,a['prefs'])
            assert orig['record']!=t['record'] and orig['epoch']==t['epoch']
            assert 'RTC_WAKEUP' in t['block']
            if t['kind']=='FAJR_ALARM':assert str(t['epoch'])==a['prefs']['next_alarm']
            if t['kind']=='PRAYER_CHECK_REMINDER':assert str(t['epoch']) in a['prefs']['prayer_check_due']
            record=[api,case,title,t['kind'],when(t['epoch']),orig['epoch'],t['epoch'],orig['record'],t['record'],op(orig),op(t),'showIntent=' in t['block']]
            print('RESTORED',record)
            alarms.append(record)
            if t['kind'] in ('FAJR_ALARM','PrayerAlarmReceiver'):
                print('ANDROID_RECORD',t['block'][:1160])
        if case=='enabled':
            times={x['kind']:x['epoch'] for x in a['active']}
            assert times['PrayerAlarmReceiver']-times['FAJR_ALARM']==1800000
            assert times['PRAYER_CHECK_REMINDER']-times['PrayerAlarmReceiver']==int(a['prefs']['prayer_check_delay'])*60000
        # The operation field in the original capture may be the first showIntent.
        # Keep the original raw block and annotate both fields explicitly.
        for snapshot in (b,a):
            for row in snapshot['active']:
                row['first_intent']=row.pop('operation')
                row['broadcast_operation']=op(row)
            dest=here/snapshot['step']/'parsed.json'
            dest.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2))
    print('RESULT',api,len(full),'checks')
save('alarms',['platform','phase','purpose','tag','scheduled_utc','before_ms','after_ms','alarm_before','alarm_after','broadcast_before','broadcast_after','alarm_clock_show_intent'],alarms)
save('boots',['platform','phase','count_before','count_after','kernel_before','kernel_after','measured_before_utc','measured_after_utc','jobs_before','jobs_after','started_via_boot_receiver','receiver_names','boot_action_visible','foreground_after'],boots)
save('preferences',['platform','phase','key','before','after','same'],settings)
(D/'README.md').write_text(Path('tools/restart-report/README.md').read_text())
with (D/'SHA256SUMS').open('w')as f:
    for p in sorted(D.rglob('*')):
        if p.is_file()and p!=D/'SHA256SUMS':f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(D).as_posix()+'\n')
