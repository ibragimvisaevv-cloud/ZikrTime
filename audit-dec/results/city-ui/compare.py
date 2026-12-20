"""After extracting evidence into <run>/{0,1}, run compare.py <run> <ui.csv>.
Reference is the separate JVM execution of the same calendar code in build 58, NOT independent external verification.
"""
import csv, datetime as dt, json, re, sys, collections
from pathlib import Path
from zoneinfo import ZoneInfo
D=Path(__file__).parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def alarm_epoch(raw,device_zone):
    # AlarmManager varies formatting between SDKs. Only use the active receiver's own block.
    for block in raw.split('\n--\n'):
        if 'PrayerAlarmReceiver' not in block or 'origWhen' not in block:continue
        if m:=re.search(r'\borigWhen[ =]+(\d{13})\b',block):
            return m[1]
        if m:=re.search(r'\borigWhen[ =]+(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?)',block):
            if not device_zone:return ''
            return str(round(dt.datetime.fromisoformat(m[1]).replace(tzinfo=device_zone).timestamp()*1000))
    return ''
def write(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        out.writeheader()
        out.writerows(rows)
keys=['fajr','sunrise','dhuhr','asr','maghrib','isha']
labels=['Фаджр','Восход','Зухр','Аср','Магриб','Иша']
def expected_next(city,now):
    options=[]
    for offset in (-1,0,1):
        day=now.date()+dt.timedelta(days=offset)
        schedule=reference[city,day.isoformat()]
        for i,t in enumerate(schedule):
            if i==1:continue
            local=dt.datetime.combine(day,dt.time.fromisoformat(t),now.tzinfo)
            if i==0 and t>schedule[1]:local-=dt.timedelta(days=1)
            if i==5 and t<schedule[4]:local+=dt.timedelta(days=1)
            if local>now:options.append((local,labels[i]+' '+t))
    return min(options)
def compare(city,part,obs,stamp,day):
    date=f'2026-12-{day}'
    times=reference[city['id'],date]
    fields=dict(id=city['id'],ru=city['ru'],zone=city['zone'],phase=stamp,date=date,part=part,
                screenshot=f"{part}/screens/{city['id']}-{stamp}.jpg",
                trace=f"{part}/dumps/{city['id']}-{stamp}.json")
    def get(s):return obs.get(stamp+'_'+s,'')
    failed=[]
    def check(field,state,available=True):
        fields[field]='n/a' if not available else ('ok' if state else 'mismatch')
        if available and not state:failed.append(field)
    display=get('times').split('|')
    for i,k in enumerate(keys):
        fields[k]=display[i] if len(display)==6 else ''
        fields[k+'_jvm']=times[i]
        check('check_'+k,fields[k]==times[i])
    check('search_by_name',obs.get('query')==obs.get('hit')==city['ru'])
    check('selected_id',obs.get('selected')==city['id'])
    check('displayed_name',get('city')==city['ru'])
    check('date_label',f'{day} дек' in get('date'))
    check('source_visible',bool(get('source')))
    fields.update(source=get('source'),next_prayer=get('next'),date_label_ui=get('date'))
    if stamp=='day':
        check('source_switched',bool(obs.get('alternate')) and obs.get('restored')=='yes',obs.get('restored')!='not-applicable')
        if obs.get('alternate_seen'):
            check('alternate_label_seen',obs['alternate_seen']=='yes')
        if obs.get('city_preview'):
            check('summary_times',all(t in obs['city_preview'] for t in times))
    if stamp=='reopen':
        check('new_process',obs.get('pid') and obs.get('newpid') and obs['pid']!=obs['newpid'])
        check('city_persisted',obs.get('restarted_id')==city['id'])
        check('source_persisted',get('source') and get('source')==obs.get('day_source'))
    if get('epoch'):
        now=dt.datetime.fromtimestamp(int(get('epoch'))/1000,ZoneInfo(city['zone']))
        fields['local_epoch']=now.isoformat()
        check('device_instant',date==now.date().isoformat())
        if date==now.date().isoformat():
            t,title=expected_next(city['id'],now)
            fields['next_jvm']=title
            check('next_matches_jvm',title==get('next'))
            if stamp!='reopen':
                fields['alarm_epoch']=get('alarm')
                fields['expected_alarm_epoch']=int(t.timestamp()*1000)
                check('alarm_read',bool(get('alarm')))
                if get('alarm'):
                    check('alarm_minute',int(get('alarm'))//60000==int(t.timestamp())//60)
                widget=get('widget')
                fields['widget_ui']=widget
                check('widget_available','|' in widget)
                if '|' in widget:
                    check('widget_city',city['ru'] in widget)
                    check('widget_next',title.replace(' ',', ') in widget or title.replace(' ','|') in widget)
                    check('widget_six',all(label+' '+clock in widget for label,clock in zip(labels,times)))
    fields.update(status='inspect' if failed else 'matched',issues='|'.join(failed))
    return fields
if __name__=='__main__':
    out=Path(sys.argv[1])
    catalog=read(D/'catalog.csv')
    reference={(r['id'],r['date']):[r[k] for k in keys] for r in read(Path(sys.argv[2]))}
    observations={}
    rows=[]
    for part in ('0','1','2','3','4','5'):
        if not (out/part/'observations.csv').exists():continue
        build=out/part/'build.txt'
        try:zone=ZoneInfo(build.read_text(encoding='utf-8').splitlines()[-1].strip())
        except (IndexError,KeyError,ValueError,FileNotFoundError):zone=None
        raw=out/part/'alarms.json'
        original=json.loads(raw.read_text(encoding='utf-8')) if raw.is_file() else {}
        for obs in read(out/part/'observations.csv'):
            for name in ('day','tomorrow'):
                evidence=out/part/'dumps'/(obs['id']+'-'+name+'-alarm.txt')
                if not obs.get(name+'_alarm') and evidence.is_file():
                    obs[name+'_alarm']=alarm_epoch(evidence.read_text(encoding='utf-8'),zone)
                if not obs.get(name+'_alarm') and evidence.name in original:
                    obs[name+'_alarm']=alarm_epoch(original[evidence.name],zone)
            assert obs['id'] not in observations,obs['id']
            observations[obs['id']]=(part,obs)
    unknown=set(observations)-{c['id'] for c in catalog}
    assert not unknown,unknown
    for city in catalog:
        if city['id'] not in observations:continue
        part,obs=observations[city['id']]
        for phase,day in [('day',19),('reopen',19),('tomorrow',20)]:
            if obs.get(phase+'_times'):rows.append(compare(city,part,obs,phase,day))
    write(out/'comparison.csv',rows)
    write(out/'UI.csv',[r for _,r in observations.values()])
    missing={c['id'] for c in catalog}-{r['id'] for r in rows if r['phase']=='tomorrow'}
    report={'catalog':len(catalog),'attempted':len(observations),'missing_full_journey':sorted(missing),
            'records':len(rows),'observed_minutes':len(rows)*6,
            'phases':dict(collections.Counter(r['phase'] for r in rows)),
            'checks':{k:dict(collections.Counter(r[k] for r in rows if k in r)) for k in sorted(set().union(*(set(r) for r in rows))) if any(r.get(k) in ['ok','n/a','mismatch'] for r in rows)}}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    (out/'comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
