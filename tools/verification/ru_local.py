from pathlib import Path
import urllib.request as http, urllib.parse as ur
from datetime import datetime,timezone
import json,re,time,sys,hashlib,io,zlib,base64,csv
from lxml import html
from pypdf import PdfReader
cdum = {"saint_petersburg":"https://www.cdum.ru/time-namaz/Spb.php","astrakhan":"https://www.cdum.ru/time-namaz/astrakhan/Astrakhan.php","kirov":"https://www.cdum.ru/time-namaz/%D0%9A%D0%B8%D1%80%D0%BE%D0%B2/Kirov.php","yekaterinburg":"https://www.cdum.ru/time-namaz/ekb/Ekb2015.php","izhevsk":"https://www.cdum.ru/time-namaz/izhevsk/Izhevsk2015.php","yoshkar_ola":"https://www.cdum.ru/time-namaz/yoshkar-ola/Yoshkar-Ola2015.php","volgograd":"https://www.cdum.ru/time-namaz/%D0%92%D0%BE%D0%BB%D0%B3%D0%BE%D0%B3%D1%80%D0%B0%D0%B4/Volgograd.php","kurgan":"https://www.cdum.ru/time-namaz/Kurgan/Kurgan.php","orenburg":"https://www.cdum.ru/time-namaz/orenburg/Orenburg2015.php","penza":"https://www.cdum.ru/time-namaz/%D0%9F%D0%B5%D0%BD%D0%B7%D0%B0/Penza2015.php","perm":"https://www.cdum.ru/time-namaz/%D0%9F%D0%B5%D1%80%D0%BC%D1%8C/Perm.php","rostov_on_don":"https://www.cdum.ru/time-namaz/Rostov-na-Dony/Rostov.php","salekhard":"https://www.cdum.ru/time-namaz/Surgut/Surgut2015.php","samara":"https://www.cdum.ru/time-namaz/samara/Samara2015.php","ulyanovsk":"https://www.cdum.ru/time-namaz/Ulyanovsk/Ulyanovsk2015.php","khabarovsk":"https://www.cdum.ru/time-namaz/khabarovsk/Habarovsk2015.php","cheboksary":"https://www.cdum.ru/time-namaz/cheboksary/Cheboksary.php","chelyabinsk":"https://www.cdum.ru/time-namaz/Chelyabinsk/Chelyabinsk2015.php","moscow":"https://www.cdum.ru/time-namaz/Moskva/index.php"}
cities = {"astrakhan":"Астрахань","cheboksary":"Чебоксары","chelyabinsk":"Челябинск","derbent":"Дербент","izhevsk":"Ижевск","kazan":"Казань","khabarovsk":"Хабаровск","khasavyurt":"Хасавюрт","kirov":"Киров","kurgan":"Курган","makhachkala":"Махачкала","moscow":"Москва","nizhny_novgorod":"Нижний Новгород","orenburg":"Оренбург","penza":"Пенза","perm":"Пермь","rostov_on_don":"Ростов-на-Дону","saint_petersburg":"Санкт-Петербург","salekhard":"Салехард","samara":"Самара","saratov":"Саратов","ulyanovsk":"Ульяновск","volgograd":"Волгоград","yekaterinburg":"Екатеринбург","yoshkar_ola":"Йошкар-Ола"}
raw=Path("ru-local-raw")
raw.mkdir(exist_ok=True)
data={}
def snapshot(k,u,kind,transform=None):
    if k in data:return
    result=data[k]={'url':u,'kind':kind,'utc':datetime.now(timezone.utc).isoformat(timespec='seconds')}
    try:
        # Only public calendar reads, no user profiles or keys.
        time.sleep(1.7)
        req=http.Request(u,headers={'User-Agent':'ZikrTime calendar review/1.0'})
        with http.urlopen(req,timeout=24) as r:
            result['date']=r.headers.get('Date')
            result['lastModified']=r.headers.get('Last-Modified')
            body=r.read(15_000_000)
            result['resolved']=r.url
            result['bytes']=len(body)
            result['sha256']=hashlib.sha256(body).hexdigest()
        (raw/(k+'.'+kind)).write_bytes(body)
        if kind=='pdf':
            assert body.startswith(b'%PDF')
            result['pages']=[p.extract_text() for p in PdfReader(io.BytesIO(body)).pages]
        elif kind=='csv':
            result['lines']=body.decode('utf-8-sig').strip().splitlines()
        elif kind=='json':
            result['rows']=json.loads(body.decode('utf-8-sig'))
        elif kind=='js':
            src=body.decode('utf-8-sig',errors='replace')
            result['excerpt']=[x.strip()[:340] for x in src.splitlines() if re.search(r'12:00|Зухр|полуден|дневн|Восход|Иша|Икенде|Аср|ястү|namaz|prayer|Фаджр|Магриб|в мечетях|\.csv|\.json|mahashkala|hasavyurt|derbent|voshod|Махачкала|Дербент|Хасавюрт|\[\d\]',x,re.I)][:150]
        elif kind=='html':
            root=html.fromstring(body.decode('utf-8-sig',errors='replace'))
            def clean(x):return ' '.join(x.text_content().split())
            result['title']=[clean(x) for x in root.xpath('//h1|//title')]
            if k.startswith('cdum'):
                result['links']={clean(x):x.get('href') for x in root.xpath('//a[@href]') if re.search('202[67]',clean(x))}
                result['rows']=[[clean(c) for c in r.xpath('./td|./th')] for r in root.xpath('//tr[count(./td|./th)=7]') if len(clean(r))<=130]
                result['months']=[x.strip() for x in root.xpath('//text()') if x.strip() in 'Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()]
            elif k=='saratov':
                result['stamp']=root.xpath('//td[@id="today"]/a/@href')
                result['headers']=[clean(x) for x in root.xpath('//h2')]
                result['rows']=[[clean(c) for c in r.xpath('./td|./th')] for r in root.xpath('//table[@class="namaz_time"]//tr')]
            elif k=='moscow':
                result['rows']=[clean(x) for x in root.xpath('//tr') if re.search(r'Фаджр|Магриб|Зухр|Аср|Восход|Иша|закат',clean(x),re.I) and len(clean(x))<290]
                result['snippets']=list(dict.fromkeys(' '.join(re.sub('<[^>]+>',' ',y[0]).split()) for y in re.finditer(r'.{0,14}(?:Фаджр|Магриб|Зухр|Аср|Восход|Иша|закат).{1,110}',body.decode('utf-8-sig',errors='replace'),re.I|re.S)))[:22]
            elif k.startswith("dumrt"):
                result['links']={clean(x):x.get('href') for x in root.xpath('//a[@href]') if re.search(r'namaz|namas|time|намаз|вакыт|csv|pdf',str(x.get('href'))+clean(x),re.I)}
                result['scripts']=[e.get('src') for e in root.xpath('//script[@src]')][:35]
                result['text']=[x.strip()[:360] for x in root.xpath('//text()') if re.search(r'вакыт|намаз|Зухр|Фаджр|Аср|завершени|Казань|өйле|ӨЙЛӘ|Таң|Икенде|Кояш|12:00',x,re.I)][:80]
                result['extract']=[x.strip()[:400] for x in body.decode('utf-8-sig',errors='ignore').splitlines() if re.search(r'время намаза|тат\.?|полуденн|в мечетях|фаджр|зухр|12:00|\[\d\]|намаз вакыты|вакытлары|таң|икенде|зенит|Казань|вечерний|isha|jamagat|Аср',x,re.I)][:60]
                result['refs']=[x.strip()[:400] for x in body.decode('utf-8-sig',errors='ignore').splitlines() if re.search(r'\.csv|namaz_time|12:00|/netcat_files/391/638/',x,re.I)][:45]
            elif k.startswith("dag"):
                result['dagtext']=[l.strip()[:680] for l in body.decode('utf-8-sig',errors='ignore').splitlines() if re.search('hasavyurt|derbent|mahashkala|Махачкала|Дербент|Хасавюрт|json/namaz',l,re.I)][:12]
                result['towns']=[(x.get("value"),clean(x)) for x in root.xpath('//option') if re.search(r'дербент|махачкала|хасавюрт',clean(x),re.I)]
                result['links']=[x.get("src") for x in root.xpath('//script') if x.get('src') and not x.get('src').startswith('http')][:26]
        print(k,result['bytes'],len(result.get('rows',[])),str(result.get('title',''))[:100],flush=True)
    except Exception as e:
        result['error']=str(e)[:140]
        print(k,result['error'],flush=True)


snapshot('dumrt_page','https://dumrt.ru/ru/help-info/prayertime/','html')
snapshot('dumrt_tat','https://dumrt.ru/help-info/prayertime/','html')
snapshot('dumrt_js','https://dumrt.ru/netcat_template/template/dumrt/js/main.js','js')
snapshot('dag_inline','https://muftiyatrd.ru/vremya-namaza','html')
(raw/'data.json').write_text(json.dumps(data,ensure_ascii=False))
b=base64.b64encode(zlib.compress((raw/'data.json').read_bytes(),9)).decode()
print('RESULT',len(b),flush=True)
for i in range(0,len(b),4500):
    print('PYB64',i,b[i:i+4500],flush=True)
