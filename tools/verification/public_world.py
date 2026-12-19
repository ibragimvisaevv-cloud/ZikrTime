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
 for z in data.values():
  if z['countrycode']=='AZ' and z['population']>100000 and z['name'].lower().startswith('sum'):
   out['sumgait']={k:z.get(k) for k in ('geonameid','name','latitude','longitude','timezone','countrycode')}
 save('geonames',out)

def qmi():
 base='https://www.qafqazislam.com/index.php?lang=az&sectionid=14'
 q={}
 for key,ident in [('baku',1),('ganja',20),('sumgait',52)]:
  s=read(base,{'weher':str(ident),'il':'2026','ay':'12','ara':'Göstər'})
  content=normalize(s.get_text(" ",strip=True))
  pos=content.find('Dekabr')
  short=content[pos:pos+4200] if pos>=0 else ''
  print('qa',key,short[:340],len(s.select('tr')),len(s.select('img')))
  if not re.search(r'\d+[:.]\d\d',short) and len(s.select('tr'))<30:
   print('qa',key,[str(t.get('src') or '').split('?')[0][:130] for t in s.select('img')[-20:]])
   break
  q[key]=short
 save('qm2',q)
def turk():
 urls={'ankara':9206,'istanbul':9541,'bursa':9335,'amsterdam':13976,'paris':13382,'berlin':11002}
 for k,city in urls.items():
  try:
   s=read('https://namazvakitleri.diyanet.gov.tr/tr-TR/'+str(city))
   rows=table(s)
   print('qa',k,s.title.get_text(strip=True)[:105],len(rows))
   if len(rows)>20:save('di_'+k,rows)
  except Exception as e:
   print('qa',k,type(e).__name__,str(e)[:70])
   if '403' in str(e) or '429' in str(e):break
def elm():
 try:
  s=read("https://www.eastlondonmosque.org.uk/prayer-times")
  rows=table(s);print('qa','elm',len(rows))
  save('elm',rows)
 except Exception as e:print('qa',type(e).__name__,str(e)[:60])
def saudi():
 with sync_playwright() as pw:
  b=pw.chromium.launch(headless=True,executable_path=shutil.which("google-chrome"))
  for name,k in [('medina','madinah'),('mecca','makkah')]:
   p=b.new_page()
   try:
    resp=p.goto('https://ummulqura.org.sa/en/prayer-times/'+k,wait_until='domcontentloaded',timeout=35000)
    if resp.status>=400:print(name,resp.status);continue
    for wait in range(8):
     p.wait_for_timeout(2500)
     txt=p.locator('body').inner_text(timeout=5000)
     if 'and Isha ' in txt or 'Next prayer' in txt:break
    print(name,txt[620:910].replace("\n"," "))
    save('day_'+name,txt[:2200])
    choose=p.get_by_text("Change Location and View Options",exact=True).first
    if choose.count():
     choose.click(timeout=6500)
     p.wait_for_timeout(1200)
     choices=p.locator('body').inner_text(timeout=5000)
     save('choices_'+name,choices[:6000])
     print('qa','choices',name,[x[:60] for x in choices.splitlines() if x not in txt.splitlines()][:34])
     y=p.get_by_text(re.compile(r'^Year(ly)?$',re.I))
     if y.count():
      y.last.click(timeout=4500)
      p.wait_for_timeout(1500)
      print('qa','year',name,[x[:60] for x in p.locator('body').inner_text().splitlines() if x not in choices.splitlines()][:32])
      submit=p.get_by_role('button',name=re.compile(r'^(Show|View|Apply|View results|Show Results|Show prayer times|View prayer times)$',re.I))
      if submit.count():submit.last.click(timeout=5000)
      p.wait_for_timeout(6800)
      rows=table(BeautifulSoup(p.content(),'html.parser'))
      if rows:save('year_'+name,rows)
      print('qa','year rows',name,len(rows))
   except Exception as e:print('qa',name,type(e).__name__,str(e)[:90])
   finally:p.close()
  b.close()
with concurrent.futures.ThreadPoolExecutor(5) as pool:
 for e in concurrent.futures.as_completed([pool.submit(f) for f in (geo,saudi,elm,turk,qmi)]):
  if e.exception():print("Error",repr(e.exception())[:100])
