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

try:
 u="https://islam-rm.com/images/vremya_namazov.jpg"
 b=download(u).content
 print('saransk',u,len(b))
 if b.startswith(b'\xff\xd8') and len(b)<2500000:out("saransk.jpg",b)
except Exception as e:print("saransk",e)
try:
 u="https://www.al-islam.ru/prayers"
 h=BeautifulSoup(download(u).content,'html.parser')
 print('tomsk', [(e.name,str(e.get('href') or e.get('src') or e.get('action') or ''),e.get_text(strip=True)[:55]) for e in h.select("form,select,a[href*=pray],table caption")])
 print("calendar",str(h.find('table'))[:580])
except Exception as e:print("tomsk",e)
locs={"nalchik":"nalchik/523523","naryan_mar":"naryan-mar/523392","nazran":"ingushetiya-republic-nazran/523064","novosibirsk":"novosibirsk/1496747","omsk":"omsk-oblast-omsk/1496153","orel":"orel/515012","petropavlovsk_kamchatsky":"petropavlovsk-kamchatsky/2122104","petrozavodsk":"petrozavodsk/509820","pskov":"pskov/504341","ryazan":"ryazan/500096","saransk":"mordoviya-republic-saransk/498698","smolensk":"smolensk/491687","stavropol":"stavropol-kray-stavropol/487846","syktyvkar":"syktyvkar/485239","tambov":"tambov/484646","tomsk":"tomsk/1489425","tula":"tula/480562","tver":"tver/480060","tyumen":"tyumen-oblast-tyumen/1488754","ulan_ude":"ulan-ude/2014407","velikiy_novgorod":"velikiy-novgorod/519336","vladikavkaz":"north-ossetia-alania-vladikavkaz/473249","vladimir":"vladimir-oblast-vladimir/473247","vladivostok":"vladivostok/2013348","vologda":"vologda-oblast-vologda/472459","voronezh":"voronezh/472045","yakutsk":"sakha-yakutsk/2013159","yaroslavl":"yaroslavl/468902","yuzhno_sakhalinsk":"sakhalin-oblast-yuzhno-sakhalinsk/2119441"}
for id,slug in locs.items():
 time.sleep(2.5)
 try:
  u="https://sajda.com/ru/prayer-times/russia/"+slug+"/2026-12"
  r=download(u);h=BeautifulSoup(r.content,'html.parser')
  res=[r.url,h.title.get_text(strip=True), h.find("h1").get_text(" ",strip=True)]
  print(id,r.status_code,res)
  res.extend([tr.get_text("|",strip=True) for tr in h.select("tr")][:36])
  res.extend([e.get_text(" ",strip=True)[:340] for e in h.select("p,button") if re.search('метод|ханафи|аср|расчёт|мазхаб|аср|восход',e.get_text(),re.I)][:12])
  out(id+".sajda.txt",'\n'.join(res))
 except requests.HTTPError as e:
  print(id,str(e)[:100])
  if e.response.status_code in (403,429):break
 except Exception as e:print(id,e)
