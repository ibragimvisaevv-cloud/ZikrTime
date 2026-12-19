"""Paired tests on disposable AVDs with real app APKs and synthetic private profiles."""
from pathlib import Path
import statistics,hashlib
c=Path("tools/ci/guide_journeys.py")
exec(compile(c.read_text().split("\ndef fresh_skip_and_upgrade():")[0],str(c),"exec"))
def metric(label,**kw):
    d=dict(test=label,version=ver,**kw)
    print("ZTMETRIC",json.dumps(d,ensure_ascii=False),flush=True)
    with (OUT/"metrics.jsonl").open("a") as out:out.write(json.dumps(d,ensure_ascii=False)+"\n")

def pref():
    seed(palette,True,True)
    p=prefs_tree()
    for node in p.iter():
        key=node.get('name')
        if key=="city":node.text="Грозный"
        if key=="city_id":node.text="grozny"
        if key=="lat":node.set("value","43.3178")
        if key=="lon":node.set("value","45.6949")
    write_tree(p)

import os,csv,subprocess
ver=os.environ["EDITION"]
palette=os.environ["PALETTE"]
adb('install','images/'+ver+'.apk')
shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales","ru")
shell("wm","size","720x1600")
shell("wm","density","300")
shell("settings","put","system","font_scale","1.0")
shell("settings","put","system","time_12_24","24")
shell("settings","put","global","auto_time","0")
shell("cmd","alarm","set-time",str(int(1797660900*1000)))
shell('cmd','uimode','night','yes' if palette=='dark' else 'no')
pref()
routes="home focus knowledge more onboarding_welcome onboarding_language onboarding_city onboarding_perms prayer_settings prayer_journal reading_reminders quran quran_audio training review progress quiz quiz_cards azkar guide language city alarm qibla tasbih apps ramadan zakat about places shop shop_seller shop_product".split()
rows=[]
for route in routes:
    item=dict(route=route,version=ver,palette=palette,ok=False)
    try:
        log=shell("am","start","-S","-W","-n",PKG+"/.MainActivity","--es","qa_screen",route,
             "--es","qa_lang","ru","--es","qa_period","NIGHT" if palette=='dark' else "DAY","--ez","qa_onboarded","true")
        time.sleep(2.4 if route in ['places','shop','shop_seller','shop_product']else 1.25)
        root=ui()
        ns=list(root.iter('node'))
        data=[x.get("resource-id") for x in ns if x.get("package")==PKG and x.get("resource-id")]
        item['tags']='|'.join(data)
        item['captions']='|'.join(dict.fromkeys(x.get('text')or x.get('content-desc') for x in ns if x.get('package')==PKG and (x.get('text')or x.get('content-desc'))))[:1200]
        item['controls']=sum(x.get('clickable')=='true' and x.get('package')==PKG for x in ns)
        item['ok']=any(x.get('package')==PKG for x in ns)
        (OUT/'screens'/(route+'.xml')).write_bytes(ET.tostring(root,encoding='utf-8'))
    except Exception as e:
        item['diagnosis']=str(e)[:165]
    png=subprocess.check_output(['adb','exec-out','screencap','-p'])
    assert png[:4]==b'\x89PNG'
    (OUT/'screens'/(route+'.png')).write_bytes(png)
    item['bytes']=len(png)
    item['sha256']=hashlib.sha256(png).hexdigest()
    rows.append(item)
    print("ANDROID",ver,palette,route,item['ok'],item.get('tags','')[:50],item.get('captions','')[:45],flush=True)
    (OUT/'screens/manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
assert len(rows)==len(routes)
print('COMPLETE',sum(x['ok'] for x in rows),'/',len(rows))
