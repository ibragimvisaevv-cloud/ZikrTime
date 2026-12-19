from pathlib import Path
import json,re,csv,hashlib,collections
from bs4 import BeautifulSoup
def read(p):
 return json.loads(p.read_bytes())
def printdata(name,val,limit=400):
 print("DIAG",name," ".join(str(val).replace("\xa0"," ").split())[:limit])
raw=Path("raw")
for run in ('50535694495','50535551830','50535562617'):
 p=raw/run
 printdata(run,','.join(f.name for f in p.rglob('*') if f.is_file()),1500)
 if run=='50535562617':
  data=list(csv.DictReader((p/'data.csv').open()))
  printdata('CA1-by-group',collections.Counter((x['id'],x['date'][:4]) for x in data),1100)
  for f in sorted(list(p.glob('dushanbe*.html')))[:2]:
   printdata(f.name,BeautifulSoup(f.read_bytes(),'html.parser').get_text(' ',strip=True),780)
   printdata(f.name+' rows',[[td.get_text(' ',strip=True) for td in tr.find_all(['td','th'])]for tr in BeautifulSoup(f.read_bytes(),'html.parser').find_all('tr')][:5],660)
  printdata('KZ sample',str(next(iter(data),None)))
 else:
  z=read(p/'data.json')
  for k,v in z.items():
   printdata(k,[v.get('title'),v.get('url'),v.get('kind'),len(v.get('rows',[])),(v.get('rows')or[None])[0],list(v.keys())])
for f in sorted((raw/'50536029955').rglob('dushanbe*.html'))[:1]:
 printdata(f.name,BeautifulSoup(f.read_bytes(),'html.parser').get_text(' ',strip=True),780)
 printdata(f.name+' rows',[[td.get_text(' ',strip=True) for td in tr.find_all(['td','th'])]for tr in BeautifulSoup(f.read_bytes(),'html.parser').find_all('tr')][:5],660)
d=read(raw/'50535010200'/'ru-local-archive'/'data.json')
for k,x in d.items():
 if k.startswith('cdum'):printdata(k,[x.get('title'),len(x.get('rows',[])),x.get('months'),x.get('links')],480)
for suffix in ['*pdf']:
 for p in (raw/'50535010200').rglob(suffix):
  printdata(p.name,d[p.stem].get('pages',[''])[0][:1050],1100)
v=next((raw/"50536665575").rglob("vlad*.txt"))
printdata("Vlad rows",v.read_text().splitlines()[:22],1580)
