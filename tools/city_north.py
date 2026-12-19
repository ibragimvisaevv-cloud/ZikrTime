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
        page.wait_for_timeout(1400)
        data={}
        for city in ('Биробиджан','Благовещенск','Южно-Сахалинск','Хабаровск','Комсомольск-на-Амуре'):
            page.get_by_text(city,exact=True).first.click(timeout=5500)
            page.wait_for_timeout(720)
            data[city]=page.locator('body').inner_text().split('Дата')[-1][:1900]
            print(city, page.locator('body').inner_text()[:620])
        expose("far-east.json",json.dumps(data,ensure_ascii=False,indent=1))
        buttons=page.locator('button,select').evaluate_all('(elements)=>elements.map(el=>el.outerHTML.slice(0,320))')
        print(buttons)
        print(page.locator("script").evaluate_all('(els)=>els.map(e=>[e.src,e.textContent.length])'))
        browser.close()
except Exception:traceback.print_exc()
for i,url in enumerate(('https://www.cdum.ru/time-namaz/','https://dumkchr.ru/', 'https://www.42islam.ru/images/IMG_20261126_135010.jpg','https://dumdv.ru/namaz.html')):
    try:
        b=text(url)
        print(i,url,len(b))
        if i==2:
            (D/'kemerovo.jpg').write_bytes(b)
            if len(b)<480000: expose("kemerovo.jpg",b)
            continue
        soup=BeautifulSoup(b,'html.parser')
        if i==3:
            sy=[l.strip()[:250] for l in b.decode().splitlines() if re.search('fetch\\(|\\.js\\b|[mM]onth|[yY]ear|selectCity',l)]
            print(sy[:55])
        else:
            links=[' '.join(a.stripped_strings)+' '+a.get('href','') for a in soup.select('a[href]') if re.search('намаз|время|молитв|time-namaz',str(a),re.I)]
            print(links[:60])
            expose(f'links{i}.txt','\n'.join(links))
    except Exception:traceback.print_exc()
