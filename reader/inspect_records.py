from pathlib import Path
import xml.etree.ElementTree as ET
import csv, json, shutil
import hashlib, collections as C
from playwright.sync_api import sync_playwright
d=Path("deliver")
p=d/'proof'
for pattern in ['*index/runs.json','*cycles/duration.jsonl','*mixed/duration.jsonl','*signals/*.json','*offline-ten/events.json','*store/*/*/verification.json','*58-33/audit.jsonl','*extra/all-bound.json','*azkar-reading/**/observations.jsonl']:
    for f in list(p.glob(pattern))[:3]:
        body=f.read_text(errors="replace").strip()
        print('TEXT',f.as_posix(),body[:140].replace('\n',' '),body[-150:].replace('\n',' '))
print('WIDGETS',str([str(x.relative_to(p)) for x in p.glob('*dec-visual/**/*') if x.suffix in ('.jpg','.png')])[:700])
print('MEDIA',[str(x.relative_to(d))for x in d.rglob('*.mp4')])
print('RAW_SOURCES',[(str(x.relative_to(d)),x.stat().st_size)for x in d.rglob('*.html')][:14])
tests=[ET.parse(f).getroot()for f in (d/'build-58').rglob("TEST*.xml")]
for t in tests:
    for case in t.findall('testcase'):
        if case.find('skipped') is not None:print('SKIPPED',case.get('classname'),case.get('name'))
print('TESTS',len(tests),sum(int(t.get('tests'))for t in tests))
assert len(tests)>0
for f in (d/'signed').rglob('actions.json'):
    data=json.loads(f.read_text())
    assert data[-1]['action']=='complete'
    checks=[q for q in data if q['action']=='apk-bytes' and q['file']=='58.apk']
    assert len(checks)==1 and checks[0]['installed']==checks[0]['artifact']=='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
    print('DEVICE',f,data[-1])
print('FILETYPES',C.Counter(f.suffix for f in d.rglob('*')if f.is_file()).most_common(24))
print('TOPICS',(d/'guide/guide-passed.json').read_text()[-430:])
print('WIDGETVID',[r for r in csv.DictReader(open(d/'file-inventory.csv',encoding='utf-8-sig')) if '.mp4' in r['Original'] and 'widget' in r['Original']][:4])
with sync_playwright() as pw:
    chrome=pw.chromium.launch(executable_path=shutil.which('google-chrome'),args=['--disable-dev-shm-usage','--no-sandbox'])
    for width in [360,1280]:
        screen=chrome.new_page(viewport={'width':width,'height':980})
        errors=[]
        screen.on("pageerror",lambda e: errors.append(str(e)))
        screen.goto((d/'compare.html').resolve().as_uri())
        screen.wait_for_selector('figure img')
        seen=screen.evaluate('''async () => {
          const problems=[];
          for (let k=0;k<data.length;++k)for(let m of ['light','dark']){
              show(k,m);
              for (let el of pics){await el.decode();if(el.naturalWidth!==720||el.naturalHeight!==1600)problems.push([el.src,el.naturalWidth,el.naturalHeight])}
          }
          show(0,'light');
          return [data.length,document.documentElement.scrollWidth,problems]
        }''')
        print('CHROME',width,seen,errors)
        assert not errors and seen==[33,width,[]]
        screen.locator('#next').click()
        screen.locator('#dark').click()
        assert 'Лимиты' in screen.locator('#current').inner_text()
        screen.close()
    chrome.close()
