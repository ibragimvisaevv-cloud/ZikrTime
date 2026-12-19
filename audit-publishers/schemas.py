from pathlib import Path
import json,re,csv,hashlib
import openpyxl
from bs4 import BeautifulSoup
def read(p):
 return json.loads(p.read_bytes())
def printdata(name,val,limit=400):
 print("DATA",name," ".join(str(val).replace("\xa0"," ").split())[:limit])
raw=Path("raw")
ru=raw/"50535010200/ru-local-archive"
for p in sorted(raw.iterdir()):
 if p.name not in ("50533937637","50534241462","50534877431"):
  printdata(p.name,','.join(f.name for f in p.rglob('*') if f.is_file()),2000)
rb=read(raw/"50534877431/rb-raw/evidence.json")
for k,v in rb.items():
 printdata('rb-'+k,str(v)[:520],520)
r=read(ru/"data.json")
for k,v in r.items():
 printdata('ru-'+k,str(v)[:620],620)
for fn in ['cdum_astrakhan.html','cdum_salekhard.html','saratov.html','moscow.html']:
 if not (ru/fn).is_file(): continue
 html=BeautifulSoup((ru/fn).read_bytes(),'html.parser')
 printdata(fn+' head',html.get_text(' ',strip=True),560)
 printdata(fn+' first rows',[[td.get_text(' ',strip=True) for td in tr.find_all(['td','th'])]for tr in html.find_all('tr')][:5],660)
 printdata(fn+' last rows',[[td.get_text(' ',strip=True) for td in tr.find_all(['td','th'])]for tr in html.find_all('tr')][-4:],460)
for f in sorted((raw/"50535819297").rglob("*.xlsx")):
 wb=openpyxl.load_workbook(f,read_only=True,data_only=True)
 printdata(f.name+' sheets',wb.sheetnames)
 for sheet in list(wb)[:1]:
  for n,row in enumerate(sheet.iter_rows(max_row=15,values_only=True)):
   printdata(f.name+'#'+str(n+1),[(i,str(x)) for i,x in enumerate(row) if x is not None][:24],530)
for p in sorted((raw/"50536426663/published-world").glob("*.json")):
 x=read(p)
 if p.name.startswith("di_") or p.name=="elm.json":
  printdata(p.name+' first',x[:2])
  printdata(p.name+' last',x[-2:])
f=next((raw/"50536665575").rglob("vlad*.txt"))
printdata(f.name,f.read_text()[:1450],1450)
printdata(f.name+' last',f.read_text()[-440:])
f=next((raw/"50536469565").rglob("*.json"))
printdata(f.name,read(f),650)
for f in sorted((raw/"50536029955").rglob("*.csv")): printdata(f.name,f.read_text()[:460])
for f in sorted((raw/"50536029955").rglob("*.json")):
 if f.name.startswith('bishkek') or f.name.startswith('aktobe') or f.name.startswith('dush'):
  printdata(f.name,read(f),340)
