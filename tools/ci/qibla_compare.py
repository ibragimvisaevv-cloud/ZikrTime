"""Cross-check compiled Kotlin output against GeographicLib, both spherical and WGS84."""
import csv,json,hashlib,math
from pathlib import Path
from geographiclib.geodesic import Geodesic
S=Geodesic(6371000,0)
W=Geodesic.WGS84
kaaba=(21.422487,39.826206)
def delta(u,v):return (u-v+180)%360-180
Path('ci-out').mkdir(exist_ok=True)
for version in (57,58):
 stats={}
 source=json.loads(Path(f'tools/ci/dirs{version}.json').read_text())
 assert len(source['values'])==146
 if version==58:
  assert source['sha256']==hashlib.sha256(Path('app/src/main/java/com/zikrtime/app/prayer/Qibla.kt').read_bytes()).hexdigest()
 with open(f'ci-out/bearings-{version}.csv','w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f)
  writer.writerow('id,name,lat,lon,kotlin_deg,sphere_deg,error_deg,ellipsoid_deg,delta_wgs84_deg,app_km,sphere_km,ellipsoid_km'.split(','))
  for key,(lat,lon,name,app,km) in source['values'].items():
   sphere,ell=(g.Inverse(lat,lon,*kaaba) for g in (S,W))
   s=sphere['azi1']%360;w=ell['azi1']%360
   assert abs(delta(app,s)) < 1E-8 and abs(km-sphere['s12']/1000)<1E-8
   values=[key,name,lat,lon,app,s,delta(app,s),w,delta(app,w),km,sphere['s12']/1E3,ell['s12']/1E3]
   writer.writerow(values)
   print("BEARING",version,key,w,ell['s12']/1E3,s,sphere['s12']/1E3)
   stats[key]=abs(delta(app,w))
 m=max(stats,key=stats.get)
 print(f'{version}: sphere matches {len(stats)}; max WGS84 difference {m}: {stats[m]} degrees')
