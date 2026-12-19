from pathlib import Path
import base64,calendar,datetime as dt,hashlib,json,re,time,urllib.request,urllib.parse,urllib.error,zlib
cities={"agidel":"Агидель","baymak":"Баймак","belebey":"Белебей","beloretsk":"Белорецк","birsk":"Бирск","blagoveshchensk_rb":"Благовещенск","davlekanovo":"Давлеканово","ishimbay":"Ишимбай","kumertau":"Кумертау","meleuz":"Мелеуз","mezhgorye":"Межгорье","neftekamsk":"Нефтекамск","oktyabrsky_rb":"Октябрьский","salavat":"Салават","sibay":"Сибай","sterlitamak":"Стерлитамак","tuymazy":"Туймазы","uchaly":"Учалы","ufa":"Уфа","yanaul":"Янаул"}
assert len(cities)==20
order=("fajr","sunrise","dhuhr","asr","maghrib","isha")
out=Path('rb-raw'); out.mkdir(exist_ok=True)
res=Path('rb-check');res.mkdir(exist_ok=True)
data={'meta':{},'days':{},'info':{}}
stopped=False
def get(ref,path):
    global stopped
    if stopped:return None
    url='https://api.dumrb.com/Prayer/'+path
    time.sleep(1.35)
    meta={'url':url,'utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    data['meta'][ref]=meta
    try:
        req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'ZikrTime calendar verification (https://github.com/ibragimvisaevv-cloud/ZikrTime)'})
        with urllib.request.urlopen(req,timeout=15) as web:
            raw=web.read(3_000_000)
            meta['status']=web.status
            meta['headers']={k:web.headers.get(k) for k in ('Date','ETag','Last-Modified')}
        (out/(ref+'.json')).write_bytes(raw)
        meta['sha256']=hashlib.sha256(raw).hexdigest()
        return json.loads(raw)
    except Exception as e:
        if isinstance(e,urllib.error.HTTPError):
            meta['status']=e.code
            if e.code in (403,429):stopped=True
        meta['error']=str(e)[:150]
        print('GET',ref,meta['error'],flush=True)
        return None
def check(key,yr,m):
    ref=f'{key}_{yr:04d}-{m:02d}'
    name=cities[key]
    month=get(ref,'GetByCity?'+urllib.parse.urlencode(dict(cityName=name,year=yr,month=m)))
    if month is None:return False
    try:
        if key=='ufa' and m in (1,12):
            data['info'][ref]=str(month)[:520]
            print('VERIFY',ref,str(month)[:390],flush=True)
        assert month['cityName']==name,'city'
        assert (month['year'],month['month'])==(yr,m),'year/month'
        rows=month['prayerTimes']
        assert len(rows)==calendar.monthrange(yr,m)[1],'month length'
        result=[]
        for i,row in enumerate(rows,1):
            values=[]
            for field in order:
                t=row[field]
                assert re.fullmatch(r'(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::00)?',t),f'unexpected {field} {t}'
                hh,mm=map(int,t.split(':')[:2])
                values.append(60*hh+mm)
            if 'day' in row:assert int(row['day'])==i,'day'
            if 'date' in row:assert row['date'][:10]==dt.date(yr,m,i).isoformat(),'date'
            result.append(values)
        data['days'][ref]=result
        return True
    except Exception as e:
        data['meta'][ref]['error']=str(e)[:130]
        print('VALIDATE',ref,str(e)[:130],flush=True)
        return False
def save():
    (out/'evidence.json').write_text(json.dumps(data,ensure_ascii=False))
    packed=base64.b64encode(zlib.compress(json.dumps(data,separators=(',',':'),ensure_ascii=False).encode(),9)).decode()
    for i in range(0,len(packed),160000):
        (res/f'validated.{i//160000:02}.txt').write_text(packed[i:i+160000])
    print('PARTIAL',len(data['meta']),len(data['days']),len(packed),flush=True)
data['cities']=get('cities','GetSupportedCities')
print('SUPPORT',str(data['cities'])[:260],flush=True)
first=check('ufa',2026,12)
second=check('ufa',2027,1)
third=check('ufa',2028,2)
save()
if first:
    for key in ['ufa']+[x for x in cities if x!='ufa']:
        if stopped:break
        for year in (2026,2027,2028):
            months=[2,3] if year==2028 else list(range(1,13))
            if year==2028 and not third:months=[2]
            if year==2027 and not second:months=[1,12]
            for m in months:
                ref=f'{key}_{year:04d}-{m:02d}'
                if ref in data['meta']:continue
                if stopped:break
                check(key,year,m)
        save()
print("DONE",len(data['days']),sum(map(len,data['days'].values())),flush=True)
