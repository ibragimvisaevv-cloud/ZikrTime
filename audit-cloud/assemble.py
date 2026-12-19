"""Reproducible, fail-closed join of per-date observations, source copies, independent model and UI."""
from pathlib import Path
import csv, json, os, re, sys, collections as C, datetime as dt, itertools as it
work=Path.cwd()
root=work/"audit-dec/results/cities"
root.mkdir(parents=True,exist_ok=True)
os.chdir(root.parent)
version=sys.argv[1] if len(sys.argv)>1 else '58'
inp=root/version
out=root/'joined'
out.mkdir(exist_ok=True)
def rows(path):
 with open(path,encoding='utf-8-sig',newline='') as f: yield from csv.DictReader(f)
def unique(seq,key):
 r={}
 for x in seq:
  k=key(x)
  if k in r:raise ValueError(('duplicate',k))
  r[k]=x
 return r
def idx(seq):return unique(seq,lambda x:x['id'])
def key(x):return (x['id'],x['date'])
def writer(fn,fields):
 fp=(out/fn).open('w',encoding='utf-8-sig',newline='')
 openfiles.append(fp); w=csv.writer(fp); w.writerow(fields);return w.writerow
openfiles=[]

import shutil, math, solar
from zoneinfo import ZoneInfo
core=work/'core'
src=work/'src'
cat=idx(rows(core/'58/catalog.csv'))
base=idx(rows(core/'57/catalog.csv'))
run=idx(rows(core/'58/runtime.csv'))
assert len(cat)==len(base)==len(run)==146 and set(cat)==set(base)==set(run)
assets=work/'app/src/main/assets'
for v,n,ref in [('57','city-ui','50533937637'),('58','city-ui-58','50544524691')]:
 dest=Path(n)/'runs'/ref
 dest.mkdir(parents=True,exist_ok=True)
 shutil.copy2(core/v/'catalog.csv',Path(n)/'catalog.csv')
 for f in ('comparison.csv','comparison.json','UI.csv'):shutil.copy2(core/v/f,dest/f)
assert not json.loads((core/'differences.json').read_text())
pub={}; alt={}; side=C.defaultdict(list); odd=C.defaultdict(list)
fields='fajr sunrise dhuhr asr maghrib isha'.split()
dates=[(dt.date(2026,1,1)+dt.timedelta(days=i)).isoformat() for i in range(730)]+['2028-02-28','2028-02-29','2028-03-01']
controls=['2026-12-19','2026-12-20','2026-12-31','2027-01-01','2027-12-31','2028-02-29']
def times(v,p=''):return [v[p+e] for e in fields]
def mins(s):
 h,m,*t=map(int,s.split(':'));return h*60+m+int(t and t[0]>=30 or 0)
def delta(s,t):return (mins(s)-mins(t)+720)%1440-720
def dif(a,b):return [delta(x,y) if x and y else '' for x,y in zip(a,b)]
def put(v,kind,dct=pub):
 k=key(v)
 assert k[0] in cat and k[1] in dates,k
 assert k not in dct,k
 for t in times(v):assert re.match(r'\d{1,2}:\d\d$',t),(k,t)
 v=dict(v,kind=kind)
 dct[k]=v

def tsv(folder):
 out={}
 for f in sorted(folder.glob('*.tsv')):
  for line in f.read_text('utf-8-sig').splitlines():
   cols=line.split('\t')
   if len(cols)!=8 or cols[0] not in cat or cols[1] not in dates:continue
   k=tuple(cols[:2])
   assert k not in out or out[k][0]==cols[2:],(f,k)
   out[k]=(cols[2:],f.name)
 return out
bundled=tsv(assets/'prayer')
second=tsv(assets/'prayer/alternatives')
assert len(second)==1460
reparsed={}; independently=0; raw_mismatch=[]
for file in [(work/'original/publishers.csv')]:
 for v in rows(file):
  if not {'id','date','source','edition',*fields}<=set(v):break
  k=key(v)
  if k[0] not in cat or k[1] not in dates:continue
  if v['edition'] not in ('main','alt'):
   if all(times(v)):side[k].append(v)
   continue
  ext=(v['edition'],k)
  assert ext not in reparsed or times(v)==times(reparsed[ext]),(ext,file)
  reparsed[ext]=v
publish=writer('publication-check.csv',['id','date','edition','source','url','copy','recovered','original','status']+fields+['raw_'+z for z in fields])
solarout=writer('sun-check.csv',['id','date','source','sunrise','sunrise_model','delta_sunrise','maghrib','sunset_model','delta_maghrib','fajr_to_sunrise','reason'])
uncertain={'derbent','khasavyurt','makhachkala'}
annual=C.defaultdict(dict)
history=C.Counter()
for r in rows(core/'58/daily.csv'):
 k=key(r);i,d=k
 if r['source']=='CALC':continue
 rr,file=bundled[k]
 assert times(r)==rr,(r,rr)
 again=reparsed.get(('main',k))
 v=dict(r)
 v['kind']='публикация • архив первой проверки'
 if i in uncertain:v['kind']='календарная позиция без года'
 if i=='saratov' and d[:7]=='2026-11':v['kind']='поисковая копия'
 if i in ('grozny','gudermes'):v['kind']='ДУМ ЧР • печатное издание № 1 (593), с. 4'
 if i in ('khujand','kulob'):v['kind']='таблица со сдвигом издателя'
 mode='совпадение по порядку, без года' if i in uncertain else 'архив, не извлечено повторно'
 history['matched_copy']+=1
 if again:
  if times(again)!=rr:
   raw_mismatch.append([i,d,times(again),rr]);mode='повторное извлечение отличается'
  else:
   mode='повторно извлечено • совпало';independently+=1
   if i not in uncertain and 'копия' not in v['kind'] and 'печатное' not in v['kind']:v['kind']='извлечено повторно из снимка'
  for field in fields:v[field]=again[field]
  if again.get('url','').startswith('https://'):v['url']=again['url']
 history[mode]+=1
 publish([i,d,'main',r['source'],v['url'],file,bool(again),again.get('file','') if again else '',mode]+rr+(times(again) if again else ['']*6))
 put(v,v['kind'])
 annual[i][dt.date.fromisoformat(d)]=rr
 # Compare only sunrise and sunset to astronomy. Do not rank schools by solar proximity.
 calculated=solar.check(dict(r,source='CALC'),True)
 sim=calculated[2:8]
 da=delta(rr[1],sim[1]);db=delta(rr[4],sim[4])
 gap=(mins(rr[1])-mins(rr[0]))%1440
 warning=[]
 if 'широта оценки' not in calculated[-1]:
  if abs(da)>=15:warning.append(f'восход {da:+d} мин от модели')
  if abs(db)>=15:warning.append(f'закат {db:+d} мин от модели')
  if gap<30:warning.append(f'Фаджр за {gap} мин до восхода')
  if 'Башкортостан' in r['source'] and gap<85:warning.append('РБ • до восхода менее 85 мин, уточнить правила')
 if warning:odd[k].append(' / '.join(warning))
 solarout([i,d,r['source'],rr[1],sim[1],da,rr[4],sim[4],db,gap,' / '.join(warning)])
print('PUBLICATION',history,len(reparsed))
assert independently==39771 and len(reparsed)==41231 and len(pub)==40896 and not raw_mismatch,raw_mismatch[:5]
for i,table in annual.items():
 for d,center in sorted(table.items()):
  prev=table.get(d-dt.timedelta(days=1));nxt=table.get(d+dt.timedelta(days=1))
  if not prev or not nxt:continue
  for index,(u,v,w) in enumerate(zip(prev,center,nxt)):
   if abs(delta(u,w))<=6 and min(abs(delta(u,v)),abs(delta(w,v)))>=7:
    odd[i,d.isoformat()].append(fields[index]+' '+u+' → '+v+' → '+w+' • разовый скачок в самой публикации')
for (i,d),v in reparsed.items():
 if i=='main' and d not in pub:side[d].append(v)
for entry,m in list(bundled.items()):
 if entry not in pub:
  odd[entry].append('нет применимой строки для этой даты')
print('ARCHIVE',history,'reparsed',independently, 'reserved checks',len(odd),len({i for i,d in odd}))
def ui_load(path):
 if not path or not Path(path).exists():return {}
 return unique(rows(path),lambda x:(x['id'],x['phase']))
ui57=ui_load('city-ui/runs/50533937637/comparison.csv')
ui58=ui_load(sys.argv[2] if len(sys.argv)>2 else 'city-ui-58/runs/50544524691/comparison.csv')
def ui_status(d,i,day):
 v=d.get((i,day))
 if v:return v['status'] if not v['issues'] else v['status']+' '+v['issues']
 return 'нет прогона'
def ui_score(d,i):
 return sum(ui_status(d,i,phase)=='matched' for phase in ('day','reopen','tomorrow'))
def phasestatus(d,i):
 return ', '.join(ui_status(d,i,k) for k in ('day','reopen','tomorrow'))
pref=lambda suffix:[suffix+e for e in fields]
days_header=['id','city','date','zone','utc','before_source','after_source','method','madhab','reference_type','reference_source','url']+pref('before_')+pref('after_')+pref('ref_')+pref('delta57_')+pref('delta58_')+pref('shift58_')+['polar','notes','ui57','ui58']
save=writer('all-days.csv',days_header)
control=writer('date-control.csv',days_header)
dev=writer('deviations.csv',days_header+['reason'])
sideout=writer('other-publishers.csv',['id','date','source','url','status','v58_source']+pref('publisher_')+pref('v58_')+pref('delta_'))
byid=C.defaultdict(C.Counter)
cache={};mainurls={};day19={};pubdates=C.defaultdict(list);names={};srcs={}
counts=C.Counter()
diffpub=[]
mismatch=[]
for a,b,c,z in zip(rows(core/'57/daily.csv'),rows(core/'58/daily.csv'),rows(core/'58/refined.csv'),rows(core/'57/refined.csv'),strict=True):
 k=key(b)
 assert key(a)==k==key(c)==key(z) and k not in cache,k
 i,d=k; co=byid[i];co['days']+=1
 if co['days']>733 or dates[co['days']-1]!=d:raise ValueError((k,co['days']))
 assert b['zone']==cat[i]['zone'],k
 old=times(a); now=times(b); cache[k]=(old,now)
 m=b['source']=='CALC'
 r=pub.get(k)
 if not m:
  if not r:raise ValueError(('missing publication',k))
  rt=r['kind']; rn=r['source']; url=r['url']; ref=times(r)
  co['pub']+=1;pubdates[i].append(d)
  if ref!=now:diffpub.append((k,ref,now));co['mismatch']+=1
  if rt in ('календарная позиция без года','поисковая копия'):co['uncertain']+=1
  if i not in mainurls or d==controls[0]:mainurls[i]=url;names[i]=b['source'];srcs[i]=rt
 else:
  if r:raise ValueError(('published date not used',k))
  rt='модель • проверка реализации'
  rn='NOAA / Meeus • правила ZikrTime';url='https://gml.noaa.gov/grad/solcalc/calcdetails.html'
  ref=times(c,'model_')
  co['calc']+=1
  if b['polar']=='true':co['polar']+=1
 if not m and old!=now:co['changed_pub']+=1
 da=dif(old,ref); db=dif(now,ref)
 if m:
  assert max(map(abs,db))==int(c['max_abs_model']),(k,db)
  if any(db):co['calc_diff']+=1
 if any(da):co['baseline_diff']+=1
 if k in odd:co['flag']+=1
 if old!=now:co['changed']+=1
 notes=' | '.join(odd.get(k,[]));p={'2026-12-19':'day','2026-12-20':'tomorrow'}.get(d)
 line=[i,cat[i]['ru'],d,b['zone'],b['utc_offset_at_noon'],a['source'],b['source'],b['method'],b['madhab'],rt,rn,url]+old+now+ref+da+db+[b[e+'_shift'] for e in fields]+[b['polar'],notes,ui_status(ui57,i,p) if p else '',ui_status(ui58,i,p) if p else '']
 assert len(line)==len(days_header)
 save(line)
 if d in controls:control(line)
 if d==controls[0]:day19[i]=(old,now,ref,db,b['source'],rt)
 reasons=[]
 if any(db):reasons.append('разница с моделью' if m else 'отклонение от таблицы')
 if z.get('max_abs_model') and int(z['max_abs_model'])>1:reasons.append('до изменения расхождение с моделью до '+z['max_abs_model']+' мин')
 if k in odd:reasons.append('проверить первоисточник')
 if b['polar']=='true':reasons.append('полярная оценка')
 if not m and a['source']!='CALC' and old!=now:reasons.append('исправлена строка таблицы')
 if reasons:dev(line+[' | '.join(reasons)])
 for v in side.get(k,[]):
  sideout([i,d,v['source'],v.get('url',''),v.get('category','внешний ориентир'),b['source']]+times(v)+now+dif(now,times(v)))
print('days',len(cache),'publications',len(pub),'mismatch',len(diffpub),diffpub[:4],flush=True)

assert len(cache)==107018 and not diffpub and not mismatch
xalt=writer('alternatives.csv',['id','date','source','url','verified_by_engine']+pref('second_')+pref('ref_')+pref('delta_'))
for k,(rr,file) in sorted(second.items()):
 i,d=k
 altname='ЦДУМ России' if i!='london' else 'East London Mosque · Mithl 2'
 alturl={'kazan':'https://www.cdum.ru/time-namaz/Kazan/index.php','moscow':'https://www.cdum.ru/time-namaz/Moskva/index.php','london':'https://www.eastlondonmosque.org.uk/prayer-times'}[i]
 again=reparsed.get(('alt',k))
 v=times(again) if again else rr
 assert v==rr,(k,v,rr)
 status='повторно извлечено • совпало' if again else 'таблица первой проверки'
 byid[i]['alt']+=1
 if again:alturl=again.get('url') or alturl
 xalt([*k,altname,alturl,status]+rr+v+dif(rr,v))
 publish([i,d,'alt',altname,alturl,file,bool(again),again.get('file','') if again else '',status]+rr+(v if again else ['']*6))
ref=src/'50534241462/reference-responses'
shutil.copy2(ref/'requests.csv',out/'requests.csv')
req=unique(rows(ref/'requests.csv'),lambda z:z['request'])
external=writer('external.csv',['id','date','service','method','asr','timezone','retrieved_utc','url','request']+pref('external_raw_')+pref('before_')+pref('after_')+pref('delta57_')+pref('delta58_')+['delta_max','note'])
services=C.defaultdict(set); dates_ext=C.defaultdict(set); extcent=C.defaultdict(set); n=C.Counter(); partial=C.Counter()
for r in rows(ref/'times.csv'):
 k=key(r);i,d=k;s=r['service'];srv=req[r['request']]
 assert k in cache and cat[i]['zone']==r['zone'] and srv['id']==i, (k,r['zone'],cat[i]['zone'])
 k3=(i,d,s);n[k3]+=1
 assert n[k3]==1,k3
 raw=[r[f.title()] for f in fields]
 valid=all(re.match(r'^\d{1,2}:\d\d(?::\d\d)?$',x) for x in raw)
 old,now=cache[k];note='иной метод или календарь возможен'
 if valid:
  da=dif(old,raw);db=dif(now,raw);peak=max(map(abs,db));dates_ext[i,s].add(d);services[i].add(s)
  if d==controls[0]:extcent[i].add(s)
  if d in ('2026-12-18','2026-12-19','2026-12-20'):byid[i]['neighbors']+=1
 else:
  da=db=['']*6;peak='';note='неполный ответ, вне итогов';partial[s]+=1
 external([i,d,s,r['method'],r['asr'],r['zone'],srv['utc'],srv['url'],r['request']]+raw+old+now+da+db+[peak,note])

suppfile=writer('supplementary.csv',['id','date','service','method','madhab','timezone','retrieved','url']+pref('external_')+pref('before_')+pref('after_')+pref('delta57_')+pref('delta58_')+['valid_prayers','review','input'])
sem={}
def with_service(file,version):
 for r in rows(file):
  k=key(r); i,d=k
  if k not in cache:continue
  name=r['source'].replace('namazchas','Намаз час')
  q=i,d,name
  rr=times(r)
  if q in sem and rr==sem[q]:continue
  v='повтор, иные данные' if q in sem else ''
  sem[q]=rr
  nums=[x if re.match(r'^\d{1,2}:\d\d(?::\d\d)?$',x)else '' for x in rr]
  used=sum(bool(t) for t in nums)
  if not used:continue
  if used!=6:v+=' часть событий отсутствует'
  elif any(mins(nums[j])>=mins(nums[j+1]) for j in range(4)):v+=' проверить порядок'
  a,b=cache[k]
  suppfile([i,d,name,r.get('method')or r.get('method_description') or 'не установлен',r.get('madhab') or r.get('asr_method') or 'не установлено',cat[i]['zone'],r.get('retrieved_msk')or '19–20.12.2026 МСК',r.get('url')]+rr+a+b+dif(a,nums)+dif(b,nums)+[used,v,file])
  if d==controls[0]:allcent[i].add(name)
  if d in ('2026-12-18','2026-12-19','2026-12-20'):ext3[i,d].add(name)
  byid[i]['regional_references']+=1
allcent=C.defaultdict(set,{i:set(x)for i,x in extcent.items()})
ext3=C.defaultdict(set)
for i,s in dates_ext:
 for d in ('2026-12-18','2026-12-19','2026-12-20'):
  if d in dates_ext[i,s]:ext3[i,d].add(s)

additional=writer('sajda-dec.csv',['id','date','source','url']+fields)
for path in sorted((src/'50537031691').rglob('*.sajda.txt')):
 i=path.name.split('.')[0]
 lines=path.read_text().splitlines()
 if i not in cat:continue
 url=lines[0]
 for z in lines:
  m=re.search(r'декабр[яь]\s+(\d{1,2})\s*\|',z.lower())
  if not m:continue
  t=re.findall(r'(?<!\d)(\d\d?:\d\d)(?!\d)',z)
  if len(t)<6:continue
  additional([i,'2026-12-'+m[1].zfill(2),'Sajda',url]+[x.zfill(5) for x in t[:6]])
openfiles[-1].flush()
with_service(out/'sajda-dec.csv',version)
with_service(work/'audit-cloud/tawakkul.csv',version)
print('SAJDA',len(sem),'sample',next(iter(sem.items()),None))
print('missing-two',sorted(i for i in cat if len(allcent[i])<2))
print('missing-AlAdhan',sorted(i for i in cat if 'AlAdhan' not in services[i]))
groups={x['id']:x['names']['ru'] for x in json.loads((assets/'cities.json').read_text())['groups']}
summary=writer('city-summary.csv',('id city country region aliases lat lon zone method madhab fajr_angle isha_angle isha_minutes offsets adjustments scheduled_provider link retrieval first_date last_date published uncertain calculated full_days alternate valid_days polar model_exact model_abs_max changed_days days_to_review source_errors praycalc_days aladhan_days services_on_19_12 three_day_service_rows ui57_ok ui58_ok ui57_status ui58_status source19 before19 after19 reference19 delta19 check19 primary_status notes verified_msk additional_comparisons service_count_18_12 service_count_19_12 service_count_20_12 services_on_control_date').split())
catalog_ids=set(cat)
def coverage(v):
 a=set(v)
 return dict(unique_ids=len(a),missing=sorted(catalog_ids-a),extra=sorted(a-catalog_ids))
def uiresult(d):
 res=coverage(i for i,phase in d);res['rows']=len(d)
 res['missing_phases']={i:[s for s in ('day','reopen','tomorrow')if (i,s) not in d]for i in cat if any((i,s)not in d for s in('day','reopen','tomorrow'))}
 res['unmatched']=[(i,s,v['issues']) for (i,s),v in d.items() if v['status']!='matched']
 for col in ['status','source_switched','next_matches_jvm','alarm_minute','widget_six','city_persisted','new_process','source_persisted']:
  res[col]=C.Counter(r[col]for r in d.values())
 return res

stats={'catalog':coverage(cat),'baseline':coverage(base),'engine':coverage(run),'daily':coverage(byid),'external':coverage(services),'ui57':uiresult(ui57),'ui58':uiresult(ui58),'duplicate_id_checks':'Обнаружение повторения в каталоге, паре ID/дата или ID/фаза прерывает формирование.','duplicate_ids':[],'date_duplicates':[],'date_gaps':[], 'unresolved_primary':[], 'partial':[],'no_bundled':[],'review':[],'fewer_than_two':[]}
stats['check_totals']={'evaluated_dates':len(cache),'matched_local_table':len(pub),'reparsed_main':independently,'archive_modes':history,'calculated':len(cache)-len(pub),'alternate':len(second),'service_pairs':len(n),'supplementary_pairs':len(sem)}
for k in ('catalog','daily','baseline','engine','external','ui57','ui58'):
 assert stats[k]['unique_ids']==146 and not stats[k]['missing'] and not stats[k]['extra'],(k,stats[k])
for k in ('ui57','ui58'):assert not stats[k]['unmatched'],k
for i in cat:
 r=run[i];c=byid[i];f=cat[i];t=pubdates[i];loc=r['feed'] or ''
 assert c['days']==733
 if not loc:stats['unresolved_primary'].append(i)
 if not c['pub']:stats['no_bundled'].append(i)
 elif len(t)<733:stats['partial'].append(i)
 if c['flag']:stats['review'].append(i)
 if any(len(ext3[i,d])<2 for d in ('2026-12-18','2026-12-19','2026-12-20')):stats['fewer_than_two'].append(i)
 old,now,ref,db,srcname,kind=day19[i]
 notes=[]
 if c['flag']:notes.append('проверить даты в deviations.csv')
 if c['uncertain']:notes.append('часть строк без года или из архива')
 if i=='moscow':notes.append('Сайт ДУМ РФ, офлайн без кэша используется расчёт')
 if i=='grozny':notes.append('В 2026 г. печатный выпуск четко отделён от посредника')
 status='онлайн, нет годовой таблицы' if i=='moscow' else 'без первоисточника' if not loc else 'полный интервал' if c['pub']==733 else 'частичный интервал'
 summary([i,f['ru'],groups.get(r['region'],r['region']),r['region'],r['aliases'],r['lat'],r['lon'],r['zone'],r['method'],r['madhab'],r['fajr_angle'],r['isha_angle'],r['isha_minutes'],r['offsets'],'0,0,0,0,0,0',names.get(i,loc),mainurls.get(i,r['feed_url']),srcs.get(i,'онлайн' if loc else 'расчёт'),min(t,default=''),max(t,default=''),c['pub'],c['uncertain'],c['calc'],c['days'],c['alt'],c['days'],c['polar'],c['calc']-c['calc_diff'],int(c['calc_diff']>0),c['changed'],c['flag'],c['mismatch'],len(dates_ext[i,'PrayCalc']),len(dates_ext[i,'AlAdhan']),len(allcent[i]),c['neighbors'],ui_score(ui57,i),ui_score(ui58,i),phasestatus(ui57,i),phasestatus(ui58,i),srcname,' '.join(old),' '.join(now),' '.join(ref),' '.join(map(str,db)),kind,status,' | '.join(notes),'20.12.2026',c['regional_references'],*[len(ext3[i,dd]) for dd in ['2026-12-18','2026-12-19','2026-12-20']],', '.join(sorted(allcent[i]))])
for f in openfiles:f.close()
print('STATISTICS',{k:len(v) if isinstance(v,list) else v for k,v in stats.items() if isinstance(v,list) or k=='check_totals'})
print('TOTAL',sum(byid.values(),C.Counter()))
print('REVIEW',len(odd),len({i for i,d in odd}))
print('FIELDS',list(next(rows(out/'city-summary.csv')).keys())[-10:])
(out/'id-coverage.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
assert all(None not in row for row in rows(out/'city-summary.csv'))
