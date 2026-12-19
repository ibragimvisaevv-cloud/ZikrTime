from pathlib import Path
import base64,zlib,urllib.request as req, urllib.parse as parse,urllib.error as err
import re,csv,json,hashlib,time,datetime as dt,io,sys
raw=Path("snapshots");raw.mkdir(exist_ok=True)
out=Path("review/ca");out.mkdir(exist_ok=True,parents=True)
pub=[];meta=[];issues=[];notes={};blocked=set();cache={};last={}
ss='fajr sunrise dhuhr asr maghrib isha'.split()
def fetch(key,url,kind="json",form=None):
    host=parse.urlsplit(url).netloc
    if host in blocked:return None
    cachekey=(url,str(form))
    if cachekey in cache:return cache[cachekey]
    time.sleep(max(0,2.1-(time.monotonic()-last.get(host,0))))
    ts=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    try:
        with req.urlopen(req.Request(url,data=parse.urlencode(form).encode() if form else None,headers={'User-Agent':'ZikrTime public prayer calendar review 1.0','Accept':'application/json' if kind=='json' else 'text/html'}),timeout=15) as rs:
            b=rs.read(4000000)
            meta.append([key,url,ts,rs.status,rs.url,len(b),hashlib.sha256(b).hexdigest()])
            (raw/(key+'.'+kind)).write_bytes(b)
        s=b.decode('utf-8-sig')
        v=json.loads(s) if kind=='json' else s
        cache[cachekey]=v
        print(key,len(b),flush=True)
        return v
    except Exception as e:
        if isinstance(e,err.HTTPError) and e.code in (429,403):blocked.add(host)
        issues.append([key,url,str(e)[:165]])
        print(key,type(e).__name__,flush=True)
        return None
    finally:last[host]=time.monotonic()
def collect(k,year,place,url,v,source,kind):
    if not v:return
    try:
        if kind=="kz":
            assert v['city']==place and str(v["year"])==str(year),(v.get('city'),place,v.get('year'))
            rows=v["result"]
        elif kind=="kg":
            assert v['id']==place,v.get('id')
            rows=v["prayertimes"]
        else:
            assert v["meta"]["region"]["slug"] in (place,place+"-shahri"),v["meta"]["region"]
            rows=v["period_table"]
        notes[k+str(year)+str(len(meta))]={"count":len(rows),"meta":{a:b for a,b in v.items() if a not in ['prayertimes','result','period_table'] and len(str(b))<620},"sample":rows[0] if rows else {}}
        seen=set()
        for row in rows:
            if kind=="kz": date=dt.date.fromisoformat(row['Date'])
            elif kind=="kg":date=dt.datetime.strptime(row['date'],'%d-%m-%Y').date()
            else:date=dt.datetime.strptime(row['date'],'%d.%m.%Y').date()
            if date.year not in (2026,2027,2028):continue
            if kind!='uz' and date.year!=year:continue
            if kind=='uz':
                a=[row["times"][t] for t in "bomdod quyosh peshin asr shom xufton".split()]
            else:a=[row[t] for t in ss]
            a=[dt.datetime.strptime(t.strip(),'%H:%M').strftime('%H:%M') for t in a]
            if date in seen or sorted(a)!=a or len(set(a))!=6:
                issues.append([k,url,str((date,a))]);continue
            seen.add(date)
            pub.append([k,str(date),*a,source,url])
    except Exception as e:issues.append([k,url,type(e).__name__+' '+str(e)[:175]+' '+str(v)[:190]])
def dump(mark,header,rows):
    file=io.StringIO()
    w=csv.writer(file,lineterminator='\n');w.writerow(header);w.writerows(rows)
    (raw/(mark+'.csv')).write_text(file.getvalue())
    return file.getvalue()
def export():
    s=json.dumps({'data':dump('data',['id','date',*ss,'source','url'],pub),'meta':dump("metadata",['id','url','utc','status','actualUrl','bytes','sha256'],meta),'issues':dump("issues",['id','url','why'],issues),'notes':notes},ensure_ascii=False)
    enc=base64.b64encode(zlib.compress(s.encode(),9)).decode()
    for i in range(0,len(enc),200000):(out/f'ca-2-{i//200000:02}.txt').write_text(enc[i:i+200000])
    print("SAVED",len(pub),len(meta),len(issues),len(enc),flush=True)
kz={
"aktobe":("Ақтөбе қаласы","50.300377/57.154555"),"almaty":("Алматы қаласы","43.238293/76.945465"),
"astana":("Астана қаласы","51.133333/71.433333"),"atyrau":("Атырау қаласы","47.116667/51.883333"),
"karaganda":("Қарағанды қаласы","49.806406/73.085485"),"shymkent":("Шымкент қаласы","42.368009/69.612769"),
"taraz":("Тараз қаласы","42.883333/71.366667"),"turkistan":("Түркістан қаласы","43.302025/68.268979")}
kg={"bishkek":1,"osh":2,"karakol":7,"jalal_abad":42}
uz={"andijan":"andijon","bukhara":"buxoro","fergana":"fargona","namangan":"namangan","nukus":"nukus","qarshi":"qarshi","samarkand":"samarqand","tashkent":"toshkent","urgench":"urganch"}

import zipfile,html,unicodedata,math
geo='https://download.geonames.org/export/dump/cities15000.zip'
try:
    with req.urlopen(geo,timeout=30) as r:
        content=r.read(14000000)
        meta.append(['geonames',geo,dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),r.status,r.url,len(content),hashlib.sha256(content).hexdigest()])
    places=json.loads(Path("app/src/main/assets/cities.json").read_text())["cities"]
    places=[p for p in places if p["id"] in list(kz)+list(kg)+list(uz)+["dushanbe","istaravshan","bokhtar","khujand","kulob","khorog"]]
    allcities=zipfile.ZipFile(io.BytesIO(content)).read("cities15000.txt").decode().splitlines()
    cities=[s.split("\t") for s in allcities if s.split("\t")[8] in ("KZ","KG","UZ","TJ")]
    for p in places:
        def distance(c):
            x=math.radians(p["lat"]-float(c[4]))/2
            y=math.radians(p["lon"]-float(c[5]))/2
            return round(12742*math.asin(math.sqrt(math.sin(x)**2+math.cos(math.radians(p['lat']))*math.cos(math.radians(float(c[4])))*math.sin(y)**2)),3)
        notes['geo-'+p['id']]=[[distance(c),c[0],c[1],c[2],c[4],c[5],c[8],c[17],c[14],c[18]] for c in sorted(cities,key=distance)[:3]]
except Exception as e:issues.append(['geo',geo,str(e)])
for k,place in kg.items():
    for year in (2026,2027,2028):
        a,b=(dt.date(year,2,28),dt.date(year,3,1)) if year==2028 else (dt.date(year,3,2),dt.date(year,12,31))
        while a<=b:
            z=min(b,a+dt.timedelta(days=59))
            url=f'https://muftiyat.kg/ru/api/v1/calendar/{place}/?start={a:%d-%m-%Y}&end={z:%d-%m-%Y}'
            data=fetch(k+str(a),url)
            if data:
                headers=(data.get("title"),data.get("region",{}).get("id"))
                if k=='jalal_abad' and headers!=("Манас г.",8):issues.append([k,url,str(headers)])
                else:collect(k,year,place,url,data,"ДУМ Кыргызстана","kg")
            a=z+dt.timedelta(days=1)
    export()
for k,(place,xy) in kz.items():
    url=f'https://api.muftyat.kz/prayer-times/2028/{xy}'
    v=fetch(k+'2028',url)
    if not v and len(issues)>3:break
    collect(k,2028,place,url,v,"ДУМ Казахстана","kz")
export()
for year in (2026,2027):
    for m in range(1,13):
        if year==2026 and m==12:continue
        url='https://shuroiulamo.tj/ru/namaz/ntime'
        tag=f'dushanbe-{year}-{m:02}'
        v=fetch(tag,url,"html",{"fmonth":str(m).zfill(2),"fyear":str(year),"fday":"0"})
        if not v or v.strip()=="no":
            issues.append([tag,url,'no text response'])
            if m<=2:break
            continue
        st=html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',v))).strip()
        notes[tag]=st[:460]
        if len(st)<40 and m<=2:break
        notes[tag+'-entries']=[]
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',v,re.S|re.I):
            fields=[re.sub(r'\s+',' ',re.sub(r'<[^>]*>','',html.unescape(c))).strip() for c in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S|re.I)]
            if len(fields)!=9:continue
            ds=re.search(r'\d\d\.\d\d\.\d{4}',fields[1])
            if not ds:continue
            d=dt.datetime.strptime(ds[0],'%d.%m.%Y').date()
            if d.year!=year or d.month!=m:continue
            clocks=[re.findall(r'\d{1,2}:\d\d',col) for col in fields[3:]]
            if any(len(x)!=2 for x in clocks):continue
            six=[clocks[0][0],clocks[0][1],clocks[1][0],clocks[2][0],clocks[4][0],clocks[5][0]]
            notes[tag+'-entries'].append([str(d),*six])
        if not notes[tag+'-entries'] and m<=2:break
    export()
for k,place in sorted(uz.items(),key=lambda x:x[0]!='tashkent'):
    url=f'https://namoz-vaqti.uz/?region={place}&lang=lotin&period=year&format=json'
    v=fetch(k+'-lotin',url)
    if not v and k=='tashkent':break
    collect(k,2026,place,url,v,'Namoz-vaqti.uz','uz')
url='https://namozvaqti.uz/uz/yillik/toshkent'
v=fetch('nv-toshkent',url,'html')
if v:notes["uz-sample"]=[str(re.sub(r"\s+"," ",re.sub(r"<[^>]*>"," ",v)))[:1000],re.findall(r"<tr\b[^>]*>(.*?)(?:</tr>|$)",v,flags=re.I|re.S)[:2]]
export()
