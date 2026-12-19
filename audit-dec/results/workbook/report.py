#!/usr/bin/env python3
"""Read only local observations. Pack a standalone, offline Russian city audit with per-view CSV export."""
import argparse, csv, datetime as dt, json, os, re, sys, collections as coll
from pathlib import Path
from zoneinfo import ZoneInfo
p=argparse.ArgumentParser()
p.add_argument('--root',type=Path,default=Path('audit-dec/results'))
p.add_argument('--output',type=Path,default=Path('ZikrTime-58-All-Cities.html'))
p.add_argument('--assets',type=Path,default=Path('app/src/main/assets/prayer'))
p.add_argument('--evidence',type=Path,default=Path('evidence'))
p.add_argument('--strict',action='store_true')
o=p.parse_args()
root=o.root
joined=root/'cities'/'joined'
runs={'57':'50533937637','58':'50544524691'}
urlroot='https://github.com/'+os.environ.get('GITHUB_REPOSITORY','ibragimvisaevv-cloud/ZikrTime')+'/actions/runs/'
fields='fajr sunrise dhuhr asr maghrib isha'.split()
labels='Фаджр Восход Зухр Аср Магриб Иша'.split()
today='2026-12-19'
days=[today,'2026-12-20','2026-12-31','2027-01-01','2027-12-31','2028-02-29']
scope={(dt.date(2026,1,1)+dt.timedelta(days=t)).isoformat() for t in range(730)}
scope.update(['2028-02-28','2028-02-29','2028-03-01'])
def read(path):
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as f:
            yield from csv.DictReader(f)
def data(name): return read(joined/(name+'.csv'))
def clean(s):return (s or '').replace(' • ',', ').replace(' · ',', ').replace(' | ',', ')
def iv(s):return int(s) if str(s or '').isdigit() else (0 if s==0 else None)
def datestr(s):
    if not s:return None
    return '.'.join(s[:10].split('-')[::-1])
def vec(row,prefix):return [row.get(prefix+f,'') for f in fields]
def text(values):
    if not values or not any(values):return None
    return ' '.join(v if v else '—' for v in values)
def minutes(s):
    h,m,*t=map(int,s.split(':'))
    return h*60+m+int(bool(t) and t[0]>=30)
def diff(x,y):
    if not (x and y):return None
    return (minutes(x)-minutes(y)+720)%1440-720
def delta(x,y):return [diff(a,b) for a,b in zip(x,y)] if x and y else []
def sign(x):return None if x is None else str(x) if x<=0 else '+'+str(x)
def diffs(a):return ' '.join(sign(v) if v is not None else '—' for v in a) if a and any(v is not None for v in a) else None
def source(s):return 'Расчёт на устройстве' if s=='CALC' else clean(s)
def published(s):return bool(s and s!='CALC' and not s.lower().startswith(('расчёт','полярная оценка','расчет')))
def kind(x):
    k=x.get('reference_type','')
    if not any(vec(x,'ref_')):return 'Нет эталона'
    if k=='Встроенная таблица':return k
    if 'без года' in k:return 'Таблица без года'
    if 'копия' in k:return 'Архивная копия'
    if not published(x.get('after_source')) or 'модель' in k.lower():return 'Модель'
    return 'Таблица'
def events(d,a):
    return {d+f:v for f,v in zip(fields,a)}
def parse_alarm(raw):
    for block in raw.split('\n--\n'):
        if 'PrayerAlarmReceiver' not in block:continue
        m=re.search(r'\borigWhen[ =]+(\d{13})\b',block)
        if m:return m[1]
        m=re.search(r'\borigWhen[ =]+(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?)',block)
        if m:return str(int(dt.datetime.fromisoformat(m[1]).replace(tzinfo=dt.timezone.utc).timestamp()*1000))
    return ''
def raw_records(v):
    found={}
    for part in ('0','1'):
        loc=o.evidence/v/('city-ui-'+part)
        if not (loc/'observations.csv').exists():
            loc=root/('city-ui' if v=='57' else 'city-ui-58')/'runs'/runs[v]/part
        for obs in read(loc/'observations.csv'):
            i=obs['id']
            for stamp in ('day','reopen','tomorrow'):
                def get(f):return obs.get(stamp+'_'+f,'')
                key=i,stamp
                assert key not in found,key
                d=days[int(stamp=='tomorrow')]
                clocks=get('times').split('|')
                assert len(clocks)==6 and all(re.fullmatch(r'\d\d:\d\d',s) for s in clocks),(v,key,'clock format')
                now=dt.datetime.fromtimestamp(int(get('epoch'))/1000,ZoneInfo(obs['zone']))
                assert now.date().isoformat()==d and obs['status']=='observed',(v,key,d)
                title=get('next')
                rec={'id':i,'ru':obs['ru'],'zone':obs['zone'],'date':d,'phase':stamp,'next_prayer':title,
                     'source':get('source'),'selected':obs['selected']==i,'search':obs['query']==obs['hit']==obs['ru'],'raw':True,
                     'persisted':obs['restarted_id']==i and obs['pid']!=obs['newpid'] and obs['day_source']==obs['reopen_source'],
                     'switched':bool(obs.get('alternate')) and obs.get('restored')=='yes',**events('',clocks)}
                if stamp!='reopen':
                    alarm=get('alarm')
                    trace=loc/'dumps'/(i+'-'+stamp+'-alarm.txt')
                    if not alarm and trace.is_file():alarm=parse_alarm(trace.read_text(encoding='utf-8'))
                    widget=get('widget')
                    pair=title.split()
                    scheduled=dt.datetime.fromtimestamp(int(alarm)/1000,now.tzinfo) if alarm else None
                    rec['alarm_epoch']=alarm
                    rec['schedule']=scheduled.strftime('%H:%M') if scheduled else None
                    rec['alarm_minute']='ok' if scheduled and scheduled.date()==now.date() and scheduled.strftime('%H:%M')==pair[-1] else ''
                    rec['widget_six']='ok' if all(n+' '+t in widget for n,t in zip(labels,clocks)) else ''
                    rec['widget_next']='ok' if title.replace(' ',', ') in widget or title.replace(' ','|') in widget else ''
                candidates=[(v1,labels[j]+' '+v1)for j,v1 in enumerate(clocks) if j!=1 and v1>now.strftime('%H:%M')]
                rec['next_matches_display']='ok' if candidates and min(candidates)[1]==title else ''
                found[key]=rec
    return found
def get_ui(v):
    folder=root/('city-ui' if v=='57' else 'city-ui-58')/'runs'/runs[v]
    processed={}
    for row in read(folder/'comparison.csv'):
        k=row['id'],row['phase']
        assert k not in processed,(k,v)
        processed[k]=row
    return processed or raw_records(v)
ui={v:get_ui(v) for v in runs}
catalog={}
for file in [root/'city-ui-58'/'catalog.csv',root/'city-ui'/'catalog.csv',o.evidence/'catalog.csv']:
    if file.exists():
        for r in read(file):
            assert r['id'] not in catalog
            catalog[r['id']]=r
        break
summ={}
for x in data('city-summary'):
    assert x['id'] not in summ
    summ[x['id']]=x
if not catalog:
    catalog={i:{'id':i,'ru':obs['ru'],'zone':obs['zone']} for (i,p),obs in ui['58'].items() if p=='day'}
    origin='Реестр по наблюдениям 58'
else:origin='Каталог городов'
assert catalog,'Missing city catalog and observations'
ids=set(catalog)
def city(i):return catalog[i].get('ru') or catalog[i].get('city') or i
def ranked(i):return (0 if i=='grozny' else 1 if i=='moscow' else 2,city(i).lower().replace('ё','е'),i)
ordered=sorted(ids,key=ranked)
def rank(r):return ranked(r['id']),r['date']
def identity(i):return [city(i),i]
def bundled(folder):
    out={}
    for path in sorted(folder.glob('*.tsv')):
        if not re.fullmatch(r'(?:regional|published|second)(?:-\d{4})?\.tsv',path.name):continue
        with path.open(encoding='utf-8-sig') as file:
            for line in file:
                x=line.strip().split('\t')
                if len(x)!=8 or x[0] not in ids or x[1] not in scope:continue
                k=x[0],x[1]
                if k in out:assert out[k]==x[2:],(k,path)
                out[k]=x[2:]
    return out
assets=bundled(o.assets)
alternate=bundled(o.assets/'alternatives')
active=coll.defaultdict(set)
controls={}
issues={}
totals=coll.defaultdict(coll.Counter)
pubdates=coll.defaultdict(set)
metadata=coll.defaultdict(dict)
bad=coll.defaultdict(list)
external_days=coll.defaultdict(set)
days_noted=coll.defaultdict(set)
def validate_row(r):
    i,d=r['id'],r['date']
    a,b,c=vec(r,'before_'),vec(r,'after_'),vec(r,'ref_')
    for actual,prefix in ((a,'delta57_'),(b,'delta58_')):
        dif=delta(actual,c)
        if prefix+'fajr' in r:
            assert all(not x or int(x)==t for x,t in zip(vec(r,prefix),dif)),(i,d,prefix)
    assert i in ids and d not in active[i],(i,d)
    active[i].add(d)
    if d in days:controls[i,d]=r
    p=totals[i]
    p['days']+=1
    if all(b):p['six']+=1
    if all(c):p['verified']+=1
    if all(a) and all(b) and a!=b:p['changed']+=1
    if published(r.get('after_source')):
        p['pub']+=1
        pubdates[i].add(d)
        if all(c) and b!=c:p['mismatch']+=1
    else:
        p['calc']+=1
        if all(c) and all(b):
            diff58=max(map(abs,delta(b,c)))
            p['exact' if diff58==0 else 'one' if diff58<=1 else 'several']+=1
            p['model_max']=max(p['model_max'],diff58)
    if kind(r) in ['Архивная копия','Таблица без года']:p['uncertain']+=1
    if r.get('polar','').lower() in ('true','1','да'):p['polar']+=1
    if r.get('notes'):
        p['review']+=1
        issues[i,d]=r
    if d==today:metadata[i].update(r)
joined_all=(joined/'all-days.csv').is_file()
joined_some=(joined/'date-control.csv').is_file()
has_data=joined_all or joined_some
if has_data:
    for r in data('all-days' if joined_all else 'date-control'):validate_row(r)
else:
    for i in ordered:
        for stamp,d in [('day',today),('tomorrow',days[1])]:
            r57=ui['57'].get((i,stamp),{})
            r58=ui['58'].get((i,stamp),{})
            c=assets.get((i,d),[]) if published(r58.get('source')) else []
            row={'id':i,'date':d,'before_source':r57.get('source'),'after_source':r58.get('source'),
                 'reference_type':'Встроенная таблица' if c else 'Нет эталона',
                 'reference_source':'Файл из сборки 58' if c else None,
                 **events('before_',vec(r57,'')),**events('after_',vec(r58,'')),**events('ref_',c)}
            validate_row(row)
            if vec(r57,'')!=vec(r58,''):issues[i,d]=row|{'reason':'Изменились часы между сборками'}
for r in data('deviations'):
    k=r['id'],r['date']
    if k[0] not in ids:continue
    q=totals[k[0]]
    q['deviations']+=1
    reason=r.get('reason') or ''
    if 'до изменения' in reason:q['old']+=1
    if 'исправлена строка' in reason:q['corrected']+=1
    if 'отклонена' in r.get('notes',''):q['excluded']+=1
    if r.get('notes') or 'исправлена строка' in reason or 'до изменения' in reason or 'отклонение от таблицы' in reason:
        issues[k]=issues.get(k,{})|r
if not joined_all:
    for i in ordered:
        if i not in summ:continue
        a=summ[i]
        for k,f in {'days':'full_days','pub':'published','calc':'calculated','review':'days_to_review','changed':'changed_days','polar':'polar','uncertain':'uncertain','mismatch':'source_errors','exact':'model_exact','model_max':'model_abs_max'}.items():
            if a.get(f):totals[i][k]=int(a[f])
        if a.get('model_exact') and a.get('calculated') and iv(a.get('model_abs_max')) in (0,1):
            totals[i]['one']=int(a['calculated'])-int(a['model_exact'])
if joined_all and summ:
    checks={'days':'full_days','pub':'published','calc':'calculated','changed':'changed_days','exact':'model_exact','mismatch':'source_errors'}
    for i in ids&set(summ):
        for k,f in checks.items():
            if summ[i].get(f) and (k!='exact' or totals[i]['verified']==totals[i]['days']):
                assert int(summ[i][f])==totals[i][k],(i,f,summ[i][f],totals[i][k])
def datebounds(i):
    a=summ.get(i,{})
    return datestr(a.get('first_date') or min(pubdates[i],default=None)),datestr(a.get('last_date') or max(pubdates[i],default=None))
def note(r):
    s=r.get('notes') or ''
    for a,b in zip(fields,labels):s=s.replace(a+' ',b+' ')
    for a,b in {'РБ • контроль Солнца ':'Сверить с издателем. ','geographic_check':'Положение Солнца для координат города','fajr_gap_under_85':'От Фаджра до восхода менее 85 мин','fajr_check':'Время Фаджра','asr_check':'Время Асра'}.items():s=s.replace(a,b)
    return clean(s.replace('|','. ')).replace(' . ','. ')
def ref_url(r):
    if r.get('url'):return r['url']
    if not published(r.get('after_source')):return None
    if r['id'] in ('grozny','gudermes') and r.get('date','').startswith('2026'):
        return 'https://zori-islama.com/wp-content/uploads/2026/01/islam-1-2026aaa.pdf#page=4'
    return summ.get(r['id'],{}).get('link')
def listed(i):
    return summ.get(i,{}).get('link') or ref_url(metadata[i]|{'id':i})
def caution(i):
    a=summ.get(i,{})
    if not has_data:
        if i=='moscow':return 'Основной экран без сети показывает расчёт. Таблица ЦДУМ доступна по отдельному выбору.'
        if i=='grozny':return 'Для публикации на 2026 год используется календарь ДУМ ЧР. На 19 декабря Зухр в 12:30.'
        return 'Проверены показания интерфейса. Независимый эталон не включён в эту выборку.'
    if a.get('notes'):return clean(a['notes']).replace('проверить даты в deviations.csv','уточнить строки у издателя')
    if totals[i]['review']:return 'Проверить даты на листе «Спорные даты».'
    if totals[i]['uncertain']:return 'Уточнить дату издания календаря.'
    if totals[i]['calc']:return 'Для дат без таблицы используется расчёт. Нужна местная публикация для независимой сверки.'
    return 'Замечаний по загруженным строкам нет.'

altcounts=coll.Counter()
services=coll.defaultdict(set)
comparisons=[]
for sn,name,pref in [('external','Сервис','external_raw_'),('supplementary','Сервис','external_'),('other-publishers','Другая публикация','publisher_'),('alternatives','Другая таблица','ref_')]:
    for r in data(sn):
        i,d=r['id'],r['date']
        if i not in ids:continue
        origin_name=r.get('service') or r.get('source') or ''
        if sn=='alternatives':altcounts[i]+=1
        if name=='Сервис':
            services[i,d].add(origin_name)
            external_days[i,origin_name].add(d)
        if d!=today:continue
        y=vec(r,pref)
        app=vec(r,'second_') if sn=='alternatives' else vec(r,'after_' if sn!='other-publishers' else 'v58_')
        if not any(app):app=vec(controls.get((i,d),{}),'after_')
        delta58=delta(app,y)
        asr=r.get('asr') or r.get('madhab') or ''
        method=r.get('method')
        if asr.lower()=='standard':asr='Стандартный'
        if asr.lower()=='hanafi':asr='Ханафитский'
        mark=(r.get('review') or r.get('status') or '').strip()
        annotation={'LIVE_DUMRF_HTTP_DATE':'Дата взята из заголовка ответа ДУМ РФ. Основной экран работал без сети.',
            'EXCLUDED_UNORDERED':'ЦДУМ. Порядок событий нарушен. На основном экране показан расчёт.',
            'проверить порядок':'Сервис указывает Магриб раньше Асра. Сверить порядок событий.',
            'часть событий отсутствует':'Сервис вернул часть событий. Разница для остальных отсутствует.'}.get(mark,mark)
        tag='Посредник' if 'посредник' in (origin_name+mark).lower() else name
        if sn=='alternatives':annotation='Сопоставлена другая таблица, которую выбирают вручную, с публикацией того же издателя.'
        if origin_name=='PrayCalc':annotation='Для сравнения исходные значения округлены до ближайшей минуты.'
        comparisons.append(identity(i)+[clean(origin_name),tag,text(y),text(app),*delta58,annotation,r.get('url'),method,asr,datestr(d),r.get('retrieved_utc') or r.get('retrieved')])
if not altcounts:
    for (i,d),vals in alternate.items():
        altcounts[i]+=1
        if d==today:
            a='ЦДУМ России' if i in ('kazan','moscow') else 'East London Mosque, Mithl 2' if i=='london' else 'Встроенное расписание'
            comparisons.append(identity(i)+[a,'Встроенная альтернатива',text(vals),None,*([None]*6),'Эти значения извлечены из сборки. Независимая сверка не приложена.',None,None,None,datestr(d),None])
comparisons.sort(key=lambda r:(ranked(r[1]),r[3]=='Сервис',r[2]))
def coverage(i):
    p=totals[i]
    if i=='moscow':return 'Только онлайн'
    if not p['pub']:return 'Без таблицы' if has_data else 'Расчёт'
    if not has_data:return 'Расписание'
    if p['pub']==len(scope):return 'Все даты'
    return 'Часть дат'
def status(value):return 'Да' if value else 'Нет'
def value(i,key):return summ.get(i,{}).get(key) or metadata[i].get(key)
def services_n(i,d):
    v=iv(summ.get(i,{}).get('service_count_'+d[-2:]+'_12'))
    return v if v is not None else (len(services[i,d]) if services else None)
ui_counts={}
ui_rows=[]
checks=[]
def sets(label,items,note,dup=0,partial=None):
    seen=set(items)
    missing=ids-seen
    extra=seen-ids
    checks.append([label,len(seen),len(missing),len(extra),dup,partial,', '.join(sorted(missing)) or None,', '.join(sorted(extra)) or None,note])
sets(origin,ids,'Список ID для сверки')
if summ:sets('Сводка по городам',summ,'Одна запись на ID')
sets('Расписание за выбранные даты',active,'Один ключ на город и дату',0,sum(len((scope if joined_all else set(days if joined_some else days[:2]))-d) for d in active.values()))
sets('Контрольные даты',(k[0] for k in controls),'Для каждого города нужно '+str(len(days if has_data else days[:2]))+' контрольных дат',0,len(ids)*len(days if has_data else days[:2])-len(controls))
for v in runs:
    raw=any(x.get('raw') for x in ui[v].values())
    sets('Эмулятор '+v,(k[0] for k in ui[v]),'Три этапа на город',0,len(ids)*3-len(ui[v]))
    for i in ordered:
        c=coll.Counter()
        for phase,name in [('day','Открытие'),('reopen','Перезапуск'),('tomorrow','Следующий день')]:
            obs=ui[v].get((i,phase))
            if not obs:continue
            displayed=vec(obs,'')
            expect=vec(obs,'_unused')
            if not raw:expect=[obs.get(j+'_jvm') for j in fields]
            elif has_data:expect=vec(controls.get((i,obs['date']),{}),'before_' if v=='57' else 'after_')
            elif phase=='reopen':expect=vec(ui[v].get((i,'day'),{}),'')
            compare_to='Движок '+v if not raw or has_data else 'До перезапуска' if phase=='reopen' else 'Без сверки'
            if not all(expect):compare_to='Без сверки'
            correct=sum(1 for a,b in zip(displayed,expect) if a and a==b)
            if not raw and (i,obs['date']) in controls and has_data:
                vec2=vec(controls[i,obs['date']],'before_' if v=='57' else 'after_')
                if all(vec2) and vec2!=displayed:bad[i].append('Интерфейс '+v+' и данные по дате различаются.')
            c['phases']+=1
            c['times']+=sum(bool(t) for t in displayed)
            if compare_to.startswith('Движок'):
                c['match']+=correct
                c['tested']+=6
            c['widget']+=int(obs.get('widget_six')=='ok')
            c['alarm']+=int(obs.get('alarm_minute')=='ok')
            c['next']+=int((obs.get('next_matches_display') if raw else obs.get('next_matches_jvm'))=='ok')
            if phase=='reopen':
                c['restore']+=int(obs.get('persisted') if raw else (obs.get('new_process')==obs.get('city_persisted')==obs.get('source_persisted')=='ok'))
            if phase=='day':
                c['change']+=int(obs.get('switched') if raw else obs.get('source_switched')=='ok')
                c['search']+=int((obs['search'] and obs['selected']) if raw else obs.get('selected_id')==obs.get('search_by_name')=='ok')
            schedule=obs.get('schedule')
            if not schedule and obs.get('alarm_epoch'):
                schedule=dt.datetime.fromtimestamp(int(obs['alarm_epoch'])/1000,ZoneInfo(obs['zone'])).strftime('%H:%M')
            ui_rows.append(identity(i)+[v,name,datestr(obs['date']),text(displayed),text(expect),correct if all(expect) else None,compare_to,
                obs.get('next_prayer'),schedule,status(obs.get('alarm_minute')=='ok') if phase!='reopen' else None,
                status(obs.get('widget_six')=='ok') if phase!='reopen' else None,status(c['restore']) if phase=='reopen' else None,
                status(c['change']) if phase=='day' else None,status(c['search']) if phase=='day' else None,
                obs.get('source'),urlroot+runs[v]])
        ui_counts[v,i]=c
if services:sets('Сервисы 19 декабря',[i for i in ids if services[i,today]],'Здесь считаются и неполные ответы. Для оценки покрытия важен состав событий.',None,sum(1 for i in ids if len(services[i,today])<2))
j=joined/'id-coverage.json'
if j.exists():
    orig=json.loads(j.read_text(encoding='utf-8-sig'))
    for k,t in [('baseline','Движок 57'),('engine','Движок 58'),('external','Внешние сверки за весь период')]:
        if isinstance(orig.get(k),dict):
            row=orig[k]
            checks.append([t,row.get('unique_ids'),len(row.get('missing',[])),len(row.get('extra',[])),None,None,
                ', '.join(row.get('missing',[])),', '.join(row.get('extra',[])),'Результат из id-coverage.json'])
elif joined_all:
    for nm in ['before_','after_']:
        sets('Сборка '+('57' if nm=='before_' else '58'),{i for (i,d),r in controls.items() if all(vec(r,nm))},'Наличие всех шести времён в контрольном срезе')
ui_rows.sort(key=lambda r:(ranked(r[1]),{'Открытие':0,'Перезапуск':1,'Следующий день':2}[r[3]],r[2]))
def control_row(r):
    a,b,c=[vec(r,k+'_') for k in ('before','after','ref')]
    return identity(r['id'])+[datestr(r['date']),kind(r),text(a),text(b),text(c),*delta(b,c),*delta(a,c),
             source(r.get('before_source')),source(r.get('after_source')),clean(r.get('reference_source')),r.get('utc'),ref_url(r)]
def issue_row(r):
    i=r['id']
    details=note(r)
    why=clean(r.get('reason') or 'Уточнить у издателя')
    explanation=details or why
    href=ref_url(r)
    if 'исправлена строка' in why:why='Исправлена строка';explanation='Вместо данных Assolat в сборке 58 используется календарь ДУМ ЧР на 2026 год.'
    elif 'до изменения' in why:explanation=why;why='Полярная оценка'
    elif 'отклонена' in details:why='Строка отклонена';href=listed(i)
    elif 'скачок' in details:why='Скачок в таблице'
    elif 'издателем' in details:why='Сверка с Солнцем'
    a,b,c=[vec(r,k+'_') for k in ('before','after','ref')]
    return identity(i)+[datestr(r['date']),why,explanation,text(a),text(b),text(c),diffs(delta(b,c)),diffs(delta(a,c)),kind(r),href]
rows=[]
reasons=[]
methods=[]
for i in ordered:
    z=metadata[i]
    a,b,c=[vec(z,k+'_') for k in ('before','after','ref')]
    p=totals[i]
    v57=ui_counts['57',i];v58=ui_counts['58',i]
    comments=' '.join(bad.get(i,[])+[caution(i)])
    name=value(i,'scheduled_provider') or source(z.get('after_source'))
    link=listed(i)
    rows.append(identity(i)+[coverage(i),source(z.get('after_source')),text(b),text(a),text(c),diffs(delta(b,c)),kind(z),comments,
        p['days'],p['pub'],p['calc'],p['uncertain'] if has_data else None,p['review'] if has_data else None,p['polar'] if has_data else None,
        p['changed'],*datebounds(i),value(i,'retrieval'),v57['phases'],v58['phases'],services_n(i,today),link])
    reasons.append(identity(i)+[coverage(i),comments,p['review'] if has_data else None,p['uncertain'] if has_data else None,p['mismatch'] if p['pub'] else None,
       p['excluded'] if p['deviations'] else None,p['polar'] if has_data else None,p['old'] if p['deviations'] else None,p['corrected'] if p['deviations'] else None,
       p['one'] if has_data and p['calc'] else None,p['changed'],p['deviations'] if p['deviations'] else None,link])
    methods.append(identity(i)+[catalog[i].get('zone'),name,value(i,'retrieval'),clean(value(i,'method')),value(i,'madhab'),value(i,'fajr_angle'),value(i,'isha_angle'),
        value(i,'isha_minutes'),value(i,'lat'),value(i,'lon'),value(i,'country'),value(i,'region'),*datebounds(i),
        *(services_n(i,d) for d in ['2026-12-18',today,days[1]]),', '.join(sorted(services.get((i,today),[]))) or clean(value(i,'services_on_control_date')),
        altcounts[i] or iv(value(i,'alternate')),value(i,'verified_msk'),link])
controls_out=[control_row(r) for r in sorted(controls.values(),key=rank)]
issues_out=[issue_row(r) for r in sorted(issues.values(),key=rank)]
counts=sum(totals.values(),coll.Counter())
def u(v,k):return sum(ui_counts[v,i][k] for i in ids)
def totals_ui(v):
    return [v,u(v,'phases'),u(v,'times'),u(v,'match') if u(v,'tested') else None,u(v,'next'),u(v,'widget'),u(v,'alarm'),u(v,'restore'),u(v,'change'),u(v,'search'),urlroot+runs[v]]
ui_summary=[totals_ui(v) for v in runs]
stat=[['Города',len(ids)],['Пары города и даты',counts['days']],['По таблице',counts['pub']],['Расчёт на устройстве',counts['calc']]]
details=[['Все шесть значений можно сопоставить с эталоном',counts['verified']],['Без основной таблицы за проверенный срок, включая Москву',sum(not totals[i]['pub'] for i in ids)],['Даты с изменением хотя бы одного события',counts['changed']]]
if has_data:
    details.extend([['Отличия от таблицы издателя',counts['mismatch']],['Совпадают с моделью по шести событиям',counts['exact']],
      ['Отличаются от модели на одну минуту',counts['one']],['Отличаются от модели более чем на минуту',counts['several']],
      ['Расчёт без независимого эталона',counts['calc']-counts['exact']-counts['one']-counts['several']],
      ['Даты без явного года или из архива',counts['uncertain']],['Уточнить у издателя',counts['review']],
      ['Полярные даты',counts['polar']],['Альтернативные строки отдельно',sum(altcounts.values())]])
if services:details.append(['Городов с двумя и более сервисами на 19 декабря',sum(len(services.get((i,today),[]))>=2 for i in ids)])
if not has_data:
    details.extend([['Встроенные строки за весь доступный срок, вне выборки интерфейса',len(assets)],['Другие встроенные строки по выбору пользователя',len(alternate)]])
if o.strict:
    assert len(ids)==146 and len(ui_rows)==876
    for v in runs:
        assert u(v,'phases')==438 and u(v,'times')==2628,(v,ui_summary)
        assert u(v,'widget')==292 and u(v,'alarm')==292,(v,ui_summary)
        assert u(v,'restore')==u(v,'change')==u(v,'search')==146,(v,ui_summary)
    assert rows[0][4]=='06:03 07:23 12:30 14:23 16:26 17:55',rows[0]
    assert rows[1][4]=='06:50 08:56 12:27 13:44 15:57 17:56',rows[1]
    if joined_all:assert all(active[i]==scope for i in ids)

views=[]
def view(title,summary,headers,rows,filters=None,times=None):
    for r in rows:
        assert len(r)==len(headers),(title,len(headers),r)
    views.append(dict(title=title,note=summary,headers=headers,rows=rows,filters=filters or [],times=times or []))
columns=['Город','ID']
time_note='Часы идут в порядке событий дня. Плюс означает более позднее время в приложении.'
view('Итоги','На эмуляторах Android 15 проверены открытие, перезапуск и переход на 20 декабря. План сигнала отражает выбранную минуту. Его доставку проверяют отдельно.',
    ['Сборка','Этапы','Времена на главной','Совпали с движком','Следующий намаз','Виджет','План сигнала','Перезапуск','Смена источника','Поиск','Прогон'],ui_summary)
view('Все города','Одна строка на ID. Время указано для 19 декабря 2026 года по часовому поясу города. Нажмите строку, чтобы сравнить часы по отдельности.',
    columns+['Таблица','Источник 58','Сборка 58','Сборка 57','Эталон','Разница 58, мин','Вид эталона','Что проверить','Даты','По таблице','Расчёт','Датировка','Уточнить','Полярные даты','Изменены часы','Первая дата таблицы','Последняя дата таблицы','Получение','Этапы 57','Этапы 58','Сервисы 19.12','Ссылка'],rows,[2,8],[5,4,6])
view('Сверка по датам','Каждая сборка сравнивается с одним эталоном. '+time_note,
    columns+['Дата','Вид эталона','Сборка 57','Сборка 58','Эталон']+[t+' 58, мин' for t in labels]+[t+' 57, мин' for t in labels]+['Источник 57','Источник 58','Основа эталона','UTC','Ссылка'],controls_out,[2,3],[4,5,6])
view('Отклонения','Числа обозначают даты. Уточнения у издателя могут пересекаться. Скачок внутри самой публикации и ошибка при её переносе учитываются отдельно.',
    columns+['Таблица','Что проверить','Уточнить','Датировка','Ошибки переноса','Отклонены строки','Полярные даты','Ранее более 1 мин','Исправлено','В пределах 1 мин','Изменены часы','В deviations.csv','Ссылка'],reasons,[2])
view('Спорные даты','Здесь показаны изменения интерфейса между сборками.' if not has_data else 'Здесь собраны вопросы к издателям, исправленные строки и прежние полярные расхождения. Три времени в пояснении относятся к соседним дням.',
    columns+['Дата','Причина','Пояснение','Сборка 57','Сборка 58','Эталон','Разница 58, мин','Разница 57, мин','Вид эталона','Ссылка'],issues_out,[3,10],[5,6,7])
view('Внешняя сверка','19 декабря 2026 года. В строках с другой таблицей проверена выбранная вручную альтернатива. Методы сервисов могут отличаться.' if any(r[3] in ['Сервис','Другая публикация','Посредник'] for r in comparisons) else 'Ответов внешних сервисов в этом наборе нет. Доступны встроенные альтернативы на 19 декабря 2026 года.',
    columns+['Источник','Роль','Внешнее время','Сборка 58']+[t+', мин' for t in labels]+['Пояснение','Ссылка','Метод или подпись','Аср','Дата','Получено'],comparisons,[3,2],[4,5])
view('Методы и охват','При наличии таблицы используются часы издателя. Параметры расчёта применяются для дат без таблицы. Границы выборки не гарантируют непрерывности.',
    columns+['Часовой пояс','Издатель или расчёт','Получение','Метод','Аср','Фаджр, °','Иша, °','Иша, мин','Широта','Долгота','Страна','Регион','Первая дата','Последняя дата','Сервисы 18.12','Сервисы 19.12','Сервисы 20.12','Названия сервисов','Другие таблицы, дней','Проверено','Ссылка'],methods,[5,6])
view('Эмулятор','Поиск по названию, смена источника и повторное открытие проверялись без сети. Прочерк означает отсутствие проверки на этом этапе.',
    columns+['Сборка','Этап','Дата','Главная','Контроль','Совпадения из 6','Основа сверки','Следующий намаз','План сигнала','Минута верна','Виджет','Сохранение','Смена источника','Поиск','Источник на экране','Прогон'],ui_rows,[2,3],[5,6])
view('Проверка ID','Каталог служит базой сравнения. Проверяются пропуски и лишние ID в обе стороны. Ключи состоят из ID и даты или ID и этапа.',
    ['Набор','Уникальные ID','Пропуски','Лишние ID','Дубли ключа','Неполные записи','Кого нет','Кто лишний','Пояснение'],checks)
cards=[]
if has_data:
    cards.append('Для дат без таблицы контроль по модели показывает, как реализован расчёт. Местное расписание требует отдельного подтверждения.')
    if counts['uncertain']:cards.append('Для части публикаций нужно подтвердить год издания или сверить архивную копию. Подробности есть на листе «Отклонения».')
    if counts['review']:cards.append('Замечания к строкам издателя перечислены на листе «Спорные даты». Полный ежедневный набор хранится в all-days.csv.')
    if services:cards.append('Внешние сервисы считаются и при неполном ответе. Для полярных дат важен состав событий.')
else:
    cards.append('В этой версии отчёта показаны фактические данные двух прогонов. Контроль по встроенным файлам доступен только для дат с таблицей. Внешней сверки расчёта здесь нет.')
if not u('58','tested'):cards.append('План сигнала и виджет сопоставлены с часами на главной. Для независимого сравнения с движком нужны таблицы соответствующего прогона.')
if any(bad.values()):cards.append('Есть отличия между показаниями интерфейса и сводными данными. Города перечислены на листе «Отклонения».')
if joined_all and all(active[i]==scope for i in ids):
    period='2026 и 2027 годы, а также 28 и 29 февраля и 1 марта 2028 года'
elif has_data:period='Доступные даты с '+str(datestr(min(d for vals in active.values() for d in vals)))+' по '+str(datestr(max(d for vals in active.values() for d in vals)))
else:period='19 и 20 декабря 2026 года'
payload={'views':views,'stats':stat,'details':details,'period':period,'notes':cards,'labels':labels}
template=Path(__file__).with_name('report.html').read_text(encoding='utf-8')
packed=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
assert template.count('@@PAYLOAD@@')==1
o.output.parent.mkdir(exist_ok=True,parents=True)
o.output.write_text(template.replace('@@PAYLOAD@@',packed),encoding='utf-8')
print(json.dumps({'views':[[v['title'],len(v['rows'])] for v in views],'stats':stat,'details':details,'ui':ui_summary,'bytes':o.output.stat().st_size},ensure_ascii=False))
