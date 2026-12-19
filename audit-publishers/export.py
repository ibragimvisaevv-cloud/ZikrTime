"""Rehydrate independent publisher calendars from frozen evidence. No network calls.
Inputs raw/<run-id>/<artifact>/..., cal/daily.csv, app/.../prayer/alternatives/*.tsv.
Only compare after reading the raw publications, to prevent feeding app output into references.
"""
from pathlib import Path
from datetime import datetime, date, time, timedelta
from html import unescape
from collections import defaultdict, Counter
import openpyxl, csv, json, calendar, hashlib, re, traceback, os, sys
from bs4 import BeautifulSoup
from urllib.parse import urlsplit, parse_qs
from email.utils import parsedate_to_datetime
from functools import lru_cache

R=Path('raw')
B=R/'50534877431/rb-raw'
A=R/'50535010200/ru-local-archive'
T=R/'50535819297/ru-local-archive'
W=R/'50536426663/published-world'
O=Path('publisher-58')
O.mkdir(exist_ok=True)
events='fajr sunrise dhuhr asr maghrib isha'.split()
header=['id','date',*events,'source','url','file','kind','edition']
timeline={date(2026,1,1)+timedelta(days=i) for i in range(730)}|{date(2028,2,28)+timedelta(days=i) for i in range(3)}
def rows(p):
    with open(p, encoding='utf-8-sig', newline='') as h:
        yield from csv.DictReader(h)
def write(name, fields, data):
    with open(O/name,'w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h); w.writerow(fields); w.writerows(data)
def read(p):return json.loads(Path(p).read_bytes())
def norm(s):return ' '.join(s.split())
def tm(x):
    if isinstance(x,time):
        assert x.second==0 and x.microsecond==0
        return x.strftime('%H:%M')
    if isinstance(x,int):
        assert 0<=x<1440
        return f'{x//60:02d}:{x%60:02d}'
    s=norm(str(x)).replace('.',':')
    m=re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)(?::00)?',s)
    if not m:raise ValueError(s)
    return f'{int(m[1]):02d}:{m[2]}'
def minutes(s):return int(s[:2])*60+int(s[3:5])
def delta(x,y):return (minutes(x)-minutes(y)+720)%1440-720
def ordered(v):
    start,rise,noon,after,dusk,end=map(minutes,v)
    if start>=1200 and rise<720:start-=1440
    if end<360 and dusk>720:end+=1440
    return start<rise<noon<after<dusk<end
@lru_cache(maxsize=None)
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assets={}
def index(p,url='',utc='',expected=''):
    p=Path(p)
    sha=digest(p)
    if expected:assert sha==expected,(p,sha,expected)
    k=p.as_posix()
    if k not in assets:assets[k]=(url,utc,p.stat().st_size,sha,('verified' if expected else 'actual_sha256'))
    return k
ref={}
supplement={}
incomplete=[]
rejected=[]
exceptions=[]
seen=Counter()
publisher_counts=Counter()
def put(city,day,values,src,url,path,kind,edition='main',target=ref):
    assert isinstance(day,date) and not isinstance(day,datetime)
    if day not in timeline:return
    assert len(values)==6 and edition in ('main','alt') and url.startswith(('https://','http://')),(city,day,values,edition,url)
    vals=[tm(x) for x in values]
    key=(city,day.isoformat(),edition)
    base=[city,day.isoformat(),*vals,src,url,index(path,url),kind,edition]
    if not ordered(vals):
        rejected.append(base+['нарушен порядок событий'])
        return
    if target is supplement:key=(*key,src)
    if key in target:
        assert target[key][2:8]==vals,('conflicting publication',key,target[key][2:8],vals)
        seen[src]+=1
        return
    target[key]=base
    if target is ref:publisher_counts[src]+=1
def run(fn):
    before=len(ref)
    try:fn()
    except Exception as e:
        print('PROBLEM',fn.__name__,type(e).__name__,str(e)[:280],flush=True)
        traceback.print_exc()
        exceptions.append([fn.__name__,str(e)[:350]])
    print('READ',fn.__name__,len(ref)-before,flush=True)
@run
def bashkortostan():
    d=read(B/'evidence.json')
    index(B/'evidence.json')
    assert len(d['days'])==480
    for slug,val in d['days'].items():
        city,ym=slug.rsplit('_',1)
        p=B/(slug+'.json')
        info=d['meta'][slug]
        index(p,info['url'],info['utc'],info['sha256'])
        raw=read(p)
        qs=parse_qs(urlsplit(info['url']).query)
        year,month=map(int,ym.split('-'))
        assert info['status']==200 and raw['cityName']==qs['cityName'][0]
        assert raw['year']==year==int(qs['year'][0]) and raw['month']==month==int(qs['month'][0])
        assert len(raw['prayerTimes'])==calendar.monthrange(year,month)[1]==len(val)
        for day,row in enumerate(raw['prayerTimes'],1):
            values=[tm(row[field]) for field in events]
            assert [minutes(x) for x in values]==val[day-1]
            put(city,date(year,month,day),values,'ДУМ Республики Башкортостан',info['url'],p,'год и месяц в ответе API')
@run
def dagestan():
    for city in ('khasavyurt','derbent','makhachkala'):
        p=A/(city+'.json')
        data=read(p)
        info=read(A/'data.json')[city]
        index(p,info['url'],info['utc'],info['sha256'])
        assert len(data)==365
        for num,obj in enumerate(data):
            put(city,date(2026,1,1)+timedelta(days=num),[obj[k] for k in ('namaz_1','voshod','namaz_2','namaz_3','namaz_4','namaz_5')],'Муфтият Республики Дагестан',info['url'],p,'365 позиций без года')
@run
def tatarstan():
    for k in ['kzn26','kzn27']:
        info=read(T/'data.json')[k];p=T/(k+'.xlsx')
        index(p,info['url'],info['utc'],info['sha256'])
        wb=openpyxl.load_workbook(p,read_only=True,data_only=True)
        r=iter(wb.worksheets[0].iter_rows(max_row=367,values_only=True))
        next(r)
        h=next(r)
        assert [x.strip() for x in h[2:10]]==['Завершение сухура','Совершается в мечетях','Восход солнца','Зенит','Зухр','Аср','Магриб','Иша'],h
        for n,row in enumerate(r):
            assert row[0].strip()=='Казань'
            day=(row[1] if isinstance(row[1],datetime) else datetime.strptime(row[1].strip(),'%d.%m.%Y')).date()
            assert day==date(int('20'+k[-2:]),1,1)+timedelta(days=n)
            put('kazan',day,[row[j] for j in (2,4,6,7,8,9)],'ДУМ Республики Татарстан',info['url'],p,'XLSX по дате строки, граница сухура, опубликованный Зухр')
        wb.close()


@run
def cdum():
    cities={"astrakhan":"Астрахань","cheboksary":"Чебоксары","chelyabinsk":"Челябинск","izhevsk":"Ижевск","kazan":"Казань","khabarovsk":"Хабаровск","kirov":"Киров","kurgan":"Курган","moscow":"Москва","orenburg":"Оренбург","penza":"Пенза","perm":"Пермь","rostov_on_don":"Ростов-на-Дону","saint_petersburg":"Санкт-Петербург","salekhard":"Салехард","samara":"Самара","ulyanovsk":"Ульяновск","volgograd":"Волгоград","yekaterinburg":"Екатеринбург","yoshkar_ola":"Йошкар-Ола"}
    wds='Пн Вт Ср Чт Пт Сб Вс'.split()
    from lxml import html
    for city,name in cities.items():
        key='cdum_'+city
        folder=(R/'50535551830') if city=='kazan' else A
        info=read(folder/'data.json')[key]
        p=folder/(key+'.html')
        index(p,info['url'],info['utc'],info['sha256'])
        assert name in info['title'] and any(name in label and '2026' in label for label in info['links']),(city,info['title'])
        root=html.fromstring(p.read_text(encoding="utf-8-sig"))
        rows=[[norm(td.text_content()) for td in tr.xpath('./td|./th')] for tr in root.xpath('//tr[count(./td|./th)=7]') if len(norm(tr.text_content()))<=130]
        assert rows==info['rows']
        blocks=[]
        for start in range(0,len(rows),377):
            group=rows[start:start+377]
            if len(group)!=377 or any(group[1][0].startswith(x) for x in ('1 Пн','1 Вт','1 Ср','1 Пт','1 Сб','1 Вс')):continue
            entries=[r for r in group if r[0]!='Дата']
            if len(entries)!=365:continue
            if not all(r[0].split()[0]==str(day.day) for ii,r in enumerate(entries) for day in [date(2026,1,1)+timedelta(days=ii)]):continue
            blocks.append(entries)
        assert len(blocks)>0 and all(b==blocks[0] for b in blocks[1:]),(city,len(blocks))
        for n,row in enumerate(blocks[0]):
            day=date(2026,1,1)+timedelta(days=n)
            assert wds[day.weekday()].lower() in row[0].lower(),(city,day,row[0])
            vals=[norm(x).strip('* ').replace('\u200b','') for x in row[1:]]
            note='календарь ЦДУМ на 2026 год'
            if '*' in str(row):note+=' · пометка издателя *'
            put(city,day,vals,'ЦДУМ России',info['url'],p,note,'alt' if city in ('moscow','kazan') else 'main')
@run
def sajda():
    names={"nalchik":"Нальчик","naryan_mar":"Нарьян-Мар","nazran":"Назрань","novosibirsk":"Новосибирск","omsk":"Омск","orel":"Орёл","petropavlovsk_kamchatsky":"Петропавловск-Камчатский","petrozavodsk":"Петрозаводск","pskov":"Псков","ryazan":"Рязань","saransk":"Саранск","smolensk":"Смоленск","stavropol":"Ставрополь","syktyvkar":"Сыктывкар","tambov":"Тамбов","tomsk":"Томск","tula":"Тула","tver":"Тверь","tyumen":"Тюмень","ulan_ude":"Улан-Удэ","velikiy_novgorod":"Великий Новгород","vladikavkaz":"Владикавказ","vladimir":"Владимир","vladivostok":"Владивосток","vologda":"Вологда","voronezh":"Воронеж","yakutsk":"Якутск","yaroslavl":"Ярославль","yuzhno_sakhalinsk":"Южно-Сахалинск"}
    dates={"nalchik":"2026-12-19T20:39:33.976352+00:00","naryan_mar":"2026-12-19T20:39:38.300914+00:00","nazran":"2026-12-19T20:39:41.756252+00:00","novosibirsk":"2026-12-19T20:39:45.293375+00:00","omsk":"2026-12-19T20:39:48.503821+00:00","orel":"2026-12-19T20:39:52.728219+00:00","petropavlovsk_kamchatsky":"2026-12-19T20:39:56.660426+00:00","petrozavodsk":"2026-12-19T20:40:03.919220+00:00","pskov":"2026-12-19T20:40:08.214865+00:00","ryazan":"2026-12-19T20:40:12.628337+00:00","saransk":"2026-12-19T20:40:15.823337+00:00","smolensk":"2026-12-19T20:40:20.650772+00:00","stavropol":"2026-12-19T20:40:24.612692+00:00","syktyvkar":"2026-12-19T20:40:28.309225+00:00","tambov":"2026-12-19T20:40:31.930856+00:00","tomsk":"2026-12-19T20:40:36.422254+00:00","tula":"2026-12-19T20:40:41.194026+00:00","tver":"2026-12-19T20:40:45.273892+00:00","tyumen":"2026-12-19T20:40:48.513343+00:00","ulan_ude":"2026-12-19T20:40:52.498791+00:00","velikiy_novgorod":"2026-12-19T20:40:56.136840+00:00","vladikavkaz":"2026-12-19T20:41:00.066079+00:00","vladimir":"2026-12-19T20:41:05.126232+00:00","vladivostok":"2026-12-19T20:41:08.742321+00:00","vologda":"2026-12-19T20:41:12.402813+00:00","voronezh":"2026-12-19T20:41:16.805433+00:00","yakutsk":"2026-12-19T20:41:20.645659+00:00","yaroslavl":"2026-12-19T20:41:24.834501+00:00","yuzhno_sakhalinsk":"2026-12-19T20:41:28.268660+00:00"}
    for p in (R/'50537031691/Public-calendar-evidence').glob('*.sajda.txt'):
        lines=p.read_text().splitlines()
        assert '2026-12' in lines[0]
        city=p.name.split('.')[0]
        assert 'Время намаза в '+names[city]+',' in lines[1] and 'декабрь 2026' in lines[1]
        assert lines[0].startswith('https://sajda.com/') and lines[0].endswith('/2026-12')
        index(p,lines[0],dates[city])
        for ln in lines:
            if not ln.startswith('декабрь '):continue
            cols=ln.split('|')
            d=date(2026,12,int(cols[0].split()[-1]))
            assert len(cols)>=8
            if not all(re.fullmatch(r'\d{1,2}:\d\d',e) for e in cols[2:8]):
                incomplete.append([city,d.isoformat(),*cols[2:8],'Sajda',lines[0],index(p,lines[0]),'месяц с неполным набором событий','main','нет одного или нескольких значений'])
                continue
            put(city,d,cols[2:8],'Sajda',lines[0],p,'публичный сервис, метод и Аср в снимке не указаны',target=supplement)


@run
def moscow():
    p=A/'moscow.html'
    src=read(A/'data.json')['moscow']
    index(p,src['url'],src['utc'],src['sha256'])
    page=norm(BeautifulSoup(p.read_bytes(),'html.parser').get_text(" ",strip=True))
    clocks=[re.search(label+r'\s*(\d{1,2}:\d\d)',page,re.I)[1]for label in ['Фаджр','Шурук','Зухр','Аср','Магриб','Иша']]
    from zoneinfo import ZoneInfo
    d=parsedate_to_datetime(src['date']).astimezone(ZoneInfo('Europe/Moscow')).date()
    put('moscow',d,clocks,'ДУМ РФ',src['url'],p,'время со страницы в момент HTTP Date, дата отклика',target=supplement)
@run
def saratov():
    p=A/'saratov.html'
    src=read(A/'data.json')['saratov']
    index(p,src['url'],src['utc'],src['sha256'])
    soup=BeautifulSoup(p.read_bytes(),'html.parser')
    assert 'Декабрь 2026' in norm(soup.get_text(' ',strip=True))
    for tr in soup.select('table.namaz_time tr'):
        fields=[norm(tag.get_text(' ',strip=True)) for tag in tr.find_all("td")]
        if len(fields)!=9 or not fields[0].isdigit():continue
        d=date(2026,12,int(fields[0]))
        put('saratov',d,fields[3:],'ДУМ Саратовской области',src['url'],p,'таблица за декабрь 2026')
@run
def vladimir():
    labels='Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()
    for p in (R/'50536665575/Public-calendar-evidence').glob('vlad-*.txt'):
        _,y,m=p.stem.split('-')
        parts=p.read_text().splitlines()
        assert parts[0]==str(['Владимир (мечеть)',labels[int(m)-1],y]),parts[0]
        for ln in parts[2:]:
            vals=ln.split('\t')
            if len(vals)!=7 or not re.match(r'\d+\s',vals[0]):continue
            d=date(int(y),int(m),int(vals[0].split()[0]))
            put('vladimir',d,vals[1:],'Соборная мечеть Владимира',parts[1],p,'проверен выбранный город, месяц и год, 16° / 15°, Аср 1')
@run
def far_east():
    p=R/'50536469565/northru-sources/far-confirm.json'
    groups={'Биробиджан':'birobidzhan','Южно-Сахалинск':'yuzhno_sakhalinsk','Благовещенск':'blagoveshchensk','Хабаровск':'khabarovsk'}
    for ru,value in read(p).items():
        if ru not in groups:continue
        assert '1448 · '+ru in value
        for line in value.splitlines():
            if not re.match(r'\d\d\.12 · ',line):continue
            day=date(2026,12,int(line[:2]))
            vals=line.split('\t')[1:]
            put(groups[ru],day,vals,'ДУМ Дальнего Востока','https://dumdv.ru/namaz.html',p,'местная дата города, декабрь 2026, 18° / 18°, Аср 2',target=(supplement if ru=='Хабаровск' else ref))
@run
def nizhny():
    p=A/'nn2026.pdf'
    src=read(A/'data.json')['nn2026']
    index(p,src['url'],src['utc'],src['sha256'])
    from pypdf import PdfReader
    book=PdfReader(p)
    mo='Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()
    for mn in range(1,13):
        text=book.pages[mn+1].extract_text()
        assert text.startswith(mo[mn-1]+', 2026')
        for line in text.splitlines():
            line=re.sub('^Cр ', 'Ср ', line)
            if not re.match(r'^(?:Пн|Вт|Ср|Чт|Пт|Сб|Вс)\s+\d{1,2}\s',line):continue
            timecells=re.findall(r'(?<!\d)\d{2}:\d{2}(?!\d)',line)
            if len(timecells)!=7:continue
            day=date(2026,mn,int(line.split()[1]))
            assert line[:2]=='Пн Вт Ср Чт Пт Сб Вс'.split()[day.weekday()]
            put('nizhny_novgorod',day,[timecells[j]for j in (0,1,3,4,5,6)],'ДУМ Нижегородской области',src['url']+f'#page={mn+2}',p,'PDF 2026, колонка Зухр без зенита')


@run
def annual_gregorian():
    for slug,suffix in [('mecca','makkah'),('medina','madinah')]:
        p=R/'50537000456/published-world'/('annual_'+slug+'2026.json')
        data=read(p)
        assert len(data)==365
        for n,r in enumerate(data):
            d=date(2026,1,1)+timedelta(days=n)
            assert d==datetime.strptime(r[1]+' 2026','%b %d %Y').date(),r
            assert d.strftime('%A')==r[0].removesuffix(' Today'),(d,r)
            if ' Today' in r[0]:assert d==date(2026,12,19)
            vals=[datetime.strptime(t.strip(),'%I:%M %p').time() for t in r[3:]]
            put(slug,d,vals,'Umm al-Qura','https://ummulqura.org.sa/en/prayer-times/'+suffix,p,'годовая выгрузка на 2026 год, григорианская дата')
@run
def nyc():
    p=R/'50536004960/published-world/nyc.json'
    for url,table in read(p).items():
        query=parse_qs(urlsplit(url).query)
        year,month=int(query['year'][0]),int(query['month'][0])
        if year not in (2026,2027):continue
        for row in table:
            if not re.match(r'\d{1,2} [A-Za-z]{3} \d{4}',row[0]):continue
            day=datetime.strptime(row[0],'%d %b %Y').date()
            assert (day.year,day.month,day.strftime('%A'))==(year,month,row[1]),row
            put('new_york',day,[datetime.strptime(norm(v),'%I:%M %p').time() for v in row[2:]],'Islamic Cultural Center of New York',url,p,'месячная таблица на дату строки')
@run
def elm():
    p=W/'elm.json'
    data=read(p)
    assert len(data)==730
    for row in data:
        day=datetime.strptime(row[0],'%d/%m/%Y').date()
        assert len(row)==16,row
        def afternoon(idx):
            v=minutes(tm(row[idx]))
            if v<11*60:v+=720
            return v
        assert afternoon(9)<afternoon(10)
        for ed,idx,src in [('main',9,'Mithl 1'),('alt',10,'Mithl 2')]:
            values=[row[5],row[4],afternoon(7),afternoon(idx),afternoon(12),afternoon(14)]
            put('london',day,values,'East London Mosque · '+src,'https://www.eastlondonmosque.org.uk/prayer-times',p,'начало интервала, Аср '+src,ed)
@run
def diyanet():
    months='Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split()
    ids={'ankara':9206,'istanbul':9541,'bursa':9335,'berlin':11002,'amsterdam':13976,'paris':13382}
    for city,code in ids.items():
        p=W/f'di_{city}.json'
        for row in read(p):
            if row[0]=='Miladi Tarih':continue
            n,m,y,w=row[0].split()
            d=date(int(y),months.index(m)+1,int(n))
            assert w=='Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar'.split()[d.weekday()]
            put(city,d,row[2:],'Diyanet','https://namazvakitleri.diyanet.gov.tr/tr-TR/'+str(code),p,'григорианская дата, общие для 3 таблиц даты сверены')
@run
def central_asia():
    kz={'aktobe':'Ақтөбе қаласы','almaty':'Алматы қаласы','astana':'Астана қаласы','atyrau':'Атырау қаласы','karaganda':'Қарағанды қаласы','shymkent':'Шымкент қаласы','taraz':'Тараз қаласы','turkistan':'Түркістан қаласы'}
    kg={'bishkek':1,'osh':2,'karakol':7,'jalal_abad':42}
    for base in [R/'50535562617',R/'50536029955/CA-official-data']:
        lookup={r['id']:r for r in rows(base/'metadata.csv')}
        for p in sorted(base.glob('*.json')):
            m=re.fullmatch(r'([a-z_]+)(20\d\d)(?:-\d\d-\d\d)?',p.stem)
            if not m or m[1] not in {**kz,**kg}:continue
            city,year=m[1],int(m[2])
            info=lookup[p.stem]
            index(p,info['url'],info['utc'],info['sha256'])
            v=read(p)
            if city in kz:
                assert v['city']==kz[city] and v['year']==year,p
                data=v['result']
                src='ДУМ Казахстана'
            else:
                assert v['id']==kg[city]
                if city=='jalal_abad':assert v['title']=='Манас г.' and v['region']['id']==8
                data=v['prayertimes']
                src='ДУМ Кыргызстана'
            for r in data:
                d=date.fromisoformat(r['Date']) if city in kz else datetime.strptime(r['date'],'%d-%m-%Y').date()
                if d.year!=year:continue
                put(city,d,[r[k] for k in events],src,info['url'],p,'API, идентификатор населённого пункта и дата строки')
@run
def tajikistan():
    year=2026
    f=R/'50535562617/tj.html'
    docs=[f]+sorted((R/'50536029955/CA-official-data').glob('dushanbe-2026-*.html'))
    assert len(docs)==12
    note=norm(BeautifulSoup(f.read_bytes(),'html.parser').get_text(' ',strip=True))
    ahead,behind=note.split('которые по времени отстают от времени города Душанбе:')
    offsets={'dushanbe':0}
    for name,key in [('Истаравшан','istaravshan'),('Куляб','kulob'),('Худжанд','khujand'),('Харог','khorog'),('Кургантюбе','bokhtar')]:
        loc=behind if name in behind else ahead
        n=int(re.search(re.escape(name)+r' - (\d+) минут',loc)[1])
        offsets[key]=n if loc==behind else -n
    print('OFFSETS',offsets)
    for p in docs:
        info=next(x for x in rows(p.parent/'metadata.csv') if x['id']==p.stem)
        index(p,info['url'],info['utc'],info['sha256'])
        soup=BeautifulSoup(p.read_bytes(),'html.parser')
        for tr in soup.select('tr'):
            fields=[norm(tag.get_text(' ',strip=True)) for tag in tr.find_all("td")]
            if len(fields)!=9 or not re.fullmatch(r'\d\d\.\d\d\.\d{4}',fields[1]):continue
            d=datetime.strptime(fields[1],'%d.%m.%Y').date()
            assert d.year==year and d.month==(12 if p==f else int(p.stem[-2:]))
            clocks=[re.findall(r'\d{1,2}:\d\d',r) for r in fields[3:]]
            assert all(len(q)==2 for q in clocks)
            vals=[clocks[0][0],clocks[0][1],clocks[1][0],clocks[2][0],clocks[4][0],clocks[5][0]]
            for city,shift in offsets.items():
                url=info['url']
                origin='время Душанбе, издатель' if shift==0 else f'Душанбе {shift:+d} мин по примечанию издателя в raw/50535562617/tj.html'
                put(city,d,[(minutes(tm(t))+shift)%1440 for t in vals],'Маркази исломии Тоҷикистон',url,p,origin)


@run
def kabardino_balkaria():
    from pypdf import PdfReader
    p=R/'50550332911/2026.pdf'
    info=read(p.parent/'metadata.json')
    assert info['sha256']=='3276f1f302e364d0a92fdf01438abeb713434649ec834048d46156675521758c'
    index(p,info['url'],info['utc'],info['sha256'])
    book=PdfReader(p)
    assert len(book.pages)==12
    mo='ЯНВАРЬ ФЕВРАЛЬ МАРТ АПРЕЛЬ МАЙ ИЮНЬ ИЮЛЬ АВГУСТ СЕНТЯБРЬ ОКТЯБРЬ НОЯБРЬ ДЕКАБРЬ'.split()
    for mn,pg in enumerate(book.pages,1):
        content=pg.extract_text()
        assert '2026' in content and mo[mn-1] in content.upper().replace(' ','') and 'КБР' in content,content[:149]
        present=set()
        for row in content.splitlines():
            row=norm(row)
            if not re.match(r'\d{1,2}\s',row):continue
            bits=re.findall(r'(?<!\d)\d{2}:\d{2}(?!\d)',row)
            if len(bits)!=6:
                print('WARNING incomplete KBR',mn,row[:155])
                continue
            d=date(2026,mn,int(row.split()[0]))
            assert row.split()[1].replace('C','С')=='Пн Вт Ср Чт Пт Сб Вс'.split()[d.weekday()],row
            put('nalchik',d,bits,'ДУМ Кабардино-Балкарской Республики',info['url']+f'#page={mn}',p,'PDF на 2026 г. по КБР, общий республиканский календарь')
            present.add(d.day)
        if len(present)!=calendar.monthrange(2026,mn)[1]:
            print('WARNING missing day in KBR',mn,set(range(1,calendar.monthrange(2026,mn)[1]+1))-present)

# Dated JPGs were independently read, left to right, prior to comparison.
@run
def checked_images():
    for city,month,source,url,file,sha in [
      ('tyumen',11,'ДУМ Тюменской области','https://www.al-hakk.ru/namaz/','50536665575/Public-calendar-evidence/tyumen-11.jpg','807e39b77a8a19c0dcc3e26cac8c0568e9f00e7cfb75b6e26989a46169688ee5'),
      ('tyumen',12,'ДУМ Тюменской области','https://www.al-hakk.ru/namaz/','50536665575/Public-calendar-evidence/tyumen-12.jpg','2e178a3d25d3a6160691b06f69d48a57e18ea9ed1a359d5bbadc7d4f95592b80'),
      ('kemerovo',12,'ДУМ Кемеровской области','https://www.42islam.ru/raspisanie.html','50536291599/northru-sources/kemerovo.jpg','7e11c71d7cab49f6b06fa5e8056b1724cfdcafb1fa9695465d557834e88066df')]:
        p=R/file
        index(p,url,'',sha)
        lines=Path('audit-publishers/visual',f'{city}{month}.txt').read_text().splitlines()
        assert len(lines)==calendar.monthrange(2026,month)[1]
        for j,s in enumerate(lines,1):
            values=[a[:2]+':'+a[2:] for a in s.split()]
            put(city,date(2026,month,j),values,source,url,p,'визуальное чтение исходного JPEG за месяц')


@run
def chechnya():
    import shutil
    from zoneinfo import ZoneInfo
    paper=R/'155927522001'
    m=R/'155925580898'
    meta={e['key']:e for e in read(m/'requests.json')}
    zori=next(e for e in read(paper/'requests.json') if e['key']=='zori-islam-1-2026')
    dig=zori['sha256']
    assert dig=='be4d601cbbfef07c1eec025f7dfc64963413a8a3063e3c07cbcc1dcf4773a5a1'
    link=zori['url']+'#page=4'
    index(paper/'p4.png',link,zori['at'],'08612b693fb514275780089442c9f30733bae53920ed5ed94880d571885ee0c1')
    index(paper/'positions-page-4.json',link,zori['at'])
    out=O/'print'
    out.mkdir(exist_ok=True)
    mirror={}
    for city in ('grozny','gudermes'):
        for mon in range(1,13):
            stamp=f'{city}-2026-{mon:02d}'
            p=m/(stamp+'.json')
            info=meta[stamp]
            index(p,info['url'],info['at'],info['sha256'])
            v=read(p)
            assert v['city']==city and v['year']==2026 and v['month']==mon and len(v['data'])==calendar.monthrange(2026,mon)[1]
            for day,r in enumerate(v['data'],1):
                d=date(2026,mon,day)
                assert date.fromisoformat(r['date'])==d
                vals=[tm(r[k])for k in events]
                put(city,d,vals,'Assolat',info['url'],p,'посредник для сопоставления с печатным выпуском',target=supplement)
                mirror[city,d]=vals
    cols=[[96,134,170,207,246,286],[366,404,438,469,508,552],[628,667,704,741,780,820],[902,940,973,1004,1043,1088]]
    positions=read(paper/'positions-page-4.json')
    manual={"02-08/sunrise":"07:02","02-09/sunrise":"07:01","02-24/sunrise":"06:39","02-25/sunrise":"06:38","02-26/sunrise":"06:36","02-27/sunrise":"06:34","02-28/sunrise":"06:32","03-11/fajr":"05:02","03-12/fajr":"05:01","03-14/sunrise":"06:08","03-15/sunrise":"06:06","03-16/sunrise":"06:04","03-17/sunrise":"06:02","03-18/sunrise":"06:01","04-09/fajr":"04:06","04-11/fajr":"04:02","04-16/sunrise":"05:09","04-17/sunrise":"05:07","04-18/sunrise":"05:06","04-19/sunrise":"05:04","05-01/asr":"16:02","05-01/dhuhr":"12:30","05-01/fajr":"03:23","05-01/isha":"20:35","05-01/maghrib":"19:02","05-01/sunrise":"04:46","05-06/maghrib":"19:08","05-09/fajr":"03:09","05-12/fajr":"03:03","05-14/fajr":"03:00","05-30/fajr":"02:38","06-12/sunrise":"04:11","07-09/sunrise":"04:20","07-10/sunrise":"04:21","07-11/sunrise":"04:21","07-12/sunrise":"04:22","07-13/sunrise":"04:23","07-14/sunrise":"04:24","07-15/sunrise":"04:25","07-16/sunrise":"04:25","07-17/sunrise":"04:26","07-18/sunrise":"04:27","07-19/sunrise":"04:28","07-20/sunrise":"04:29","07-23/fajr":"03:01","07-24/fajr":"03:03","07-26/fajr":"03:06","07-27/fajr":"03:07","07-28/fajr":"03:09","09-06/fajr":"04:09","10-12/sunrise":"06:03","11-20/fajr":"05:38","12-02/sunrise":"07:08","12-13/fajr":"06:00","12-14/fajr":"06:00","12-15/fajr":"06:01","12-16/fajr":"06:02","12-19/fajr":"06:03","12-24/fajr":"06:06","12-25/fajr":"06:06","12-26/fajr":"06:07","12-27/fajr":"06:07","12-28/fajr":"06:07"}
    disagreements=[]
    cells=[]
    mismatches=[]
    for mon in range(1,13):
        row,col=divmod(mon-1,4)
        top=[218,635,1045][row]
        end=[615,1027,1445][row]
        ys=sorted(y for x,y,z in positions if abs(x-cols[col][2])<10 and top<y<end)
        assert len(ys)==calendar.monthrange(2026,mon)[1]
        for j,y in enumerate(ys,1):
            d=date(2026,mon,j)
            vals=[]
            for pos,x in enumerate(cols[col]):
                q=[z for xx,yy,z in positions if abs(xx-x)<10 and abs(yy-y)<5.7]
                raw=''.join(q)
                rendered=''
                if len(q)==1 and re.fullmatch(r'\d{1,2}:?\d{2}',raw):
                    v=raw.replace(':','')
                    rendered=tm(v[:-2]+':'+v[-2:])
                key=d.strftime('%m-%d')+'/'+events[pos]
                source='визуально' if key in manual else 'позиции PDF'
                val=manual.get(key,rendered)
                if not val:
                    raise ValueError(f'нечитаемая ячейка {key}')
                if val!=mirror['grozny',d][pos]:
                    mismatches.append([d,events[pos],val,mirror['grozny',d][pos]])
                if val!=rendered:disagreements.append([key,raw,val])
                cells.append([d,events[pos],x,y,raw,val,source])
                vals.append(val)
            for city in ('grozny','gudermes'):
                put(city,d,vals,'ДУМ ЧР · «Зори ислама», 08.01.2026 №1 (593), стр. 4',link,paper/'p4.png','расписание Чеченской Республики на 2026 г., координаты PDF и визуальная проверка')
    assert {d.isoformat() for d,_,_,_ in mismatches}=={'2026-03-16','2026-05-01','2026-06-12','2026-11-20'}
    assert len(disagreements)==55
    print('RECOVERED print',len(cells),'manual',len(manual),'corrected',len(disagreements),'disagreements vs mirror',mismatches[:75])
    diff_mirror=[]
    for (city,d),values in sorted(mirror.items()):
        for event,primary,observation in zip(events,ref[city,d.isoformat(),'main'][2:8],values,strict=True):
            if primary!=observation:
                diff_mirror.append([city,d,event,primary,observation,delta(observation,primary)])
    write('print/assolat-vs-print.csv',['id','date','event','printed','assolat','assolat_minus_print'],diff_mirror)
    print("READ Assolat differences",len(diff_mirror),Counter(i[0] for i in diff_mirror))
    write('print/cells.csv',['date','event','x','y','pdf_text','verified','method'],cells)
    write('print/visual.csv',['key','text_layer','visible'],disagreements)
    write('print/mirror.csv',['date','field','printed','assolat_grozny'],mismatches)
    widget=read(paper/'dum.json')
    mosque=json.loads(read(paper/'mosque.json'))
    assert 'Времена Намазов в Грозном' in widget and mosque.get('status')=='OK'
    places={r['key']:r for r in read(paper/'requests.json')}
    for title,key,clocks in [('ДУМ ЧР','dum',re.findall(r'\d\d:\d\d',widget)),('Сердце Чечни','mosque',[r['time'] for r in mosque['times']])]:
        src=places[key]
        index(paper/(key+'.json'),src['url'],src['at'])
        day=parsedate_to_datetime(src['server']).astimezone(ZoneInfo('Europe/Moscow')).date()
        assert day==date(2026,12,19)
        assert clocks==ref['grozny',day.isoformat(),'main'][2:8],(title,clocks)
        put('grozny',day,clocks,title,src['url'],paper/(key+'.json'),'ежедневное время в момент HTTP Date',target=supplement)


# End of reference extraction. Nothing above depends on time values exported by the app.
base_id="f25238fd106ff179afc6f06f7112f6c745418af7"
assert Path("cal/version.txt").read_text().strip()==base_id
app={}
all_dates={}

for x in rows('cal/daily.csv'):
    k=x['id'],x['date'],'main'
    assert k not in all_dates,k
    all_dates[k]=x
    if x['source']!='CALC':app[k]=[x[e]for e in events]
assert len(app)==40896,len(app)
assert len(set(k[0]for k in all_dates))==146,len(set(k[0]for k in all_dates))
print('READ Android',base_id,len(all_dates),digest("cal/daily.csv"))
for p in Path("app/src/main/assets/prayer/alternatives").glob("*.tsv"):
    for ln in p.read_text().splitlines():
        if not ln or ln.startswith('#'):continue
        name,dt,*times=ln.split('\t')
        k=name,dt,'alt'
        assert len(times)==6 and k not in app
        app[k]=times
assert len(app)==42356,len(app)
cmp_fields=header+['android_'+x for x in events]+['delta_'+x for x in events]+['result']
source_only=[]
exact=[]
undated=[]
errors=[]
for k,v in sorted(ref.items()):
    x=app.get(k)
    if not x:
        source_only.append(v+['нет в основной или альтернативной выгрузке'])
        continue
    error=[delta(a,b) for a,b in zip(x,v[2:8],strict=True)]
    y=v+x+error
    if any(error):errors.append(y+['mismatch'])
    elif v[11]=='365 позиций без года':undated.append(y+['exact_position_year_unknown'])
    else:exact.append(y+['exact'])
missing=sorted(set(app)-set(ref))
total=Counter((k[-1],k[0]) for k in missing)
print("TOTAL",len(app),len(ref),len(exact),len(undated),len(rejected),len(errors),len(supplement),len(source_only))
print("GROUP",publisher_counts)
print("MISSING",len(missing),total)
print("MISMATCH",Counter((v[0],v[8]) for v in errors))
for x in errors[:7]:print('SAMPLE',x[:9],x[13:25])
print("ISSUE rejected",Counter(x[0] for x in rejected))
print('ISSUE conflicts',len(source_only),source_only[:1])
print('ISSUE duplicate observations',seen)
write('publishers.csv',header,[v[:13] for v in exact])
write('unconfirmed-year.csv',header,[v[:13] for v in undated])
write('comparison.csv',cmp_fields,sorted(exact+undated+errors))
write('mismatches.csv',cmp_fields,errors)
write('rejected.csv',header+['reason'],rejected+source_only)
print('ISSUE partial',len(incomplete),Counter(x[0] for x in incomplete))
write('incomplete.csv',header+['reason'],incomplete)
write('supplementary.csv',header,sorted(supplement.values()))
supp_comp=[]
for k,v in sorted(supplement.items()):
    x=all_dates.get(k[:3])
    if not x:
        supp_comp.append(v+['']*13+['no_app_date'])
        continue
    values=[x[e]for e in events]
    dif=[delta(a,b) for a,b in zip(values,v[2:8],strict=True)]
    supp_comp.append(v+[x['source'],*values,*dif,'different' if any(dif) else 'equal'])
write('supplementary-comparison.csv',header+['app_source']+cmp_fields[13:],supp_comp)
print("READ Supplement",Counter((v[8],v[-1])for v in supp_comp))
write('sajda.csv',header+['status'],sorted([v+['complete'] for v in supplement.values() if v[8]=='Sajda']+[v for v in rejected+incomplete if v[8]=='Sajda']))
write('missing.csv',['id','date','edition'],missing)
write('sources.csv',['file','url','utc','bytes','sha256','digest_status'],[(k,*v) for k,v in sorted(assets.items())])
write('exceptions.csv',['group','detail'],exceptions)
info={'android_sha':base_id,'daily_sha256':digest('cal/daily.csv'),'daily_rows':len(all_dates),'app':len(app),'primary_dated_exact':sum(x[12]=='main'for x in exact),'alternate_dated_exact':sum(x[12]=='alt'for x in exact),'position_no_year':len(undated),'not_comparable':len(rejected)+len(source_only),'mismatches':len(errors),'additional':len(supplement),'incomplete':len(incomplete),'missing':len(missing),'exceptions':len(exceptions),'missing_groups':{str(k):v for k,v in total.items()},'by_publisher':dict(publisher_counts)}
(O/'totals.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
if exceptions:raise AssertionError(exceptions)
assert len(incomplete)==16 and len(rejected)==16
assert len(supplement)==1640 and len([v for v in supplement.values() if v[8]=='Sajda'])==876
assert all(v[0]=='naryan_mar' for v in incomplete)
assert Counter(v[0] for v in rejected)=={'salekhard':9,'naryan_mar':7}
assert seen=={'Diyanet':120}
if errors or source_only:raise AssertionError("Mismatched or unregistered data")

import shutil
for rid in ['50535551830','50535562617','50550332911','155927522001','155925580898']:
    root=R/rid
    assert root.is_dir()
    selected=[p for p in root.iterdir() if p.as_posix() in assets or p.name in ('requests.json','metadata.csv','data.json','metadata.json','times-page-4.txt')]
    (O/root).mkdir(parents=True,exist_ok=True)
    for p in sorted(selected):
        assert p.is_file()
        shutil.copyfile(p,O/p)
        assert digest(p)==digest(O/p)
    print("READ",rid,len(selected),sum(p.stat().st_size for p in selected))
assert len(missing)==30 and all(c=='saratov' and d.startswith('2026-11-') and e=='main' for c,d,e in missing)
assert len(exact)==41231 and len(undated)==1095
