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

def uqat(p,name,yr):
 decline=p.get_by_role('button',name="Decline",exact=True)
 if decline.count() and decline.first.is_visible():decline.first.click(timeout=5500);p.wait_for_timeout(700)
 options=p.get_by_text("Change Location and View Options",exact=True).first
 options.wait_for(state='visible',timeout=20000)
 options.click(timeout=6500)
 p.wait_for_timeout(1450)
 for target in ['Gregorian','Year']:
  choices=p.get_by_text(target,exact=True)
  visible=[choice for choice in choices.all() if choice.is_visible()]
  if not visible: print("qa choices",target,choices.count()); return
  visible[0].click(timeout=5000)
  p.wait_for_timeout(1200)
 print("qa view",name,yr,p.locator("body").inner_text()[-280:].replace("\n",' | '))
 if yr==2027:
  choice=p.get_by_text('2026',exact=True).last
  if choice.count() and choice.is_visible():
   choice.click(timeout=4500)
   p.wait_for_timeout(500)
   p.get_by_text('2027',exact=True).last.click(timeout=5000)
  else:return
 submit=p.get_by_role('button',name='Show prayer times',exact=True)
 if submit.count() and submit.first.is_visible(): submit.first.focus(timeout=4000); submit.first.press("Enter",timeout=5500)
 else:
  link=p.get_by_text('Show prayer times',exact=True).last
  link.scroll_into_view_if_needed()
  link.click(timeout=6500)
 p.wait_for_timeout(8400)
 txt=p.locator('body').inner_text(timeout=5000)
 print("qa annual",name,yr,len(txt),txt[415:740].replace('\n',' | '))
 rows=table(BeautifulSoup(p.content(),'html.parser'))
 print("qa annual rows",name,yr,len(rows),rows[:1])
 save('annual_'+name+str(yr),rows if len(rows)>=300 else txt[:75000])
 return True
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,executable_path=shutil.which("google-chrome"))
 for name,k in [('medina','madinah'),('mecca','makkah')]:
  p=b.new_page()
  try:
   resp=p.goto('https://ummulqura.org.sa/en/prayer-times/'+k,wait_until='domcontentloaded',timeout=34000)
   if resp.status>=400:print("qa status",name,resp.status);continue
   p.wait_for_timeout(6800)
   if uqat(p,name,2026):uqat(p,name,2027)
  except Exception as e:print("qa",name,type(e).__name__,str(e).replace('\n',' ')[:600])
  finally:p.close()
 b.close()
