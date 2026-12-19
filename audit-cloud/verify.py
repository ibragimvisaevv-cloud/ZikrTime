from pathlib import Path
import csv, json, collections, re, hashlib, shutil
def rows(p):
    with open(p, encoding='utf-8-sig', newline='') as f: yield from csv.DictReader(f)
ios=next(Path('swift').rglob('ios-sweep.csv'))
pub=next(Path('swift').rglob('parity.csv'))
shutil.copy2(ios,'results/ios-sweep.csv')
shutil.copy2(pub,'results/ios-parity.csv')
iosdata={(r['city_id'],r['date']):r for r in rows(ios)}
assert len(iosdata)==107018
keys='fajr sunrise dhuhr asr maghrib isha'.split()
diff=[]
for a in rows('results/58/daily.csv'):
 i=iosdata[a['id'],a['date']]
 state='published' if a['source']!='CALC' else 'polar' if a['polar']=='true' else 'calculated'
 fields=['zone']+keys+[k+'_shift' for k in keys]
 zone=a['utc_offset_at_noon']
 seconds=0 if zone=='Z' else (1 if zone[0]=='+' else -1)*(int(zone[1:3])*3600+int(zone[4:])*60)
 why=[k+': '+a[k]+' vs '+i[k] for k in fields if a[k]!=i[k]]
 if state!=i['source']:why.append('source '+state+' vs '+i['source'])
 if str(seconds)!=i['utc_offset_at_noon']:why.append('utc')
 if why:diff.append((a['id'],a['date'],why))
print("DIFF",len(diff),diff[:6])
Path('results/differences.json').write_text(json.dumps(diff,indent=2))
for version in ('57','58'):
 print("SAMPLE",version,next(x for x in rows('results/'+version+'/runtime.csv') if x['id']=='birobidzhan'))
 print("PUBLISHERS",version,collections.Counter(r['source']for r in rows('results/'+version+'/daily.csv')))
for p in ['50536029955/CA-official-data/data.csv','50534241462/reference-responses/times.csv']:
 s=list(rows('raw/'+p));print('REF_ROWS',len(s),len({r['id'] for r in s}),collections.Counter(r.get('service',r.get('source')) for r in s).most_common(10))
for p in ['50534877431/rb-raw/evidence.json','50535010200/ru-local-archive/data.json','50536004960/published-world/nyc.json']:
 s=json.loads(Path('raw/'+p).read_bytes())
 print('SAMPLE',p,str(s.get('days',s))[:540])
print('CDUM', [p.name for p in Path("raw/50535010200").rglob("cdum*")])
print('VLAD',next(Path("raw/50536665575").rglob("vlad-*.txt")).read_text()[:250])
print('SAJDA',next(Path("raw/50537031691").rglob("*.sajda.txt")).read_text()[:250])
