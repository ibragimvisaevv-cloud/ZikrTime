from pathlib import Path
import base64,zlib,gzip,re,json,os,zipfile,hashlib,io,subprocess
from collections import defaultdict, Counter
import calendar,datetime as dt
from pypdf import PdfReader
p=Path("raw/155927522001/positions-page-4.json")
if p.is_file():
 d=json.loads(p.read_bytes())
 print('POSITION',len(d),d[:18],d[-18:])
 print('X',Counter(round(z[0]) for z in d).most_common(100))
 print('Y',Counter(round(z[1]) for z in d).most_common(100))
 print('TXT',(p.parent/"times-page-4.txt").read_text().splitlines()[:3])
 t=base64.b64encode(p.read_bytes()).decode()
 for i in range(0,len(t),5000):print("BBOX",t[i:i+5000])
for f in Path("raw/50537000456").rglob("*.json"):
 a=json.loads(f.read_bytes())
 for i,r in enumerate(a):
  d=dt.date(2026,1,1)+dt.timedelta(days=i)
  if d.strftime('%A')!=r[0]:print('UNEXPECTED_DAY',f.name,r,d.strftime('%A'))
from pypdf import PdfReader
q=Path('raw/50535010200/ru-local-archive/nn2026.pdf')
for mi,page in enumerate(list(PdfReader(q).pages)[2:14],1):
 t=page.extract_text()
 valid={int(line.split()[1])for line in t.splitlines() if re.match(r'^(?:Пн|Вт|Ср|Чт|Пт|Сб|Вс)\s+\d{1,2}\s',line) and len(re.findall(r'(?<!\d)\d{2}:\d{2}(?!\d)',line))==7}
 if len(valid)!=calendar.monthrange(2026,mi)[1]:
  print('PDFMISS',mi,set(range(1,calendar.monthrange(2026,mi)[1]+1))-valid)
  print('PDFTEXT',mi,repr(t[:2450]))
for f in Path("raw/50537031691").rglob("*.sajda.txt"):
 x=f.read_text().splitlines()
 matches=[ln for ln in x if ln.startswith('декабрь ')]
 im=[ln for ln in matches if len(ln.split('|'))<8 or not all(re.fullmatch(r'\d{1,2}:\d\d',e) for e in ln.split('|')[2:8])]
 if len(matches)!=31 or im:print('SAJDA_PARTIAL',f.name,len(matches),len(im),im[:2])
