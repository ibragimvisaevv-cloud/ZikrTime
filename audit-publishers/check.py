from pathlib import Path
import base64,zlib,gzip,re,json,os,zipfile,hashlib,io,subprocess
from collections import defaultdict
for p in (list(Path("raw/50536665575").rglob("tyumen*.jpg"))+list(Path('raw/50536291599').rglob("kemerovo.jpg"))):
 d=p.read_bytes()
 if len(d)<3000000:
    t=base64.b64encode(d).decode()
    for i in range(0,len(t),5000):print("PICTURE",p.name,t[i:i+5000])
 print("HASH",p.name,hashlib.sha256(d).hexdigest(),len(d))
from bs4 import BeautifulSoup
for t in ('50535010200/ru-local-archive','50535551830'):
 d=json.loads((Path('raw')/t/'data.json').read_bytes())
 for k,v in d.items():
    if k.startswith('cdum'):
      allv=[s for r in v['rows']if r[0]!='Дата'for s in r[1:]]
      invalid=[x for x in set(allv)if not re.fullmatch(r'\d{1,2}:\d\d\**',x)]
      print("CD",k,'invalid',invalid[:8],'first',v['rows'][1],'second',v['rows'][378]if len(v['rows'])>378 else None)
      if len(v['rows'])>378:
       p=Path('raw')/t/(k+'.html')
       soup=BeautifulSoup(p.read_bytes(),'html.parser')
       print('OR',v['rows'][:377]==v['rows'][377:],[(tag.get_text(' ',strip=True)[:110])for tag in soup.select('h1,h2,h3,h4,b,strong') if 'Орен' in tag.get_text() or '202' in tag.get_text()][:25])
       print('OR',len(v['months']),'first diff',next(((x,y)for x,y in zip(v['rows'][:377],v['rows'][377:])if x!=y),None))
p=Path("raw/155927522001/positions-page-4.json")
if p.is_file():
 d=json.loads(p.read_bytes())
 print('POSITION',len(d),d[:18],d[-18:])
 from collections import Counter
 print('X',Counter(round(z[0]) for z in d).most_common(100))
 print('Y',Counter(round(z[1]) for z in d).most_common(100))
 print('TXT',(p.parent/"times-page-4.txt").read_text().splitlines()[:3])
print("MSK",(Path('raw/50535010200/ru-local-archive')/'moscow.html').read_text()[:100])
