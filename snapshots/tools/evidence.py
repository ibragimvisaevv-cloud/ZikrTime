from pathlib import Path
import subprocess as sp, json, concurrent.futures as cf, shutil, hashlib, csv, re, time, collections
from xml.etree import ElementTree as ET
tools=Path(__file__).parent
deliver=Path('deliver')
def fetch(line):
    run,name,mode=line.split()
    folder=Path("scratch")/(run+'-'+name)
    dest=deliver/'proof'/folder.name
    if name.startswith('screens-'):dest=deliver/'gallery'/name[8:]
    archived=[]
    for z in range(3):
        q=sp.run(['gh','run','download',run,'-n',name,'-D',str(folder)],text=True,capture_output=True)
        if q.returncode==0:break
        print('RETRY',run,name,q.stderr[:180])
        if folder.is_dir():shutil.rmtree(folder)
        time.sleep(2**z)
    assert q.returncode==0,(run,name,q.stderr[:80])
    clips=[];special=[]
    for f in sorted(folder.rglob('*')):
        if not f.is_file():continue
        rel=f.relative_to(folder)
        suffix=f.suffix.lower()
        allowed=mode=='full' or suffix in ('.csv','.json','.md','.tsv','.html','.jsonl','.webm','.mp4') or (suffix=='.txt' and f.stat().st_size<120000)
        if mode=='stress' and (suffix in ('.gz','.sh','.log') or 'gesture' in f.name or 'crash' in f.name):allowed=True
        if suffix in ('.apk','.jks','.dex','.pfx','.key','.p12','.env') or re.search('synthetic-prefs|pref-read|key.properties|local.properties',str(rel)):allowed=False
        if suffix in ('.webm','.mp4'):clips.append(str(rel))
        if f.name=='manifest.json' and name.startswith('screens-'):
            x=json.loads(f.read_text())
            print('PAIR',name,len(x),'not confirmed',[(v['route'],v.get('diagnosis',''))for v in x if not v['ok']])
            for v in x:
                img=f.with_name(v['route']+'.png')
                assert hashlib.sha256(img.read_bytes()).hexdigest()==v['sha256']
        if name=='all-topics' and f.name in ['tap-last.xml','guide-failure.xml','tap-last.json']:
            if suffix=='.json':print('LAST',f.read_text()[:150])
            else:print('LAST',f.name,[(n.get('text')or n.get('resource-id'),n.get('bounds')) for n in ET.parse(f).iter('node') if n.get('text')or n.get('resource-id')][:18])
        if allowed:
            dst=dest/rel
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,dst)
            if f.suffix in ('.json','.csv','.jsonl'):special.append(str(rel))
        archived.append([run,name,rel.as_posix(),f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest(),str((dest/rel).relative_to(deliver)) if allowed else ''])
    print('FILES',run,name,len(archived),len(special),str(special[:6])[:224],len(clips),clips[:3])
    return archived
def read(p):
    with open(p,encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
inv=deliver/'inventory'/'integrated'
index=read(inv/'images.csv')
seen={r['source_path'].replace('app/src/main/','')for r in read(tools/'asset75.csv')}
print('MISSING_IMAGES',[v['ID'] for v in index if v['ID'] not in seen])
with cf.ThreadPoolExecutor(4)as pool,open(deliver/'file-inventory.csv','w',encoding='utf-8-sig',newline='') as o:
    w=csv.writer(o)
    w.writerow(['Run','Artifact','Original','Bytes','SHA256','Included'])
    for result in pool.map(fetch,(tools/'jobs.txt').read_text().splitlines()):w.writerows(result)
