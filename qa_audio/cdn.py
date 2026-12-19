"""Read only first 4 KiB of ordinary recordings, selected short surahs in full. No audio files stored or redistributed."""
from pathlib import Path
import csv, json, zipfile, time, urllib.request, concurrent.futures, hashlib, re, datetime, collections, base64, zlib
app=Path('app')
catalogs=[json.loads((app/'src/main/assets/quran_audio/alafasy.json').read_bytes())]
for pack in sorted((app/'recitation-packs').glob('*.zip')):
 with zipfile.ZipFile(pack) as z:
  catalogs.extend(json.loads(z.read(n)) for n in z.namelist() if n.endswith('/catalog.json'))
tasks=[]
for c in catalogs:
 voice='mishary-alafasy' if c['reciter_id']=='alafasy' else c['reciter_id']
 for row in c['tracks']:
  url=row['url']
  assert url==f"https://cdn.mp3quran.net/audio/{voice}/r1/{row['surah_id']:03}.mp3"
  tasks.append((voice,row))
assert len(tasks)==456
def probe(task):
 voice,t=task
 u=t['url']
 full=t['surah_id'] in [1,103,108,112,113,114]
 expected=t['size_bytes']
 if full: assert expected<4_000_000
 r=dict(reciter=voice,surah=t['surah_id'],url=u,expected=expected,full=int(full),at='',status='',type='',size=-1,sampled=0,digest='',compared='',error='',result='FAIL')
 for attempt in range(2):
  time.sleep(0.35 if not attempt else 4)
  r['at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
  try:
   headers={'User-Agent':'ZikrTime-QuranAudio/1'}
   if not full:headers['Range']='bytes=0-4095'
   with urllib.request.urlopen(urllib.request.Request(u,headers=headers),timeout=10) as res:
    r['status']=res.status
    r['type']=res.headers.get_content_type()
    r['size']=int(res.headers['Content-Range'].split('/')[-1]) if res.status==206 else int(res.headers.get('Content-Length',-1))
    sample=res.read(expected+1 if full else 4096)
    r['sampled']=len(sample)
    r['digest']=hashlib.sha256(sample).hexdigest()
    r['compared']= ('OK' if t['sha256']==r['digest'] else 'MISMATCH') if full and t.get('sha256') else '-'
    r['error']=''
    if r['type']=='audio/mpeg' and r['size']==expected and r['sampled']==(expected if full else 4096) and r['compared']!='MISMATCH':r['result']='OK'
    break
  except Exception as e:
   r['error']=str(e)[:120]
   if getattr(e,'code',0)==429:time.sleep(20)
 return r
with concurrent.futures.ThreadPoolExecutor(3) as pool:
 rows=[]
 for row in pool.map(probe,tasks):
  rows.append(row)
  if len(rows)%50==0:print(len(rows),collections.Counter(x['result'] for x in rows),flush=True)
d=Path('checks');d.mkdir(exist_ok=True)
p=d/'cdn.csv'
with p.open('w') as f:
 out=csv.DictWriter(f,fieldnames=rows[0]);out.writeheader();out.writerows(rows)
for rec in sorted(set(r['reciter'] for r in rows)):
 print(rec,collections.Counter((r['result'],r['status'],r['type'],r['compared']) for r in rows if r['reciter']==rec))
data=base64.b64encode(zlib.compress(p.read_bytes(),9)).decode()
for i in range(0,len(data),3000): print('CDN64:',data[i:i+3000])
print('CDNSHA:',hashlib.sha256(p.read_bytes()).hexdigest())
