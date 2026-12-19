import json,urllib.parse,urllib.request,hashlib,time
def read(url):
 req=urllib.request.Request(url,headers={'User-Agent':'ZikrTime public records review, https://github.com/ibragimvisaevv-cloud/ZikrTime'})
 with urllib.request.urlopen(req,timeout=45) as r:
  data=r.read(3_000_001)
  assert len(data)<=3_000_000
  print('URL',url,len(data),hashlib.sha256(data).hexdigest())
  return json.loads(data)
try:
 wd=read('https://www.wikidata.org/wiki/Special:EntityData/Q97441035.json')['entities']['Q97441035']
 print('CC0 Wikidata',wd['id'],wd['lastrevid'],wd.get('labels',{}).get('ru',{}))
 for prop in ['P31','P625','P576','P582']:
  print('CLAIM',prop,[(entry.get('rank'),entry.get('mainsnak',{}).get('datavalue',{}).get('value')) for entry in wd.get('claims',{}).get(prop,[])])
except Exception as e: print('Wikidata unavailable',e)
print('© OpenStreetMap contributors, https://www.openstreetmap.org/copyright')
for layer in ['node/4119294891','way/243418449','node/1755858452','node/11252575159']:
 try:
  item=read('https://api.openstreetmap.org/api/0.6/'+layer+'.json')['elements'][0]
  tags={k:v for k,v in item.get('tags',{}).items() if k in ('amenity','building','religion','name','name:ru','addr:city','addr:street','addr:housenumber','type','wikidata','disused','abandoned')}
  print('OSM',layer,item.get('lat'),item.get('lon'),json.dumps(tags,ensure_ascii=False))
 except Exception as e:print('OSM unavailable',e)
 time.sleep(1)
q='[out:json][timeout:25];(nwr["amenity"="place_of_worship"](43.0,45.68,43.35,46.13);nwr["building"="mosque"](43.0,45.68,43.35,46.13););out center;out count;'
try:
 data=read('https://overpass.private.coffee/api/interpreter?'+urllib.parse.urlencode({'data':q}))
 assert not data.get('remark') and data['elements'][-1]['type']=='count'
 for el in data['elements'][:-1]:
  loc=el.get('center',el)
  tags={k:v for k,v in el.get('tags',{}).items() if k in ('amenity','building','religion','name','name:ru','addr:city','addr:street','addr:housenumber','type','wikidata')}
  print('OSM-NEAR',el['type'],el['id'],loc['lat'],loc['lon'],json.dumps(tags,ensure_ascii=False))
except Exception as e:print('Overpass missing',type(e).__name__,str(e)[:90])
