from datetime import datetime, timezone
from pathlib import Path
import zlib,base64,json,re,time
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
d=Path("evidence")
d.mkdir(exist_ok=True)
def out(name, data):
 if type(data)==str:data=data.encode()
 (d/name).write_bytes(data)
 enc=base64.b64encode(zlib.compress(data,9)).decode()
 print("OUT",name,len(enc), datetime.now(timezone.utc).isoformat())
 for i in range(0,len(enc),9000):print("EAST_OUT",name,i,enc[i:i+9000])

def download(url):
 r=requests.get(url,timeout=18,headers={"User-Agent":"ZikrTime calendar interoperability/1.0"})
 r.raise_for_status()
 return r
for src,tag in [("5d3/5d32198d0a3fe0454b92f268d9447e8a","12"),("c2e/c2ee3301b743217f7667049b47b25e96","11")]:
 try:
  time.sleep(2)
  u="https://www.al-hakk.ru/upload/medialibrary/"+src+".jpg"
  b=download(u).content
  if b.startswith(b'\xff\xd8') and len(b)<2500000:out("tyumen-"+tag+".jpg",b)
  print("URL",u,len(b))
 except Exception as e: print("TYUMEN:",type(e),str(e)[:120])
for host in ["www.54islam.ru","55islam.ru","70islam.ru","www.al-islam.ru","islam-rm.com","www.cdum.ru","vladmuslim.ru"]:
 try:
  h=BeautifulSoup(download("https://"+host+"/").content,"html.parser")
  keys="prayer|namaz|salah|salat|время намаза|время молитв|Фаджр"
  item=[el.name+" "+str(el.get('src') or el.get('href') or '') for el in h.select("iframe,script[src],a[href]") if el.name=='iframe' or re.search(keys,str(el),re.I)]
  print(host, str(item)[:1300])
 except Exception as e: print(host,type(e).__name__)
time.sleep(2)
with sync_playwright() as pw:
 br=pw.chromium.launch(channel='chrome',headless=True)
 page=br.new_page(locale='ru-RU',timezone_id='Europe/Moscow')
 page.route("**/*",lambda route: route.abort() if route.request.resource_type in ("image","font","media") else route.continue_())
 for host in ['vladmuslim.ru','xn--33-6kcu2afbj6atb3i.xn--p1ai']:
  try:
   u="https://"+host+"/расписание-намазов"
   response=page.goto(u,wait_until="domcontentloaded",timeout=35000)
   print(host,response.status)
   page.wait_for_timeout(1700)
   boxes=page.locator('select').all()
   info=[box.locator('option').all_text_contents() for box in boxes]
   print("choices",str(info)[:1200])
   yidx=next(i for i,opts in enumerate(info) if any("2026" in s for s in opts))
   midx=next(i for i,opts in enumerate(info) if any("январ" in s.lower() for s in opts))
   for y in [2026,2027,2028]:
    years=info[yidx]
    yearidx=next((i for i,s in enumerate(years) if str(y) in s),None)
    if yearidx is None:continue
    page.locator("select").nth(yidx).select_option(index=yearidx)
    page.wait_for_timeout(2200)
    for m in (range(1,13) if y!=2028 else [2,3]):
     page.locator("select").nth(midx).select_option(index=m-1)
     page.wait_for_timeout(2100)
     dates=page.locator("select").evaluate_all("(sels) => sels.map(x=>x.options[x.selectedIndex]?.text)")
     text=page.locator("body").inner_text()
     txt=[line for line in text.splitlines() if len(re.findall(r'\d\d?:\d\d',line))>=3 or re.search(r'мечеть|расписание намазов на|фаджр',line,re.I)]
     out(f"vlad-{y}-{m:02d}.txt","\n".join([str(dates),u]+txt))
   break
  except Exception as e: print("VLAD:",type(e).__name__,str(e)[:210])
 br.close()
