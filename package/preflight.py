from pathlib import Path
import hashlib,shutil,csv,html,os,sys,subprocess as sp,time,concurrent.futures as cf
from playwright.sync_api import sync_playwright
d=Path('test')
q=Path('owner59')
q.mkdir(exist_ok=True)
def pull(arg):
    num,name,dest=arg
    for attempt in range(3):
        t=sp.run(['gh','run','download',str(num),'-n',name,'-D',dest])
        if not t.returncode:return
        time.sleep(2**attempt)
    raise RuntimeError(name)
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
import json,zipfile,datetime as dt,collections
import xml.etree.ElementTree as ET
def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
repo='https://github.com/'+os.environ['GITHUB_REPOSITORY']
jobs=[l.split() for l in Path('package/inputs.txt').read_text().splitlines() if l.strip()][:3]
with cf.ThreadPoolExecutor(4)as pool:list(pool.map(pull,jobs))
check='SHA256SUMS.txt'
for fol in [q,Path('install')]:
    sp.run(['sha256sum','-c','--quiet',check],cwd=fol,check=True)
old=q/'ZikrTime-0.8.28-58.apk'
new=Path('install/ZikrTime-0.8.28-59.apk')
oldhash=hash_file(old)
digest=hash_file(new)
assert oldhash=='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
assert digest=='3be320f44c65be0d6c14ff8a3d900366b454d9ba197d6005b2d153e5926c6483'
print('PACKAGES',oldhash,digest)
def assets(apk):
    with zipfile.ZipFile(apk)as z:
        assert z.testzip() is None
        return {p:hashlib.sha256(z.read(p)).hexdigest()for p in z.namelist() if p.startswith('assets/')}
a,b=assets(old),assets(new)
different={p for p in set(a)|set(b) if a.get(p)!=b.get(p)}
print('ASSETS',len(a),len(b),'DIFF',different)
assert len(b)==len(a)==1484 and different=={'assets/dexopt/baseline.prof'}
print("IDENTICAL ASSETS",len(a)-len(different))
old.unlink()
(q/check).unlink()
shutil.copy(new,q)
shutil.rmtree(q/'screens')
(q/'screens').mkdir()
def read(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def summaryfile(fname,names,rows):
    with (q/'records'/fname).open('w',encoding='utf-8-sig',newline='')as stream:
        w=csv.writer(stream)
        w.writerow(names)
        for row in rows:
            assert len(names)==len(row),(fname,row)
            w.writerow(row)
summaryfile('assets-58-59.csv',['Файл','SHA-256 файла в APK 58','SHA-256 файла в APK 59'],[[k,a[k],b[k]]for k in sorted(a)])
root=Path("candidate/app/src/main/res")
langs={}
for locale in ['','-ru','-uz','-tg','-kk','-ky','-az','-tr']:
    v=root/('values'+locale)/'strings.xml'
    groups=ET.parse(v).getroot().findall("string")
    names={x.get('name'):''.join(x.itertext()).strip() for x in groups}
    assert len(names)==len(groups)
    print('LOCALE',locale,len(names),names.get('alarm_service_restricted'))
    langs[locale]=names
for l,v in langs.items():
    assert set(v)==set(langs[''])
    assert all(v.values())
print('SCOPE',len(langs),len(langs['']))

# Test the new offline controls against the known 58 observations before
# the 59 measurements arrive. These inputs are never published as 59.
pull((50553857868,'ZikrTime-58-signed-city-UI','sample58'))
entries=read(Path('sample58/comparison.csv'))
assert len(entries)==438
ordered=[]
for v in sorted(entries,key=lambda r:(r['ru'],r['date'],r['phase'])):
    phase={'day':'Выбор','reopen':'После перезапуска','tomorrow':'Новый день'}[v['phase']]
    more=['Да'if v[k]=='ok'else '—'for k in ['widget_six','alarm_minute']]
    ordered.append([v['ru'],v['id'],v['date'],phase,'Совпало',v['next_prayer'],*[v[k]for k in ('fajr','sunrise','dhuhr','asr','maghrib','isha')],*more,v['source'],v['zone']])
summaryfile('cities-59.csv',['Город','ID','Дата','Состояние','Сверка шести времён','Следующая молитва','Фаджр','Восход','Зухр','Аср','Магриб','Иша','Сверен виджет','Сверена постановка','Источник на экране','Часовой пояс'],ordered)

page='<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>*{box-sizing:border-box}body{margin:0;padding:16px}</style></head><body>'+Path("package/index.html").read_text().split('<style>')[-1].split('</script>')[0]+'</script></body></html>'
page=page.replace('padding:16px}</style></head><body>', 'padding:16px}</style></head><body><style>')
page=page.replace('__OBSERVATIONS__',json.dumps(ordered,ensure_ascii=False))
(q/'test-only.html').write_text(page)
with sync_playwright() as pw:
    chrome=pw.chromium.launch(executable_path=shutil.which("google-chrome"),args=['--disable-dev-shm-usage','--no-sandbox'])
    for width in [360,1280]:
        win=chrome.new_page(viewport={'width':width,'height':930})
        errors=[]
        win.on('pageerror',lambda e: errors.append(str(e)))
        win.goto((q/'test-only.html').resolve().as_uri())
        assert win.locator('#city59 option').count()==146
        win.locator('#filter59').fill('грозный')
        assert 'Грозный' in win.locator('#title59').inner_text() and win.locator('#six59 b').count()==6
        snapshot=win.locator('#six59 b').all_inner_texts()
        win.locator('#phase59').select_option(value='После перезапуска')
        assert snapshot==win.locator('#six59 b').all_inner_texts()
        today=win.locator('#title59').inner_text()
        win.locator('#phase59').select_option(value='Новый день')
        assert today!=win.locator('#title59').inner_text()
        win.locator('#filter59').fill('no-such-id-here')
        assert not win.locator('#card59').is_visible()
        win.locator('#filter59').fill('')
        for phase in ['Выбор','После перезапуска','Новый день']:
            win.locator('#phase59').select_option(value=phase)
            state=win.evaluate('''() => {
              const c=document.getElementById("city59");let count=0,maxW=0;
              for(const opt of c.options){c.value=opt.value;c.dispatchEvent(new Event('change'));
              const values=[...document.querySelectorAll('#six59 b')].map(e=>e.textContent);
              if(values.length===6&&values.every(t=>/^[0-2]?[0-9]:[0-5][0-9]$/.test(t)))++count;
              maxW=Math.max(maxW,document.documentElement.scrollWidth)}
              return [count,maxW];
            }''')
            print("SELECTOR",width,phase,state)
            assert state==[146,width]and not errors
        win.close()
    chrome.close()
print('OFFLINE CONTROLS VALIDATED AGAINST BUILD 58 BASELINE')
