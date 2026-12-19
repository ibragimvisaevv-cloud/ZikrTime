from pathlib import Path
import base64,csv,datetime as dt,io,json,re,time,urllib.request,urllib.parse,urllib.error,sys,zlib
cities=list(csv.DictReader(Path("tools/verification/locations.csv").read_text(encoding="utf-8-sig").splitlines()))
assert len({c['id'] for c in cities}) == len(cities) == 146
names="Fajr Sunrise Dhuhr Asr Maghrib Isha".split()
out=Path('reference')
out.mkdir(exist_ok=True)
raw=Path('evidence')
raw.mkdir(exist_ok=True)
rows=io.StringIO()
log=io.StringIO()
w=csv.writer(rows,lineterminator='\n')
l=csv.writer(log,lineterminator='\n')
w.writerow(["id","date","service","method","zone","asr","request",*names])
l.writerow(["id","start","end","service","method","url","utc","result","n","request","zone","settings"])
errors={}
ida={"RUSSIA":14,"MWL":3,"TURKEY":13,"ISNA":2,"EGYPT":5,"MAKKAH":4,"KARACHI":1}
idp={"RUSSIA":"MWL","MWL":"MWL","TURKEY":"DIBT","ISNA":"ISNA","EGYPT":"Egypt","MAKKAH":"UAQ","KARACHI":"Karachi"}
def fetch(c,s,a,b):
    key,lat,lon,tz,m=[c[k] for k in ("id","lat","lon","zone","method")]
    met=(ida if s=="AlAdhan" else idp)[m]
    if s=="AlAdhan":
        url="https://api.aladhan.com/v1/calendar/2026/12?"+urllib.parse.urlencode(dict(latitude=lat,longitude=lon,method=met,school=0,timezonestring=tz))
    else:
        url="https://praycalc.com/api/prayers?"+urllib.parse.urlencode({"lat":lat,"lng":lon,"tz":tz,"from":a,"to":b,"method":met,"hanafi":0})
    tag=f"{key}_{s}_{a}"
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    info=""; err="OK"; got={}; actual=tz
    if errors.get(s,0)>=4:
        l.writerow([key,a,b,s,met,url,now,"stopped_after_errors",0,tag,tz,""])
        return
    try:
        req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"ZikrTime calendar interoperability/1.0"})
        with urllib.request.urlopen(req,timeout=22) as r:
            data=r.read(3_000_000)
        (raw/(tag+".json")).write_bytes(data)
        js=json.loads(data)
        vals=js["data"] if s=="AlAdhan" else js
        if not isinstance(vals,list) or not vals:raise ValueError("no days")
        if s=="AlAdhan":
            meta=vals[0]["meta"]
            actual=meta['timezone']
            info=json.dumps({k:meta.get(k) for k in ('school','method','latitudeAdjustmentMethod','offset','latitude','longitude')},separators=(',',':'),ensure_ascii=False)
            if int(meta["method"]["id"])!=met:raise ValueError("method mismatch")
        partial=False
        for day in vals:
            date=dt.datetime.strptime(day["date"]["gregorian"]["date"],"%d-%m-%Y").date().isoformat() if s=="AlAdhan" else day["date"]
            if not a<=date<=b or date in got:raise ValueError("range or duplicate")
            t=day["timings" if s=="AlAdhan" else "prayers"]
            v=[str(t.get(k,"")).split(" ")[0] for k in names]
            if not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?",x) for x in v):
                partial=True;continue
            got[date]=v
        for d in sorted(got):w.writerow([key,d,s,met,actual,"standard",tag,*got[d]])
        if partial or len(got)!=(dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days+1:err="incomplete"
        errors[s]=0
    except Exception as e:
        errors[s]=errors.get(s,0)+1
        if isinstance(e,urllib.error.HTTPError) and e.code in (403,429):errors[s]=4
        err=f"{type(e).__name__} {str(e)[:95]}"
        print(tag,err,flush=True)
    l.writerow([key,a,b,s,met,url,now,err,len(got),tag,actual,info])
    time.sleep(2.2)
def export():
    for name,obj in (("requests",log),("times",rows)):
        comp=base64.b64encode(zlib.compress(obj.getvalue().encode(),9)).decode()
        for i in range(0,len(comp),260000):
            (out/f"{name}.{i//260000:02}.txt").write_text(comp[i:i+260000])
        (raw/f"{name}.csv").write_text(obj.getvalue())
for i,c in enumerate(sorted(cities,key=lambda c:(c['id'] not in ("grozny","moscow","kazan"),c['id']))):
    fetch(c,'PrayCalc','2026-01-01','2026-12-31')
    fetch(c,'AlAdhan','2026-12-01','2026-12-31')
    fetch(c,'PrayCalc','2027-01-01','2027-12-31')
    fetch(c,'PrayCalc','2028-02-28','2028-03-01')
    if i%10==0:print("done",i+1,c['id'],rows.tell(),errors,flush=True);export()
export()
print("records",rows.getvalue().count('\n')-1,flush=True)
