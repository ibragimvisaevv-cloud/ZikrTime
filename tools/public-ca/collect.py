from pathlib import Path
import base64,zlib,urllib.request as req, urllib.parse as parse,urllib.error as err
import re,csv,json,hashlib,time,datetime as dt,io,sys
raw=Path("snapshots");raw.mkdir(exist_ok=True)
out=Path("review/ca");out.mkdir(exist_ok=True,parents=True)
pub=[];meta=[];issues=[];notes={};blocked=set();cache={};last={}
ss='fajr sunrise dhuhr asr maghrib isha'.split()
def fetch(key,url,kind="json"):
    host=parse.urlsplit(url).netloc
    if host in blocked:return None
    if url in cache:return cache[url]
    time.sleep(max(0,2.1-(time.monotonic()-last.get(host,0))))
    ts=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    try:
        with req.urlopen(req.Request(url,headers={'User-Agent':'ZikrTime public prayer calendar review 1.0','Accept':'application/json' if kind=='json' else 'text/html'}),timeout=15) as rs:
            b=rs.read(4000000)
            meta.append([key,url,ts,rs.status,rs.url,len(b),hashlib.sha256(b).hexdigest()])
            (raw/(key+'.'+kind)).write_bytes(b)
        s=b.decode('utf-8-sig')
        v=json.loads(s) if kind=='json' else s
        cache[url]=v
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
            assert v["meta"]["region"]["slug"]==place,v['meta']['region']
            rows=v["period_table"]
        notes[k+str(year)]={"count":len(rows),"meta":{a:b for a,b in v.items() if a not in ['prayertimes','result','period_table'] and len(str(b))<620},"sample":rows[0] if rows else {}}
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
    for i in range(0,len(enc),200000):(out/f'ca-1-{i//200000:02}.txt').write_text(enc[i:i+200000])
    print("SAVED",len(pub),len(meta),len(issues),len(enc),flush=True)
kz={
"aktobe":("Ақтөбе қаласы","50.300377/57.154555"),"almaty":("Алматы қаласы","43.238293/76.945465"),
"astana":("Астана қаласы","51.133333/71.433333"),"atyrau":("Атырау қаласы","47.116667/51.883333"),
"karaganda":("Қарағанды қаласы","49.806406/73.085485"),"shymkent":("Шымкент қаласы","42.368009/69.612769"),
"taraz":("Тараз қаласы","42.883333/71.366667"),"turkistan":("Түркістан қаласы","43.302025/68.268979")}
kg={"bishkek":1,"osh":2,"karakol":7,"jalal_abad":42}
uz={"andijan":"andijon","bukhara":"buxoro","fergana":"fargona","namangan":"namangan","nukus":"nukus","qarshi":"qarshi","samarkand":"samarqand","tashkent":"toshkent","urgench":"urganch"}
for k,url in [('tj','https://shuroiulamo.tj/ru/namaz'),('uz1','https://islom.uz/taqvim'),('uz2','https://muslim.uz/uz/c/prayer')]:
    v=fetch(k,url,'html')
    if v:
        notes[k]=[x.strip()[:400] for x in v.splitlines() if re.search('select |<form |<option|prayer-time|taqvim|vaqtlar|url:',x,re.I) and not re.search(r'csrf|secret|token',x,re.I)][:150]
        if k=='tj':notes['tjtext']=re.sub(r'\s+',' ',re.sub(r'<[^>]*>',' ',v))[:9000]
for k,place in kg.items():
    for year in (2026,2027):
        url=f'https://muftiyat.kg/ru/api/v1/calendar/{place}/?start=01-01-{year}&end=31-12-{year}'
        collect(k,year,place,url,fetch(k+str(year),url),"ДУМ Кыргызстана","kg")
export()
for k,(place,xy) in kz.items():
    for year in (2026,2027):
        url=f'https://api.muftyat.kz/prayer-times/{year}/{xy}'
        collect(k,year,place,url,fetch(k+str(year),url),"ДУМ Казахстана","kz")
export()
for k,place in uz.items():
    url=f'https://namoz-vaqti.uz/?region={place}&lang=uz&period=year&format=json'
    collect(k,2026,place,url,fetch(k+'2026',url),'Namoz-vaqti.uz','uz')
export()
