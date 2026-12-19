from pathlib import Path
import base64,zlib,sys,json,datetime as dt,traceback,re,time,requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
D=Path('evidence')
D.mkdir(exist_ok=True)
def expose(name,b):
    if isinstance(b,str):b=b.encode()
    (D/name).write_bytes(b)
    data=base64.b64encode(zlib.compress(b,9)).decode()
    for i in range(0,len(data),10000):
        print('DATA_'+name+' '+data[i:i+10000],flush=True)
def text(url):
    r=requests.get(url,timeout=22,headers={'User-Agent':'ZikrTime public prayer calendars audit/1.0'})
    r.raise_for_status()
    return r.content
print('Reading at',dt.datetime.now(dt.timezone.utc))

try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(locale='ru-RU',timezone_id='Asia/Vladivostok')
        page.goto('https://dumdv.ru/namaz.html',wait_until='domcontentloaded',timeout=45000)
        page.wait_for_timeout(1450)
        data={}
        for city in ('Биробиджан','Благовещенск','Южно-Сахалинск','Хабаровск','Комсомольск-на-Амуре'):
            page.get_by_text(city,exact=True).first.click(timeout=5500)
            page.wait_for_timeout(650)
            row=page.locator('body').inner_text()
            data[city]=row[row.find('Фаджр — 18°')-130:][:3500] if 'Фаджр — 18°' in row else row[550:3800]
            print(city,len(row),row[630:1260])
            print(page.locator('table').count(),page.locator('tr').count())
        expose("far-confirm.json",json.dumps(data,ensure_ascii=False,indent=1))
        print(page.locator("body").inner_text()[-720:])
        print(page.evaluate("Array.from(document.querySelectorAll('script')).map(e=>e.src).filter(s=>s && s.match(/namaz|prayer/))"))
        print(page.evaluate("Array.from(document.querySelectorAll('script')).map(e=>e.textContent).filter(s=>s.match(/fajr|dhuhr|asr|namaz/i)).map(s=>s.slice(0,320))"))
        browser.close()
except Exception:traceback.print_exc()
try:
    k=Path("download/kemerovo.jpg").read_bytes()
    print('Kemerovo original',len(k))
    expose("k-1.part",k[:125000])
    expose("k-2.part",k[125000:250000])
except Exception:traceback.print_exc()
