"""Independent check of device player clock and controller word index against immutable recording assets.
Input is sampled telemetry only. No audio decoding and no assertion about acoustic phoneme boundaries."""
from pathlib import Path
import collections,csv,json,sys,struct,zipfile
repo=Path(sys.argv[1] if len(sys.argv)>1 else 'audit-dec/integrated')
out=Path('checks')
inputs={}
for f in (repo/'app/src/main/assets/quran_audio').rglob('1.bin'):
 inputs[f.relative_to(repo/'app/src/main/assets').as_posix()]=f.read_bytes()
for p in (repo/'app/recitation-packs').glob('*.zip'):
 with zipfile.ZipFile(p) as z:
  for n in z.namelist():
   if n.endswith('/1.bin'):inputs[n]=z.read(n)
windows={}
def get_intervals(reciter):
 if reciter not in windows:
  pre='quran_audio/' if reciter=='mishary-alafasy' else f'quran_audio/{reciter}/'
  words=[]
  for folder in ('words','word_intervals'):
   raw=inputs.get(pre+folder+'/1.bin')
   if not raw: continue
   magic,n,count=struct.unpack_from('>4sII',raw)
   assert magic==b'ZQW1' and n==1 and len(raw)==12+count*12
   words.extend((w,lo,hi) for a,w,lo,hi in struct.iter_unpack('>HHII',raw[12:]) if a==2)
  windows[reciter]=sorted(words,key=lambda z:z[1])
 return windows[reciter]
def to_int(s):
 return None if s=='null' else int(s)
details=[];queries=[];summary={}
for line in (out/'events.log').read_text('utf-8-sig').splitlines():
 if 'SEARCH|' in line:queries.append(line.split('SEARCH|')[1])
 if 'SYNC|' not in line:continue
 r,t,iteration,position,clip,service,view,active,playing,cycle,view_position=line.split("SYNC|")[1].split('|')
 position,clip=map(int,(position,clip))
 at=position+clip
 words=get_intervals(r)
 actual=next((w for w,lo,hi in words if lo<=at<hi),None)
 edge=min(abs(boundary-at) for _,lo,hi in words for boundary in (lo,hi))
 engine=to_int(service)==actual
 ui=(to_int(view)==actual and to_int(active)==2 and playing=='true' and cycle==iteration)
 details.append(dict(reciter=r,wall_ms=t,iteration=iteration,position_ms=position,clip_start=clip,absolute_ms=at,expected_token=actual,service=service,controller=view,controller_ayah=active,controller_playing=playing,controller_iteration=cycle,controller_last_position=view_position,delta_to_boundary_ms=edge,service_ok=engine,controller_ok=ui))
assert len(details)>0
for rec in sorted(windows):
 print('CLIP-INTERVAL',rec,json.dumps(windows[rec]))
 d=[z for z in details if z['reciter']==rec]
 stable=[z for z in d if z['delta_to_boundary_ms']>=120]
 summary[rec]={'observations':len(d),'repeat_numbers':sorted(set(int(z['iteration']) for z in d)),'service_matches':sum(z['service_ok'] for z in d),'controller_matches':sum(z['controller_ok'] for z in d),'samples_120ms_from_boundary':len(stable),'matches_120ms_from_boundary':sum(z['controller_ok'] for z in stable),'max_ui_disagreement_distance_ms':max([z['delta_to_boundary_ms'] for z in d if not z['controller_ok']] or [0])}
with (out/'word_sync.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=details[0]);w.writeheader();w.writerows(details)
(out/'search.txt').write_text('\n'.join(queries),encoding='utf-8-sig')
(out/'word_sync.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,indent=2),queries)
