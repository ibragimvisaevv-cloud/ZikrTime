from pathlib import Path
from bs4 import BeautifulSoup
import requests,time,datetime as dt,json,re,base64,zlib,geonamescache,shutil
import concurrent.futures
from playwright.sync_api import sync_playwright
root=Path('world')
root.mkdir(exist_ok=True)
def normalize(s):return ' '.join(s.split())
def save(key,obj):
 (root/f"{key}.json").write_text(json.dumps(obj,ensure_ascii=False))
 b=base64.b64encode(zlib.compress(json.dumps(obj).encode(),9)).decode()
 for i in range(0,len(b),3000): print('PUBLICDATA',key,b[i:i+3000],flush=True)
def table(soup):
 return [[normalize(c.get_text(' ',strip=True)) for c in row.select('td,th')] for row in soup.select('table tr') if len(row.select('td,th'))>=6 and (len(re.findall(r'\d+:\d+',row.get_text(" ",strip=True)))>=5 or len(row.select('td,th'))==8)]
def read(url,query=None):
 time.sleep(2.5)
 headers={'User-Agent':'ZikrTime public prayer calendar verification'}
 r=requests.post(url,data=query,headers=headers,timeout=18) if query else requests.get(url,headers=headers,timeout=18)
 r.raise_for_status()
 return BeautifulSoup(r.content,'html.parser')
def geo():
 data=geonamescache.GeonamesCache().get_cities()
 out={}
 for name,(id,label) in {"amsterdam":[2759794,"Amsterdam"],"ankara":[323786,"Ankara"],"baku":[587084,"Baku"],"berlin":[2950159,"Berlin"],"bursa":[750269,"Bursa"],"cairo":[360630,"Cairo"],"dubai":[292223,"Dubai"],"ganja":[586523,"Ganja"],"istanbul":[745044,"Istanbul"],"london":[2643743,"London"],"mecca":[104515,"Mecca"],"medina":[109223,"Medina"],"new_york":[5128581,"New York City"],"paris":[2988507,"Paris"],"sumgait":[585514,"Sumqayit"]}.items():
  z=data.get(str(id),{})
  out[name]={k:z.get(k) for k in ('geonameid','name','latitude','longitude','timezone','countrycode')}
 save('geonames',out)
def ny():
 data={}
 try:
  for year in (2026,2027):
   for m in range(1,13):
    url=f'https://www.icc-ny.us/monthlyprayer/?month={m}&year={year}'
    s=read(url);rows=table(s)
    r=[a for a in rows if re.search(r'^\d+ [a-zA-Z]+ \d{4}',a[0])]
    if not r or not str(year) in r[0][0] or dt.datetime.strptime(r[0][0],'%d %b %Y').month!=m:print('Month unavailable',url,rows[:2]);break
    data[url]=r
 except Exception as e: print('NYC',type(e).__name__,str(e)[:100])
 finally:save('nyc',data)
def az():
 data={}
 try:
  url='https://www.qafqazislam.com/index.php?lang=az&sectionid=14'
  for name,id in [('baku',1),('ganja',20),('sumgait',52)]:
   for yr,mo in [(2026,12),(2027,1)]:
    s=read(url,{'il':str(yr),'ay':str(mo),'weher':str(id),'ara':'Göstər'})
    rows=table(s)
    print('QAFQAZ',name,yr,mo,len(rows),rows[:2])
    opts=[normalize(x.get_text(" ",strip=True)) for x in s.select('option[selected]')]
    headings=[normalize(x.get_text(" ",strip=True))[:130] for x in s.select('h1,h2,h3,h4,b,strong,caption') if len(x.get_text(' ',strip=True))>6]
    print('QM headings',name,opts,headings[-6:])
    if len(rows)<20: break
    data[f'{name}-{yr}-{mo}']=(headings,opts,rows)
   if not data:break
 except Exception as e: print('QM',type(e).__name__,str(e)[:110])
 finally:save('qm',data)
def egypt():
 try:
  s=read("https://www.esa.gov.eg/monthlymwaket.aspx")
  print("ESA month controls",[(e.name,e.get("id"),e.get("name"),e.get("value","")[:32]) for e in s.select('form#ctl00 input:not([type="hidden"])')][:9])
  print("ESA cities",[(e.get('value'),e.get_text(strip=True)) for e in s.select("option") if "هرة" in e.get_text(strip=True) or "ھرة" in e.get_text(strip=True)])
 except Exception as e:print("ESA",type(e).__name__)
def official():
 with sync_playwright() as pw:
  b=pw.chromium.launch(headless=True,executable_path=shutil.which("google-chrome"))
  for name,url in [('mecca','https://ummulqura.org.sa/en/prayer-times/makkah'),('medina','https://ummulqura.org.sa/en/prayer-times/madinah'),('dubai','https://eservices.iacad.gov.ae/prayer-time'),('paris','https://www.grandemosqueedeparis.fr/horaire-des-prieres-paris')]:
   p=b.new_page()
   try:
    resp=p.goto(url,wait_until="domcontentloaded",timeout=35000)
    if resp.status>=400:print(name,resp.status);continue
    p.wait_for_timeout(6500)
    dump=[f.locator('body').inner_text(timeout=1200)[:45000] for f in p.frames if f.url.startswith("https:")][:6]
    print(name,[a[:400] for a in dump])
    save(name,dump)
   except Exception as e:print('page',name,type(e).__name__,str(e)[:90])
   finally:p.close()
  b.close()
with concurrent.futures.ThreadPoolExecutor(5) as pool:
 for e in concurrent.futures.as_completed([pool.submit(f) for f in (geo,ny,az,egypt,official)]):
  if e.exception():print("Error",repr(e.exception())[:100])
