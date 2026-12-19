from pathlib import Path
import hashlib,shutil,csv,html,os,sys,subprocess as sp,time,concurrent.futures as cf
from playwright.sync_api import sync_playwright
d=Path('deliver')
q=Path('quick')
q.mkdir(exist_ok=True)
def pull(arg):
    num,name,dest=arg
    for attempt in range(3):
        t=sp.run(['gh','run','download',str(num),'-n',name,'-D',dest])
        if not t.returncode:return
        time.sleep(2**attempt)
    raise RuntimeError(name)
with cf.ThreadPoolExecutor(2)as pool:
    list(pool.map(pull,[(50551478825,'ZikrTime-signed-apk-58','install'),(50553938666,'ZikrTime-58-All-Cities','cities')]))
sp.run(['sha256sum','-c','SHA256SUMS.txt'],cwd='install',check=True)
apk=Path('install/ZikrTime-0.8.28-58.apk')
assert hashlib.sha256(apk.read_bytes()).hexdigest()=='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
shutil.copy(apk,q)
for suffix in ['xlsx','html']:
    f=Path('cities/ZikrTime-58-All-Cities.'+suffix)
    shutil.copy(f,q)
for f in ['INCIDENT.md','README.md','Registry.xlsx']:
    shutil.copy(d/f,q)
for f in ['records','iOS','Audio']:
    shutil.copytree(d/f,q/f,dirs_exist_ok=True)
shutil.copytree(d/'questions/data',q/'data',dirs_exist_ok=True)
shutil.copyfile(d/'questions/ZikrTime-58-Questions.html',q/'bank.html')
(q/'screens').mkdir(exist_ok=True)
pairs=[('09-home','Главная'),('15-limits','Лимиты'),('16-audio','Аудио'),('18-first-sura','Чтение'),('19-schedule','Расписание'),('20-choose-source','Источник')]
for name,desc in pairs:shutil.copy(d/f'signed/58-to-58-API-36/{name}.png',q/'screens')
rows=list(csv.reader((q/'records/scenarios.csv').open(encoding='utf-8-sig')))[1:]
base='https://github.com/'+os.environ['GITHUB_REPOSITORY']+'/actions/runs/'+os.environ['GITHUB_RUN_ID']+'/artifacts/'
full=base+os.environ['AUDIT_ID']
page=(Path('owner/start.html')).read_text().replace('##FULL##',full).replace('##COUNT##',str(len(rows)))
page=page.replace('##PICTURES##',''.join(f'<a href="screens/{n}.png"><img alt="{s}" src="screens/{n}.png"><strong>{s}</strong></a>'for n,s in pairs))
for key,name in [('##SUMMARY##','README.md'),('##INC##','INCIDENT.md')]:
    import markdown
    page=page.replace(key,markdown.markdown((q/name).read_text(),extensions=['extra']))
(q/'index.html').write_text(page)
for root in (d,q):
    files=sorted(f for f in root.rglob('*')if f.is_file()and f!=root/'SHA256SUMS.txt')
    if root==q:
        with (root/'SHA256SUMS.txt').open('w')as stream:
            for f in files:
                stream.write(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(root).as_posix()+'\n')
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS.txt'],cwd=root,check=True)
    names=[f.relative_to(root).as_posix()for f in files]
    assert len(set(s.casefold() for s in names))==len(names)
    print("VERIFY",root,len(names),sum(f.stat().st_size for f in files),max(map(len,names)))
    assert max(map(len,names))<220

with sync_playwright() as pw:
    chrome=pw.chromium.launch(executable_path=shutil.which("google-chrome"),args=['--disable-dev-shm-usage','--no-sandbox'])
    for width in [360,1280]:
        win=chrome.new_page(viewport={'width':width,'height':930})
        errors=[]
        win.on('pageerror',lambda e: errors.append(str(e)))
        win.goto((q/'index.html').resolve().as_uri())
        win.locator('#note').click()
        win.locator('#details').click()
        seen=win.evaluate('''() => [document.documentElement.scrollWidth,[...document.querySelectorAll("img")].filter(i=>i.naturalWidth===1440).length,[...document.links].map(a=>a.getAttribute("href"))]''')
        bad=[s for s in seen[2] if not s.startswith(('http','#'))and not(q/s).is_file()]
        print('QUICK',width,seen[:2],'missing',bad,'errors',errors)
        assert not bad and seen[:2]==[width,6] and not errors
        for href in ['bank.html','ZikrTime-58-All-Cities.html']:
            win.goto((q/href).resolve().as_uri())
            win.wait_for_load_state('domcontentloaded')
            print("QUICK",href,len(win.locator('body').inner_text()),errors[:3])
            assert len(win.locator('body').inner_text())>400 and not errors
        win.close()
    chrome.close()
