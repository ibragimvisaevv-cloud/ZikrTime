"""Source review on public OSM and municipality records. No inference of prayer access."""
import json,re,urllib.parse,urllib.request,hashlib,time
from bs4 import BeautifulSoup
def read(url):
 req=urllib.request.Request(url,headers={'User-Agent':'ZikrTime public records review, https://github.com/ibragimvisaevv-cloud/ZikrTime'})
 with urllib.request.urlopen(req,timeout=40) as r:
  data=r.read(8_000_001)
  assert len(data)<=8_000_000
  print('URL',url,len(data),hashlib.sha256(data).hexdigest())
  return data
for url in ["https://old.shalinsky.ru/rayon/svedeniya-o-mechetyakh-rayona.php","https://mesker-yrt.ru/documents/pasport/pasport2024.pdf"]:
 try:
  result=read(url)
  if not result.startswith(b'%PDF'):
   page=BeautifulSoup(result,'html.parser')
   for row in page.select('tr'):
    cols=[' '.join(cell.stripped_strings) for cell in row.find_all('td')]
    if len(cols)>=7 and cols[0].strip().rstrip('.').isdigit():
     addr=' '.join(cols[2].split())[:110]
     if not re.search(r'\d{7}|@|\+7',addr):print('STREET',addr)
 except Exception as e:print('Source missing',type(e).__name__,str(e)[:90])
print('© OpenStreetMap contributors, https://www.openstreetmap.org/copyright')
for kind,ident in [('node',7136552049),('way',763867703),('relation',3206634),('way',75890360),('way',1300587065)]:
 try:
  element=json.loads(read(f'https://api.openstreetmap.org/api/0.6/{kind}/{ident}.json'))['elements'][0]
  tags={k:v for k,v in element.get('tags',{}).items() if k in ('amenity','building','religion','name','name:ru','addr:city','addr:street','addr:housenumber','type')}
  print('OSM',kind,ident,json.dumps(tags,ensure_ascii=False),[(e['ref'],e['role']) for e in element.get('members',[]) if e['ref']==75890360])
 except Exception as e:print('OSM missing',kind,ident,type(e).__name__,str(e)[:90])
 time.sleep(1)
q='[out:json][timeout:25];(nwr["amenity"="place_of_worship"]["religion"="muslim"](43.17,45.77,43.36,45.98);nwr["building"="mosque"](43.17,45.77,43.36,45.98););out center;out count;'
try:
 data=json.loads(read('https://overpass-api.de/api/interpreter?'+urllib.parse.urlencode({'data':q})))
 assert not data.get('remark') and data['elements'][-1]['type']=='count'
 for el in data['elements'][:-1]:
  loc=el.get('center',el)
  tags={k:v for k,v in el.get('tags',{}).items() if k in ('amenity','building','religion','name','name:ru','addr:city','addr:street','addr:housenumber','type')}
  print('OSM-NEAR',el['type'],el['id'],loc['lat'],loc['lon'],json.dumps(tags,ensure_ascii=False))
except Exception as e:print('Overpass missing',type(e).__name__,str(e)[:90])
