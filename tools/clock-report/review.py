from pathlib import Path
import collections,csv,json,re,datetime as dt,hashlib
D=Path('review')
names={'allow':'Разрешены точные будильники','deny':'Доступ запрещён','reopen':'Доступ запрещён, приложение открывали'}
names.update({'deny-long':'Продлили наблюдение, запрещены','reopen-long':'Продлили наблюдение, открывали'})
def load(p):return json.loads(p.read_text())
def utc(n):return dt.datetime.fromtimestamp(n/1000,dt.timezone.utc).isoformat(timespec='milliseconds')
def yes(v):return 'Да' if v else 'Нет'
def cond(mode,key):
    s=next((x for x in mode['policies'] if key+'=' in x),'')
    v=re.search(r'\b'+key+r'=(\S+)',s)
    return v[1] if v else ''
def store(name,header,rows):
    with (D/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
        c=csv.writer(f)
        c.writerow(header)
        c.writerows(rows)
rows=[];details=[];summary=[];notes=[]
for name,display in names.items():
    source=D/name
    if not (source/'result.json').exists():
        print('INCOMPLETE',name)
        continue
    r=load(source/'result.json')
    print('CASE',r)
    before,boot=[load(source/'enabled'/tag/'snapshot.json')for tag in ['before','after']]
    assert before['boot']!=boot['boot'] and int(boot['number'])==int(before['number'])+1
    assert boot['prefs']['alarm_on']=='true' and before['prefs']['alarm_on']=='true'
    for sample in [before,boot]:
        assert [x['epoch']for x in sample['active'] if x['kind']=='FAJR_ALARM']==[r['due']]
    assert 'android.permission.INTERNET' not in (source/'manifest.txt').read_text()
    assert (source/'apk-sha256.txt').read_text().split()[0]=='328bc0578670c59427abc29e142f4a6835aabc1d3729adb6466963a093e6a53b'
    assert 'versionCode=58' in (source/'package.txt').read_text()
    assert 'BootReceiver' in (source/'enabled/after/startup.txt').read_text()
    current=load(source/'03-after-time.json')
    final=load(source/'04-result.json')
    prior=load(source/'01-boot.json')
    assert current['at']<r['due']<=final['at']
    assert abs(r['clock_target']-current['at'])<16000
    assert current['at']-prior['at']>1200000
    assert ('allow' if name=='allow' else 'deny') in current['mode'].lower()
    assert r['time_set']
    delivered=r['real_signal']
    observed=r['after_due_ms']
    last=final['last_signal']
    next_signal=final['schedule'].get('next_alarm')
    eventlog=(source/'events.txt').read_text()
    evidence=(source/'04-result-service.txt').read_text()
    fg=bool(re.search(r'isForeground=true|foregroundId=42',evidence))
    restricted='ForegroundServiceStartNotAllowedException' in eventlog or 'Alarm service start was restricted' in eventlog
    print('FGS',name,fg,restricted)
    for line in (eventlog+'\n'+evidence).splitlines():
        if any(s in line for s in ['ForegroundServiceStartNotAllowedException','Alarm service start was restricted','isForeground=','foregroundId=','startForegroundService() not allowed','ServiceRecord{','Background started FGS:']): print('FG_TRACE',name,line.strip()[:360])
    if name.endswith('-long') and not delivered:
        span=re.search(r'(\d+)s(\d+)ms',cond(current,'window'))
        assert span and observed>int(span[1])*1000+int(span[2])
    if delivered:
        assert r['alarm_service'] and 'AlarmService' in evidence
        assert last['kind']=='fajr'and int(last['planned_at'])==r['due']
        assert r['delta_ms']==int(last['fired_at'])-r['due']
        assert r['next_day'] and int(next_signal)>r['due']
    status=('Сработал через '+str(r['delta_ms'])+' мс')if delivered else ('Нет запуска за '+str(round(observed/1000))+' с')
    summary.append('| '+display+' | '+cond(current,'window')+' | '+current['bucket']+' | '+status+' | '+yes(r['next_day'])+' |')
    rows.append([name,before['boot'],boot['boot'],utc(r['due']),utc(r['clock_target']),utc(current['at']),r['time_set'],current['bucket'],cond(current,'window'),cond(current,'requester'),cond(current,'app_standby'),delivered,r['delta_ms'],observed,fg,restricted,'AlarmService' in eventlog,'AlarmService' in evidence,last.get('kind'),last.get('planned_at'),last.get('fired_at'),r['next_day'],next_signal,utc(int(next_signal))if next_signal else ''])
    for k in ['01-boot','02-reopened','03-after-time','04-result']:
        f=source/(k+'.json')
        if not f.exists():continue
        row=load(f)
        details.append([name,k,utc(row['at']),row['bucket'],row['mode'],cond(row,'window'),cond(row,'requester'),cond(row,'app_standby'),cond(row,'battery_saver'),row['service_active'],row['schedule'].get('next_alarm'),'; '.join(row['top'])])
    print('PROFILE',name,r['time_set'],r['real_signal'],r['delta_ms'],r['alarm_service'],r['next_day'],current['bucket'],cond(current,'window'),cond(current,'requester'),cond(current,'app_standby'))
assert len(rows)==len(names)
store('delivery','profile kernel_before kernel_after planned_utc target_utc measured_utc time_set_in_history standby_bucket window requested_delay standby_policy confirmed_fajr delta_ms observed_through_ms service_in_foreground start_restricted event_mentions_service service_dump_mentions_service signal_kind planned_ms fired_ms next_day next_alarm_ms next_alarm_utc'.split(),rows)
store('policy','profile point measured_utc standby_bucket exact_access window requested_delay standby battery_saver service_name_in_dump next_alarm_ms foreground'.split(),details)
(D/'README.md').write_text(Path('tools/clock-report/README.md').read_text().replace('TABLE_ROWS','\n'.join(summary)))
with (D/'SHA256SUMS').open('w')as f:
    for p in sorted(D.rglob('*')):
        if p.is_file()and p!=D/'SHA256SUMS':
            f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(D).as_posix()+'\n')
print('COMPLETE',len(rows))