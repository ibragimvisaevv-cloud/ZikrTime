"""One read-only GET of public places, no access credentials. Save only aggregate evidence and publicly curated source IDs."""
import csv,json,hashlib,math,datetime,collections,urllib.request,urllib.parse
from pathlib import Path
url='https://storage.yandexcloud.net/zikrtime-shop/places.json'
with urllib.request.urlopen(url,timeout=22) as r:
 raw=r.read(15_000_001)
 assert len(raw)<=15_000_000
 if raw.startswith(b'\x1f\x8b'):
  import gzip,io
  raw=gzip.GzipFile(fileobj=io.BytesIO(raw)).read(15_000_001)
  assert len(raw)<=15_000_000
 places=json.loads(raw)['places']
 stamp=r.headers.get('Last-Modified')
ids=collections.Counter(o['id'] for o in places)
srcs=collections.Counter(o.get('src') for o in places)
fields=collections.Counter(k for o in places for k in o)
refs={o['id']:o for o in json.loads(Path('shop-bot/places/berkat_yurt_verified_2026-11-07.json').read_text())['places']}
seen=set()
spots=collections.defaultdict(list)
invalid=[]
def stats_near(lat,lon):
 return [(o['id'],o['name'],o['lat'],o['lon'],o.get('src',''),o.get('source_url','')) for o in places if o['kind']=='mosque' and math.hypot((o['lat']-lat)*111,(o['lon']-lon)*81)<1.9 and o.get('src') in ('curated','osm','wikidata')]
for o in places:
 if o['id'] in refs:
  seen.add(o['id'])
  print('CURATED',json.dumps({k:o.get(k) for k in ['id','lat','lon','name','address','src','source_url','source_details','confirmed_at','women','wudu']},ensure_ascii=False))
  for k in ('lat','lon'):assert abs(o[k]-refs[o['id']][k])<1e-6
 if not (-90<=o['lat']<=90 and -180<=o['lon']<=180):invalid.append(o['id'])
 spots[round(o['lat'],6),round(o['lon'],6)].append(o['id'])
stats=dict(url=url,fetched_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),modified=stamp,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
 count=len(places),unique=len(ids),duplicates=[k for k,n in ids.items() if n>1],duplicate_locations=[v for v in spots.values() if len(v)>1],invalid=invalid,
 sources=srcs,fields=fields,missing_curated=sorted(set(refs)-seen),photo_count=sum(bool(p.get('photo')) for p in places))
print('SNAPSHOT',json.dumps(stats,ensure_ascii=False))
Path('ci-out/summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
# Radius is exploratory only. These rectangles are not administrative boundaries.
points=[(43.326666,45.832946),(43.317942,45.827648),(43.237,45.86),(43.21,45.71),(43.281,45.545),(43.30,45.883),(43.34,45.704),(43.16,45.934),(43.262,45.94),(43.194,45.287)]
for lat,lon in points:print('NEAR',lat,lon,json.dumps(stats_near(lat,lon),ensure_ascii=False))
# Retain a spatially bounded sample of published OSM identifiers only.
subset=[[p['id'],p['name'],p['lat'],p['lon']] for p in places if 42.64<=p['lat']<=43.94 and 45.1<=p['lon']<=46.53 and p['kind']=='mosque' and p.get('src') in ('osm','curated')]
for item in subset:print('OSMREF',json.dumps(item,ensure_ascii=False))
Path('ci-out/OSM-credits.txt').write_text('© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright\n')
print('© OpenStreetMap contributors, https://www.openstreetmap.org/copyright')
assert not stats['missing_curated']
