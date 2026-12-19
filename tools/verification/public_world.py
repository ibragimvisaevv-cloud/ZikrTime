from pathlib import Path
from bs4 import BeautifulSoup
import requests,time,datetime as dt,json,re,base64,zlib
urls={
'az':'https://www.qafqazislam.com/index.php?lang=az&sectionid=14',
'baku':'https://namazvaxti.az/',
'ganja':'https://namazvaxti.az/namaz-vaxti-gence',
'sumgait':'https://namazvaxti.az/namaz-vaxti-sumqayit',
'cairo':'https://www.esa.gov.eg/monthlymwaket.aspx',
'new_york':'https://www.icc-ny.us/monthlyprayer/',
'paris':'https://www.grandemosqueedeparis.fr/horaire-des-prieres-paris',
'dubai':'https://www.iacad.gov.ae/en/',
'mecca':'https://ummulqura.org.sa/en/prayer-times/makkah',
'medina':'https://ummulqura.org.sa/en/prayer-times/madinah',
}
root=Path('world')
root.mkdir(exist_ok=True)
public={}
def normalize(s):
 return ' '.join(s.split())
for key,url in urls.items():
 try:
  time.sleep(2)
  r=requests.get(url,timeout=18,headers={'User-Agent':'ZikrTime public prayer calendar verification'})
  r.raise_for_status()
  print(key,r.status_code,len(r.content),flush=True)
  soup=BeautifulSoup(r.content,'html.parser')
  # Extract only public timetable content. Do not retain tokens or full HTML.
  info={'url':url,'date':dt.datetime.now(dt.timezone.utc).isoformat(),'title':str(soup.title),'calendars':[]}
  for table in soup.select('table'):
   rows=[[normalize(c.get_text(' ',strip=True)) for c in row.select('td,th')] for row in table.select('tr')]
   rows=[a for a in rows if any(re.search(r'\d+:\d+',b) for b in a)]
   if len(rows)>0: info['calendars'].append(rows)
  print(key,info['title'][:140],[len(x) for x in info['calendars']])
  if key in ['az','cairo','new_york']:
   for el in soup.select('form,select,input[type="submit"],button'):
    opts={o.get('value'):o.get_text(strip=True) for o in el.find_all('option') if re.search('202[67]|Gəncə|Bakı|Sumqayıt|Dekabr|القاهرة|ديسمبر|December',o.get_text(strip=True))}
    print(key,el.name,{k:el.get(k) for k in ('id','name','method','action','onclick','onchange') if el.get(k)},opts)
  if key=='paris':print('public clock',[(i.get('src') or '').split('?')[0][:130] for i in soup.select('iframe')][:8])
  if key=='az':
   print('calendar scripts',[(x.get('src') or '').split('?')[0] for x in soup.select('script[src]')][:15])
   print([normalize(line)[:180] for line in r.text.splitlines() if 'namaz' in line.lower()][:12])
  if key in ['baku','ganja','sumgait','medina','mecca','dubai']:
   info['headings']=[normalize(o.get_text(' ',strip=True))[:110] for o in soup.select('h1,h2,h3,h4,caption,strong')][:32]
   print(key,info['headings'][:6])
  (root/(key+'.json')).write_text(json.dumps(info,ensure_ascii=False))
  public[key]=info
 except Exception as e: print(key,type(e).__name__,str(e)[:110])
data=base64.b64encode(zlib.compress(json.dumps(public).encode(),9)).decode()
for i in range(0,len(data),3500):print("WORLDCLOCK",data[i:i+3500])
