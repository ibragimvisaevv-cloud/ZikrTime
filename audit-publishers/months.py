from pathlib import Path
import json,re,csv,hashlib,collections
from bs4 import BeautifulSoup
raw=Path("raw")
def say(name,val,limit=850):
 print("DIAG",name,str(val).replace("\xa0"," ").replace('\n','\\n')[:limit])
nn=json.loads((raw/'50535010200/ru-local-archive/data.json').read_bytes())['nn2026']['pages']
say('PDF',[(i,p[:30])for i,p in enumerate(nn) if p.strip()],900)
say('PDF1',nn[2][:1480],1600)
say('PDF2',nn[2][-520:])
say('PDF6',nn[7][:800])
t=raw/'50535562617/tj.html'
s=BeautifulSoup(t.read_bytes(),'html.parser')
text=' '.join(s.get_text(' ',strip=True).split())
say('TJ first',text[:820])
say('TJ rows',[[td.get_text(' ',strip=True) for td in tr.find_all(['td','th'])]for tr in s.find_all('tr')][:5],660)
say('TJ end',text[-1780:],1800)
for k in ['минут','дақиқа','Хоруғ','Худжанд','Хуҷанд','Бохтар','Бохтар','мин.', 'Khujand','Bokhtar','Khorog','Kulob','Istaravshan']:
 if k.lower() in text.lower():
  start=text.lower().index(k.lower())
  say('TJ-'+k,text[max(0,start-48):start+240])
x=json.loads((raw/'50536469565/northru-sources/far-confirm.json').read_bytes())
for k,v in x.items():say('FAR-'+k,[len(v),v[-160:]])
for src in ('50535562617','50536029955/CA-official-data'):
 p=raw/src
 for name in ['aktobe','almaty','bishkek','jalal_abad','karakol']:
  f=next(p.glob(name+'*.json'))
  d=json.loads(f.read_bytes())
  say('CA-'+name,[f.name,[(x,y)for x,y in d.items()if x not in ('prayertimes','result')],(d.get('prayertimes')or d.get('result'))[0]],535)
 say('CA-meta-tj',[x for x in csv.DictReader((p/'metadata.csv').open()) if x['id'].startswith(('tj','dus'))][:1],360)
for path in ('50535010200/ru-local-archive','50535551830'):
 d=json.loads((raw/path/'data.json').read_bytes())
 for k,x in d.items():
  if k.startswith('cdum'):say('CDUM', [k,x.get('title'),len(x.get('rows',[])),x['rows'][0],x['rows'][177]])
for p in sorted((raw/'50536426663/published-world').glob('di_*.json')):
 d=json.loads(p.read_bytes())
 say(p.name, [len(d),[r[0]for r in d if r[0].startswith(('Miladi','01 Ocak','1 Ocak','31 Aralık','30 Aralık','19 Aralık'))]])
for p in (raw/'50537031691').rglob('*.sajda.txt'):
 say('SAJDA0',p.read_text().splitlines()[:9],680)
 break
