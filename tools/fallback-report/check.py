from pathlib import Path
import json,re,csv,hashlib
D=Path('review')
SHA={'original':'6017ba2b3522dec588c5fa95df0f91fbbbc47d7a','patched':'f4b5e2951bea40735b1c9e8f7e849f1580634ae0'}
SAMPLES=['original-reopen','patched-reopen','patched-allow','patched-deny']
rows=[]; events=[]; apk={}; bootids=set()
def load(p): return json.loads(p.read_text())
for name in SAMPLES:
    revision,mode=name.split('-')
    home=D/name
    source=(home/'source.txt').read_text().strip()
    assert source==SHA[revision]
    assert 'android.permission.INTERNET' not in (home/'manifest.txt').read_text()
    assert 'android.permission.INTERNET' not in (home/'probe-permissions.txt').read_text()
    checksum=(home/'apk-sha256.txt').read_text().split()[0]
    assert apk.setdefault(revision,checksum)==checksum
    assert checksum=={'original':'b4b76ebbd3c54c4df7bfa44eb765b8c00dec6eea9b51fa05e3d3e7e50a274205','patched':'3a4fac93c0a1ac20f7d789d9e50aa507352bbd666fa4ea2ed1f5c1ab03c5a098'}[revision]
    assert 'versionCode=58' in (home/'package.txt').read_text()
    assert 'BootReceiver' in (home/'enabled/after/startup.txt').read_text()
    assert 'none' in (home/'network.txt').read_text().lower()
    before=load(home/'enabled/before/snapshot.json')
    boot=load(home/'enabled/after/snapshot.json')
    assert before['boot']!=boot['boot'] and int(boot['number'])==int(before['number'])+1
    bootids.add(boot['boot'])
    a=load(home/'03-after-time.json')
    final=load(home/'04-result.json')
    r=load(home/'result.json')
    v=load(home/'notice-verdict.json')
    assert r['profile']==mode and v['source']==source and v['profile']==mode
    assert a['at']<r['due']<=final['at'] and r['time_set']
    assert abs(r['clock_target']-a['at'])<16000
    for stage in [boot,before]:
        assert stage['prefs']['alarm_on']=='true' and int(stage['prefs']['next_alarm'])==r['due']
        assert [x['epoch']for x in stage['active'] if x['kind']=='FAJR_ALARM']==[r['due']]
    assert ('allow' if mode=='allow' else 'deny') in a['mode'].lower()
    journal=(home/'events.txt').read_text()
    fg='isForeground=true' in (home/'04-result-service.txt').read_text()
    restriction='ForegroundServiceStartNotAllowedException' in journal
    posted=load(home/'notices-final.json')
    system=(home/'notices-final-system.txt').read_text()
    def records(ident):
        return [s for s in system.splitlines() if 'NotificationRecord(' in s and 'com.zikrtime.app' in s and re.search(r'\bid='+str(ident)+r'\b|\|'+str(ident)+r'\|',s)]
    fallback=[x for x in posted if x.get('id')==4281 and x['event']=='posted']
    normal=[x for x in posted if x.get('id')==42 and x['event']=='posted']
    assert [x for x in posted if x['event']=='ready'] and not any(x['event']=='disconnected' for x in posted)
    assert r['alarm_service']==fg
    assert v['posts_4281']==len(fallback)
    assert v['posts_42']==len(normal)
    assert r['next_day']==(int(final['schedule']['next_alarm'])>r['due'])
    assert not (home/'final-crash.txt').read_text().count('Process: com.zikrtime.app,')
    if mode=='reopen':
        assert restriction and not normal and not records(42) and not fg
        assert not final['last_signal'] and not r['real_signal'] and r['next_day']
    if name=='patched-reopen':
        assert journal.count('Restricted alarm notice submitted')==1
        assert len(fallback)==1 and records(4281) and v['active_4281']<=1
        assert v['enqueue_4281']<=1
        assert all(x['event']!='removed' for x in posted if x.get('id')==4281)
        notice=fallback[0]
        assert notice['channel']=='fajr_alarm' and not notice['fgs'] and notice['canOpen']
        assert notice['title']=='Fajr alarm'
        assert notice['text']==notice['bigText']=='Android could not start the audible alarm. Check alarm permissions.'
        assert notice['flags'] & 0x08 and notice['flags'] & 0x10
        late=load(home/'notices-late.json')
        assert [x for x in late if x.get('id')==4281 and x['event']=='posted']==fallback
        assert '4281' in (home/'notices-late-system.txt').read_text()
    else:
        assert not fallback and not records(4281)
    if mode=='allow':
        assert not restriction and fg and r['real_signal'] and r['next_day']
        assert final['last_signal']['kind']=='fajr' and int(final['last_signal']['planned_at'])==r['due']
        assert normal and records(42)
        assert len({x['key']for x in normal})==1 and v['active_42']==1
    if mode=='deny':
        assert not restriction and not normal and not fg and not r['real_signal'] and not r['next_day']
        assert not final['last_signal']
    print('CASE',name,'FGS',fg,'denied',restriction,'42',len(normal),'4281',len(fallback),'signal',r['real_signal'],'next_day',r['next_day'])
    for item in posted:
        events.append([name]+[item.get(k) for k in ['at','event','id','key','channel','title','text','bigText','fgs','canOpen','flags']])
    window=re.search(r'window=(\S+)',' '.join(a['policies']))
    standby=re.search(r'app_standby=(\S+)',' '.join(a['policies']))
    rows.append([name,source,checksum,before['boot'],boot['boot'],r['due'],a['bucket'],window[1] if window else '',standby[1] if standby else '',restriction,fg,len(normal),len(fallback),len(records(4281)),v['active_4281'],v['enqueue_4281'],r['real_signal'],r['delta_ms'],r['next_day'],final['schedule']['next_alarm'],r['after_due_ms']])
assert len(bootids)==len(SAMPLES) and len(set(apk.values()))==2
for file,columns,lines in [
('checks.csv','case source apk_sha256 kernel_before kernel_after planned_ms standby_bucket window app_standby service_restricted foreground posts_42 posts_4281 dump_mentions_4281 active_4281 enqueue_4281 real_signal delta_ms next_day next_alarm_ms observed_ms',rows),
('notifications.csv','case at_ms event id key channel title text big_text foreground can_open flags',events)]:
    with (D/file).open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(columns.split())
        writer.writerows(lines)
(D/'README.md').write_text(Path('tools/fallback-report/README.md').read_text())
with (D/'SHA256SUMS').open('w')as f:
    for p in sorted(D.rglob('*')):
        if p.is_file()and p!=D/'SHA256SUMS':
            f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(D).as_posix()+'\n')
print('COMPLETE',len(rows),'profiles',apk)
